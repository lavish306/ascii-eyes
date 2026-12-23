"""Offline single-surface thin-plate spline control for the blink study."""
import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from backend.app.animation import Motion
from backend.app.detection import detect
from backend.app.enhancement import enhance
from backend.app.geometry import compose
from backend.app.ingest import load


def spline(surface, depth):
    lid = surface.lid
    high, low = surface.position(depth)
    ids = [np.argmin(abs(lid.u-t)) for t in np.linspace(.08,.92,9)]
    x = lid.x[ids]
    # Inverse interpolation: constrain both observed boundaries, corners,
    # crease and cheek. Never fit exactly coincident controls.
    pins = [(lid.x[i],lid.top[i],0.) for i in (0,-1)]
    for dest, src in ((high,lid.top),(low,lid.bottom)):
        pins.extend(zip(x,dest[ids],src[ids]-dest[ids]))
    for a in (lid.top-.22*lid.span,lid.bottom+.18*lid.span):
        pins.extend(zip(x,a[ids],np.zeros(len(x))))
    pins = np.array(pins)
    points = pins[:,:2]/lid.span
    def radial(p):
        r2 = ((p[:,None]-points)**2).sum(axis=2)
        return r2*np.log(r2+1e-12)
    def affine(p):
        return np.column_stack((np.ones(len(p)),p))
    a = affine(points)
    system = np.block([[radial(points)+np.eye(len(points))*.0001,a],
                       [a.T,np.zeros((3,3))]])
    weights = np.linalg.solve(system,np.r_[pins[:,2],np.zeros(3)])
    y,x = np.mgrid[lid.y.min():lid.y.max():65j,lid.x.min():lid.x.max():97j]
    query = np.column_stack((x.ravel(),y.ravel()))/lid.span
    shift = (np.column_stack((radial(query),affine(query)))@weights).reshape(x.shape)
    return cv2.resize(shift.astype(np.float32),surface.rows.shape[::-1],interpolation=cv2.INTER_CUBIC)


def study(photo: Path, output: Path):
    src = load(photo)
    scene = compose(src,detect(src))
    motion = Motion(enhance(scene),scene.crop_eyes)
    original = motion.planes.tone
    views = []
    for depth in (.36,.85):
        warped = original.copy()
        layered = original.copy()
        for surface in motion.surfaces:
            strip = warped[surface.lid.region]
            shift = spline(surface,depth)
            strip[:] = cv2.remap(strip,surface.cols,surface.rows+shift,cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REPLICATE)
            surface.composite(layered,depth)
        mid = round(original.shape[0]*np.mean([e.center[1] for e in scene.crop_eyes]))
        views.extend(a[max(0,mid-130):mid+116] for a in (warped,layered))
    with output.open("xb") as f:
        Image.fromarray((np.vstack(views)*255).astype(np.uint8)).save(f,format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("photo",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    study(args.photo,args.output)
