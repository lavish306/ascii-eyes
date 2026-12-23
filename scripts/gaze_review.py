"""Compare two decoded edits at their original cadence, in a private directory."""
import argparse
import json
from pathlib import Path

import cv2
from PIL import Image, ImageDraw

from backend.app.video import encode, verify


def compare(before, after, folder):
    folder.mkdir(parents=True, exist_ok=False)
    sheet = Image.new("RGB", (1920, 8*178), "#10131c")
    samples = (10, 14, 20, 29, 49, 52, 61, 73, 239, 242, 244, 247, 251, 269)

    def frames():
        for k, (path, start, stop, name) in enumerate((
            (before,0,87,"A   Opening / baseline"), (after,0,87,"B   Opening / trial"),
            (before,222,270,"C   Ending / baseline"), (after,222,270,"D   Ending / trial"),
        )):
            cap = cv2.VideoCapture(str(path))
            try:
                cap.set(cv2.CAP_PROP_POS_FRAMES,start)
                for i in range(start,stop):
                    ok, frame = cap.read()
                    if not ok:
                        raise RuntimeError(f"Missing frame {i}")
                    im = Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                    if i in samples:
                        tile = im.crop((0,338,1920,938))
                        tile.save(folder/f"{name[0]}-{i:03}.png")
                        n = samples.index(i)
                        x, y = n%4*480, (n//4*2+k%2)*178
                        sheet.paste(tile.resize((480,150)), (x,y))
                        ImageDraw.Draw(sheet).text((x+6,y+153),f"{name}   {i}",font_size=16)
                    ImageDraw.Draw(im).text((28,24),name,font_size=31,stroke_width=2,stroke_fill="black")
                    yield im
            finally:
                cap.release()

    info = verify(after)
    (folder/"probe.json").write_text(json.dumps(info,indent=2))
    encode(frames(),folder/"comparison.mp4")
    sheet.save(folder/"contact.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("before","after","folder"):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    compare(args.before,args.after,args.folder)
