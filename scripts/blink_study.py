"""Local, uncompressed comparison sheets and a synchronised RGB/ASCII reel."""
import argparse
from dataclasses import replace
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from backend.app.animation import Motion
from backend.app.blink import QUICK, RELAX, SOFT
from backend.app.config import FPS, FRAMES, Problem
from backend.app.detection import detect
from backend.app.edit import Pose, SHOTS, timeline
from backend.app.enhancement import enhance
from backend.app.geometry import compose
from backend.app.ingest import load
from backend.app.rendering import History, render
from backend.app.video import encode

NEUTRAL = Pose(0, 0, 0, 1, 0, 1)
TRIALS = (
    (0, "A  Open reference", None),
    (30, "B  Quick", QUICK),
    (82, "C  Soft / offset", SOFT),
    (134, "D  Relaxed", RELAX),
    (186, "E  Previous mesh", SOFT),
    (228, "E  Previous narrowing", None),
)


def shot_comparison(motion: Motion, folder: Path):
    """Render both shot-three timelines before encoding with separate histories."""
    shot = SHOTS[2]
    histories = (History(), History())
    sheet = Image.new("RGB",(1200, 8*238),"#10131c")
    for index in range(shot.start,shot.stop):
        pose = timeline(index)
        _,old,_ = performance(228+index-shot.start)
        prior = replace(pose,blink=0,skew=0,response=0,lift=old.lift,narrow=old.narrow)
        for side,profile in enumerate((prior,pose)):
            im = render(motion.at(profile),history=histories[side],exposure=profile.exposure)
            if 102 <= index <= 117:
                if side and index in (102,106,108,111,117):
                    im.save(folder/f"pre-encode-{index}.png")
                n = index-102
                x, y = 600*(n%2), 238*(n//2)
                tile = im.crop((0,325,1920,677)).resize((600,110))
                sheet.paste(tile,(x,y+110*side))
                if side:
                    ImageDraw.Draw(sheet).text((x+6,y+220),f"{index}   previous above / revised below")
    sheet.save(folder/"shot-three.png")


def performance(i):
    start, label, cycle = next(item for item in reversed(TRIALS) if item[0] <= i)
    local = i-start
    if start == 228:
        from backend.app.edit import ease
        narrow = ease((local-7)/12)*(1-ease((local-24)/14))
        lift = -.43*ease((local-5)/13)*(1-ease((local-21)/20))
        return label, replace(NEUTRAL, narrow=narrow, lift=lift,
                              breath=np.sin(np.pi*ease(local/41))**2), None
    if cycle is None:
        return label, NEUTRAL, None
    depth, response = cycle.sample((local-14)/FPS)
    return (label, replace(NEUTRAL, blink=depth, lift=-.17*response, response=response,
                           skew=cycle.skew), True if start == 186 else None)


def study(photo: Path, folder: Path, stills: bool):
    folder.mkdir(parents=True, exist_ok=False)
    src = load(photo)
    scene = compose(src, detect(src))
    planes = enhance(scene)
    motion = Motion(planes, scene.crop_eyes)
    if not motion.lids:
        raise Problem("geometry", "Both observed lid contours are required for the study.")
    x, y, r, b = scene.box
    h, w = planes.tone.shape
    rgb = cv2.resize(src.rgb[y:b,x:r], (w,h), interpolation=cv2.INTER_AREA).astype(np.float32)
    center = np.mean([e.center[1] for e in scene.crop_eyes])
    sheets = {}

    def band(im):
        # Use one shared isotropic view, independent of shot camera.
        height = round(im.width*9/32)
        top = np.clip(round(im.height*center-height*.54), 0, max(0, im.height-height))
        return im.crop((0,top,im.width,top+height)).resize((1920,540))

    def sequence():
        history = History()
        cached = None
        for i in range(FRAMES):
            label, pose, mesh = performance(i)
            start = next(s for s,name,_ in TRIALS if name == label)
            local = i-start
            if local == 0:
                history = History()
                cached = None
            if stills and not 12 <= local <= 29:
                continue
            if cached is None or pose != NEUTRAL:
                raw = Image.fromarray(motion.deform(pose,mesh,source=rgb).astype(np.uint8))
                t = motion.deform(pose,mesh)
                p = replace(planes,tone=t,dx=cv2.Sobel(t,-1,1,0,scale=.125),
                            dy=cv2.Sobel(t,-1,0,1,scale=.125))
                ascii_im = render(p, history=history)
                combined = Image.new("RGB", (1920,1080))
                combined.paste(band(raw))
                combined.paste(band(ascii_im),(0,540))
                cached = combined if pose == NEUTRAL else None
            else:
                combined = cached
            if 12 <= local <= 29:
                n = local-12
                key = label.replace(" / ", "-").replace("  ", "-").replace(" ", "-")
                if key not in sheets:
                    sheets[key] = Image.new("RGB",(1440,6*288),"#10131c")
                panel = combined.resize((480,270))
                px, py = (n%3)*480, (n//3)*288
                sheets[key].paste(panel,(px,py))
                ImageDraw.Draw(sheets[key]).text((px+5,py+270),f"{label}   {i:03}   {pose.blink:.2f}")
                if local in (12,16,19,22,29):
                    combined.save(folder/f"pair-{i:03}.png")
                    for k,e in enumerate(scene.crop_eyes):
                        detail = Image.new("RGB",(720,720))
                        for j,im in enumerate((raw,ascii_im)):
                            cx, cy = np.array(e.center)*im.size
                            hw = im.width*e.width*.65
                            tile = im.crop((cx-hw,cy-hw*.6,cx+hw,cy+hw*.4))
                            detail.paste(tile.resize((720,360)), (0,j*360))
                        detail.save(folder/f"eye-{k+1}-{i:03}.png")
            view = combined.copy()
            ImageDraw.Draw(view).text((30,22),label,font_size=25,stroke_width=2,stroke_fill="black")
            yield view

    if stills:
        for _ in sequence():
            pass
    else:
        info = encode(sequence(), folder/"blink-study.mp4")
        (folder/"probe.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    for name, sheet in sheets.items():
        sheet.save(folder/f"{name}.png")
    compare = Image.new("RGB",(1440,5*294),"#10131c")
    for j,(start,label,_) in enumerate(TRIALS[1:]):
        for k,local in enumerate((16,19,22)):
            with Image.open(folder/f"pair-{start+local:03}.png") as im:
                compare.paste(im.resize((480,270)), (480*k,294*j))
        ImageDraw.Draw(compare).text((8,294*j+271),label,font_size=15)
    compare.save(folder/"comparison.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("photo", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--stills", action="store_true")
    parser.add_argument("--shot-only", action="store_true")
    args = parser.parse_args()
    cv2.setNumThreads(2)
    if args.shot_only:
        source = load(args.photo)
        scene = compose(source,detect(source))
        args.folder.mkdir(parents=True, exist_ok=False)
        shot_comparison(Motion(enhance(scene),scene.crop_eyes),args.folder)
    else:
        study(args.photo, args.folder, args.stills)
