"""Synchronous, full-width decoded A/B and temporal differences."""
import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from backend.app.config import FRAMES
from backend.app.video import encode, verify


def compare(before, after, folder):
    for movie in (before,after):
        verify(movie)
    folder.mkdir(parents=True,exist_ok=False)
    rows = []
    picks = (32,33,34,35,37,42,43,51,61,68,69,70,71,75,79,196)
    sheet = Image.new("RGB",(1440,8*406),"#10131c")

    def sequence():
        caps = [cv2.VideoCapture(str(p)) for p in (before,after)]
        previous = [None,None]
        try:
            for i in range(FRAMES):
                pair = Image.new("RGB",(1920,1080))
                changes = []
                for j,cap in enumerate(caps):
                    ok,bgr = cap.read()
                    if not ok:
                        raise RuntimeError(f"Missing frame {i}")
                    gray = cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
                    changes.append(cv2.absdiff(gray,previous[j]).mean() if i else 0.)
                    previous[j] = gray
                    top = 245 if 87 <= i < 129 else 340
                    strip = Image.fromarray(cv2.cvtColor(bgr[top:top+540],cv2.COLOR_BGR2RGB))
                    pair.paste(strip,(0,j*540))
                    ImageDraw.Draw(pair).text((10,j*540+8),("Approved","Precision")[j]+f"   {i}",
                                              font_size=24,stroke_width=2,stroke_fill="black")
                rows.append([i,*changes,cv2.absdiff(*previous).mean()])
                if i in picks:
                    n = picks.index(i)
                    sheet.paste(pair.resize((720,405)),(720*(n%2),406*(n//2)))
                    if i in (34,61,69,196):
                        pair.save(folder/f"pair-{i}.png")
                yield pair
        finally:
            for cap in caps:
                cap.release()

    encode(sequence(),folder/"comparison.mp4")
    sheet.save(folder/"opening.png")
    np.savetxt(folder/"changes.csv",rows,delimiter=",",fmt="%.6f",comments="",
               header="frame,approved_temporal,precision_temporal,between_encodes")
    for start,end in ((1,43),(44,87),(181,270),(253,270)):
        print(start,end,np.max(rows[start:end],axis=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("before","after","folder"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    compare(args.before,args.after,args.folder)
