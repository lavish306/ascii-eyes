"""Build the public demo's ink densities from the supplied fictional close-up."""
import json
from pathlib import Path
import cv2
import numpy as np


def grid(source, cols):
    rows = round(cols*.51)
    gray = cv2.resize(source,(cols,rows),interpolation=cv2.INTER_AREA).astype(float)
    detail = gray-cv2.GaussianBlur(gray,(0,0),1.3)
    density = np.clip((221-gray-detail*.85)/198,0,1)
    y,x = np.mgrid[-1:1:complex(rows),-1:1:complex(cols)]
    falloff = np.clip((1.04-x**6-y**2)/.47,0,1)
    jitter=np.random.default_rng(381).uniform(-.95,.95,gray.shape)
    levels = np.rint(np.clip((15*density+jitter)*falloff,0,15)).astype(int)
    return ["".join(format(k,"x") for k in row) for row in levels]


if __name__=="__main__":
    photo=cv2.imread("frontend/public/guide-1.jpg",cv2.IMREAD_GRAYSCALE)
    assert photo.shape==(1402,1122)
    crop=photo[325:1190]
    Path("frontend/app/portrait.json").write_text(json.dumps(
        {key:grid(crop,n) for key,n in [("wide",112),("compact",78)]},indent=2)+"\n")
