"""Offline review of consented photographs. No identity inference or scoring."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from backend.app import media
from backend.app.animation import Motion, supported
from backend.app.config import FPS, FRAMES, MODEL_HASH, Problem, SIZE, Theme
from backend.app.detection import detect
from backend.app.edit import camera, timeline
from backend.app.enhancement import enhance
from backend.app.geometry import compose
from backend.app.ingest import load
from backend.app.pipeline import frames, validate_motion
from backend.app.rendering import render
from backend.app.video import encode
from scripts.inspect_output import inspect

ROOT = media.ROOT/"runtime/evaluation"
FIELDS = ("landmarks", "iris_pupil", "lids", "lashes", "crop", "ascii",
          "gaze", "blink", "ending", "flicker", "video_at_1x", "decision")


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")


def trajectory(motion, folder):
    """Plot horizontal control paths, keeping projection separate from anatomy."""
    rows = []
    for i in range(87):
        old, new = timeline(i), timeline(i, precision=True)
        a = camera(motion.eyes, old)
        row = [i]
        for eye, lid in zip(motion.eyes, motion.lids):
            scale = float(a[0,0])*SIZE[0]/motion.x.shape[1]
            cx = float((a @ np.r_[eye.iris[0],1])[0])*SIZE[0]
            row.extend([cx,.054*lid.span*old.gaze*scale,lid.excursion(new)*scale])
        rows.append(row)
    data = np.array(rows)
    np.savetxt(folder/"trajectory.csv",data,delimiter=",",fmt="%.5f",comments="",
               header="frame,L_camera_x,L_approved_dx,L_precision_dx,R_camera_x,R_approved_dx,R_precision_dx")
    im = Image.new("RGB",(1200,600),"#10131c")
    draw = ImageDraw.Draw(im)
    for k in range(2):
        y = 300*k
        draw.text((20,y+12),("Left" if not k else "Right")+" in image | projected horizontal pixels",font_size=20)
        for start,end in ((0,43),(43,87)):
            x = 32+13*np.arange(start,end)
            part = data[start:end,1+3*k:4+3*k].copy()
            part[:,0] -= part[0,0]
            limit = max(1.,float(abs(part).max()))
            draw.line((x[0],y+156,x[-1],y+156),fill="gray")
            draw.text((x[0],y+42),f"Frames {start}-{end-1}   +/-{limit:.1f} px",font_size=14)
            for col,color in enumerate(("#a196ff","#f4be68","#69efcf")):
                draw.line(list(zip(x.tolist(),(y+156-87*part[:,col]/limit).tolist())),fill=color,width=3)
                if not start:
                    draw.text((32+380*col,y+262),("Camera from cut","Approved gaze","Precision gaze")[col],
                              fill=color,font_size=18)
    im.save(folder/"trajectory.png")


def overview(folder):
    sheet = Image.new("RGB",(1440,3*295),"#10131c")
    for i,name in enumerate(("upright","landmarks","crop","static","decoded/frame-032",
                             "decoded/frame-061","decoded/frame-108","decoded/frame-151","decoded/frame-203")):
        path = folder/(name+".png")
        x,y = 480*(i%3),295*(i//3)
        if path.exists():
            with Image.open(path) as im:
                sheet.paste(ImageOps.pad(im,(480,270),color="#10131c"),(x,y))
        ImageDraw.Draw(sheet).text((x+5,y+271),name if path.exists() else "Unavailable: "+name,font_size=15)
    sheet.save(folder/"overview.png")


def evaluate(photo, folder, precision=False):
    folder.mkdir(parents=True,exist_ok=False)
    start = perf_counter()
    report = dict(file=photo.name, category=photo.parent.name, warnings=[],
                  settings=dict(profile="precision" if precision else "refined",theme=asdict(Theme()),
                                size=SIZE,fps=FPS,frames=FRAMES,model=MODEL_HASH,
                                opencv=cv2.__version__,audio_filter=media.audio_filter()),
                  completed=[], visual="pending")
    stage = "consent"
    try:
        sidecar = photo.with_name(photo.name+".json")
        if not sidecar.is_file():
            raise Problem("consent","Add a private consent and characteristics sidecar.")
        meta = json.loads(sidecar.read_text(encoding="utf-8-sig"))
        if (not isinstance(meta,dict) or meta.get("consent") is not True
                or not isinstance(meta.get("subject"),str) or not meta["subject"].strip()):
            raise Problem("consent","Confirm consent and assign an anonymous subject code.")
        report["input"] = meta
        stage = "validation"
        src = load(photo)
        report.update(sha256=sha256(photo.read_bytes()).hexdigest(),size=src.original_size,
                      orientation=src.orientation)
        image = Image.fromarray(src.rgb)
        image.save(folder/"upright.png")
        report["completed"].append(stage)
        stage = "detection"
        pair = detect(src)
        report["pair"] = asdict(pair)
        report["warnings"].append("Cascade margin is not a probability." if pair.confidence is not None
                                  else "No numerical detection score returned.")
        report["completed"].append(stage)
        stage = "composition"
        overlay = image.copy()
        draw = ImageDraw.Draw(overlay)
        for eye in pair.eyes:
            x,y = eye.center
            r = eye.width/2
            draw.rectangle((x-r,y-r,x+r,y+r),outline="cyan",width=2)
            for points,color in ((eye.lid,"yellow"),(eye.brow,"orange"),(eye.iris,"lime")):
                for a,b in points:
                    draw.ellipse((a-2,b-2,a+2,b+2),fill=color)
        overlay.save(folder/"landmarks.png")
        scene = compose(src,pair)
        report["crop"] = scene.box
        draw.rectangle(scene.box,outline="white",width=2)
        overlay.save(folder/"landmarks.png")
        image.crop(scene.box).save(folder/"crop.png")
        report["completed"].append(stage)
        stage = "static"
        planes = enhance(scene)
        render(planes).save(folder/"static.png")
        report["completed"].append(stage)
        stage = "motion"
        motion = Motion(planes,scene.crop_eyes)
        report["supported"] = [bool(supported(e,planes.tone.shape)) for e in scene.crop_eyes]
        report["warnings"].append("Iris centres estimated; no independent pupil fit. Inspect lids and lashes.")
        validate_motion(scene,motion)
        trajectory(motion,folder)
        report["completed"].append(stage)
        stage = "video"
        movie = folder/"portrait.mp4"
        encode(frames(motion,precision=precision),movie)
        report["completed"].append(stage)
        stage = "decoded_review"
        inspect(movie,folder/"decoded")
        report["audio"] = media.execute("ffmpeg","-i",movie,"-vn","-c:a","copy","-f","hash","-").strip()
        report["completed"].append(stage)
        report["outcome"] = "verified_pending_visual_review"
    except Problem as exc:
        report.update(outcome="rejected" if stage in ("consent","validation","detection","composition","motion")
                      else "failed",stage=stage,code=exc.code,reason=str(exc))
    except Exception as exc:
        report.update(outcome="failed",stage=stage,code=type(exc).__name__,reason=str(exc))
    report["seconds"] = round(perf_counter()-start,3)
    save(folder/"report.json",report)
    save(folder/"review.json",dict.fromkeys(FIELDS,"unreviewed"))
    overview(folder)
    return report


def run(root, name, precision):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",name):
        raise ValueError("Use a new alphanumeric run label.")
    photos = sorted(p for kind in ("full-face","close-up") for p in (root/"inbox"/kind).glob("*")
                    if p.is_file() and not p.is_symlink() and p.suffix.lower() != ".json")
    if not photos:
        raise ValueError("No inputs in inbox/full-face or inbox/close-up.")
    out = root/"runs"/name
    out.mkdir(parents=True,exist_ok=False)
    index = []
    for n,photo in enumerate(photos,1):
        folder = out/f"{n:03}"
        result = evaluate(photo,folder,precision)
        index.append(dict(case=folder.name,subject=result.get("input",{}).get("subject"),
                          file=result["file"],category=result["category"],outcome=result["outcome"],
                          seconds=result["seconds"],reason=result.get("reason")))
        save(out/"index.json",index)
        print(folder.name,result["outcome"],result.get("reason",""),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--precision",action="store_true")
    args = parser.parse_args()
    cv2.setNumThreads(2)
    run(ROOT,args.name,args.precision)
