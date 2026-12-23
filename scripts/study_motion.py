"""Compare both deformation paths and the preceding export, locally."""
import argparse
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from backend.app.animation import Motion
from backend.app.detection import detect
from backend.app.edit import SHOTS, timeline
from backend.app.enhancement import enhance
from backend.app.geometry import compose
from backend.app.ingest import load
from backend.app.rendering import render


def experiment(i):
    # Full closure is deliberately isolated from the release timeline.
    pose = timeline(i)
    return replace(pose, narrow=0, blink={100:.15625,101:.5,102:.84375,103:1.,
                   104:1.,106:.802,107:.606}.get(i,0.))


def study(photo: Path, previous: Path, folder: Path):
    folder.mkdir(parents=True, exist_ok=False)
    s = load(photo)
    scene = compose(s, detect(s))
    planes = enhance(scene)
    motion = Motion(planes, scene.crop_eyes)
    if not motion.lids:
        raise ValueError("This study requires two supported eyelid contours.")
    static = render(planes)
    static.save(folder/"portrait.png")
    old = render(enhance(scene, refine=False))

    def crop(im, e, width):
        ratio = im.width*e.width
        cx, cy = np.array(e.center)*im.size
        region = (cx-.65*ratio, cy-.42*ratio, cx+.65*ratio, cy+.23*ratio)
        return im.crop(region).resize((width, width//2), Image.Resampling.LANCZOS)

    lashes = Image.new("RGB", (1200,600))
    for i,e in enumerate(scene.crop_eyes):
        for j,im in enumerate((old, static)):
            lashes.paste(crop(im,e,600), (i*600,j*300))
    lashes.save(folder/"lashes.png")
    cap = cv2.VideoCapture(str(previous))
    sheet = Image.new("RGB", (1200, 5*154), "#10131c")
    draw = ImageDraw.Draw(sheet)
    for j, name in enumerate(("Previous MP4", "Contour", "Mesh", "Mesh ASCII")):
        draw.text((j*300+6,4), name, font_size=16)
    for i, (old_index, new_index) in enumerate(zip((65,69,73,78,84),(99,101,103,107,112))):
        cap.set(cv2.CAP_PROP_POS_FRAMES, old_index)
        ok, frame = cap.read()
        if not ok:
            raise ValueError("Missing earlier movie")
        pose = experiment(new_index)
        methods = [Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))]
        for mesh in (False, True):
            tone = motion.deform(pose, mesh)
            methods.append(Image.fromarray((255*tone).astype(np.uint8)))
        methods.append(render(replace(planes,tone=tone,dx=cv2.Sobel(tone,-1,1,0,scale=.125),
                                      dy=cv2.Sobel(tone,-1,0,1,scale=.125))))
        for j,im in enumerate(methods):
            sheet.paste(crop(im,scene.crop_eyes[0],300), (300*j,20+i*150))
    cap.release()
    sheet.save(folder/"methods.png")
    both = Image.new("L",(960, 6*170))
    for j,i in enumerate((99,100,101,102,103,106)):
        a = Image.fromarray((motion.deform(experiment(i))*255).astype(np.uint8)).resize((960,540))
        cy = round(540*np.mean([e.center[1] for e in scene.crop_eyes]))
        both.paste(a.crop((0,cy-106,960,cy+64)), (0,j*170))
    both.save(folder/"closure.png")
    views = Image.new("RGB", (960, 810))
    for j,i in enumerate([s.start+12 for s in SHOTS]+[269]):
        views.paste(render(motion.at(timeline(i))).resize((480,270)), (480*(j%2),270*(j//2)))
    views.save(folder/"views.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("photo", "previous", "folder"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    study(args.photo, args.previous, args.folder)
