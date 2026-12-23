"""Generate local review evidence from the encoded file, not the render cache."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from backend.app.config import FPS, FRAMES, EXPORT_FRAMES, Problem
from backend.app.media import probe
from backend.app.edit import SHOTS
from backend.app.video import verify

SAMPLES = (0, 32, 45, 61, 88, 108, 130, 151, 181, 203, 237, 269)


def panel(sheet, im, j, index, shots):
    x, y = j % 3 * 480, j // 3 * 294
    sheet.paste(im.resize((480, 270), Image.Resampling.LANCZOS), (x, y))
    shot = next(s for s in shots if s.start <= index < s.stop)
    ImageDraw.Draw(sheet).text((x+8, y+274), f"{index:03}    {index/FPS:.2f} s    {shot.name}",
                               fill="#e7dcc6")


def compare(previous: Path, folder: Path, *, retimed=False):
    """Use matching timestamps so the removed closure is easy to compare."""
    indices = (32, 73, 108, 151, 203, 269)
    sheet = Image.new("RGB", (960, 6*294), "#10131c")
    draw = ImageDraw.Draw(sheet)
    cap = cv2.VideoCapture(str(previous))
    old_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    new_count = int(json.loads((folder/"ffprobe.json").read_text())["streams"][0]["nb_frames"])
    try:
        for j, i in enumerate(indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, round(i*(old_count-1)/(FRAMES-1)))
            ok, frame = cap.read()
            if not ok:
                raise Problem("decode", "Cannot compare the previous export.")
            before = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            current=round(i*(new_count-1)/(FRAMES-1)) if retimed else i+new_count-FRAMES
            with Image.open(folder/f"frame-{current:03}.png") as after:
                for col, im in enumerate((before,after)):
                    sheet.paste(im.resize((480,270)),(480*col,294*j))
                    label = "Previous" if not col else "New edit"
                    index=current if col else round(i*(old_count-1)/(FRAMES-1))
                    draw.text((480*col+8,294*j+274), f"{label}    {index/FPS:.2f} s", fill="#e7dcc6")
    finally:
        cap.release()
    sheet.save(folder/"comparison.png")


def inspect(path: Path, folder: Path, *, retimed=False) -> None:
    streams = probe(path)["streams"]
    count = EXPORT_FRAMES if streams[0].get("nb_frames")==str(EXPORT_FRAMES) else FRAMES
    report = verify(path,seconds=count//FPS,audio=len(streams)==2)
    shots = [replace(s,start=round(s.start*count/FRAMES),stop=round(s.stop*count/FRAMES)) for s in SHOTS]
    samples = [round(i*(count-1)/(FRAMES-1)) for i in (*SAMPLES,73)]
    if count==EXPORT_FRAMES and not retimed:
        delay=count-FRAMES
        shots=[replace(SHOTS[0],name="Assembly",stop=delay)]
        shots.extend(replace(s,start=s.start+delay,stop=s.stop+delay) for s in SHOTS)
        samples=[delay+i for i in (*SAMPLES,73)]
    folder.mkdir(parents=True, exist_ok=False)
    (folder/"ffprobe.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    sheet = Image.new("RGB", (3*480, 4*294), "#10131c")
    video = cv2.VideoCapture(str(path))
    previous = None
    changes = []
    try:
        for i in range(count):
            shot = next(s for s in shots if s.start <= i < s.stop)
            if i == shot.start:
                detail = Image.new("RGB", (1440, 588), "#10131c")
                picks = np.linspace(shot.start, shot.stop-1, 6).round().astype(int).tolist()
            ok, frame = video.read()
            if not ok:
                raise Problem("decode", f"Frame {i} missing.")
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if previous is not None:
                changes.append(float(cv2.absdiff(gray, previous).mean()))
            previous = gray
            if i in samples or i in picks:
                im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            if i in samples:
                im.save(folder/f"frame-{i:03}.png")
            if i in samples[:-1]:
                panel(sheet, im, samples.index(i), i, shots)
            if i in picks:
                panel(detail, im, picks.index(i), i, shots)
            if i+1 == shot.stop:
                detail.save(folder/f"shot-{shots.index(shot)+1}.png")
    finally:
        video.release()
    sheet.save(folder/"contact.png")
    print("Mean absolute decoded luma change (8-bit), median / max:")
    groups = [(s.name, changes[s.start:s.stop-1]) for s in shots]
    for label, delta in groups + [("final hold", changes[-17:])]:
        print(label, round(float(np.median(delta)), 4), round(max(delta), 4))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("movie", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--retimed",action="store_true",help="Inspect the previous stretched 15-second edit")
    args = parser.parse_args()
    inspect(args.movie, args.directory,retimed=args.retimed)
    if args.previous:
        compare(args.previous, args.directory,retimed=args.retimed)
