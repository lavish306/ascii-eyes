"""A separate six-second type animation. The original edit starts at frame 180."""
import cv2
import numpy as np
from PIL import Image

from .atlas import calibrate
from .config import EXPORT_FRAMES, FRAMES, SIZE, Theme
from .rendering import select

INTRO = EXPORT_FRAMES - FRAMES


def smooth(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)


def assemble(planes, first):
    theme = Theme(columns=160)
    atlas = calibrate(theme)
    _, h, w = atlas.masks.shape
    cols = theme.columns
    width, height = SIZE
    rows = height//h
    ids = select(planes, atlas, (cols, rows))
    tone = cv2.resize(planes.tone, (cols, rows), interpolation=cv2.INTER_AREA)
    y, x = np.nonzero(ids != atlas.chars.index(" "))
    stamps = (atlas.masks[ids[y,x]] * np.clip(tone[y,x,None,None]*1.4, .11, 1)).astype(np.uint8)
    # A shallow inward arc per cell. Each glyph arrives at its own grid point.
    rng = np.random.default_rng(715)
    u, v = x/cols-.5, y/rows-.5
    delay = 6 + 47*np.hypot(u,v) + 29*rng.random(len(x))
    dx, dy = 480*u-165*v, 350*v+145*u
    x, y = x*w, y*h+(height-rows*h)//2
    sy, sx = np.indices((h,w))
    palette = np.rint(np.arange(256)[:,None]*np.array(theme.ink)/255).astype(np.uint8)
    held = None
    # Keep the grid registered with the final shot; reveal details from
    # the eye line outwards, with a small phase difference per character.
    gy,gx=np.mgrid[:rows,:cols]
    phase=rng.random((rows,cols))
    start=.19*np.abs(gy/rows-.5)*2+.13*phase
    start+=.06*np.abs(gx/cols-.5)*2
    def cell_map(values):
        return cv2.resize(values.astype(np.uint8),SIZE,interpolation=cv2.INTER_NEAREST)
    for i in range(INTRO):
        if held is None:
            mask = np.zeros((height,width), np.uint8)
            distance = 1-smooth((i-delay)/60)
            left = x + np.rint(dx*distance).astype(int)
            top = y + np.rint(dy*distance).astype(int)
            use = (i>=delay)&(left>=0)&(left<=width-w)&(top>=0)&(top<=height-h)
            # No brightness envelope: each mark enters at its final ink value.
            np.maximum.at(mask,(top[use,None,None]+sy,left[use,None,None]+sx),stamps[use])
            frame = Image.fromarray(cv2.merge([cv2.LUT(mask,palette[:,k]) for k in range(3)]))
            if i>=129:
                held = frame
        elif i<140:
            frame = held
        else:
            t=(i-139)/(INTRO-139)
            # Brief local ink modulation, without a global brightness pulse.
            pulse=np.sin(2*np.pi*(phase+2.1*t))*np.sin(np.pi*min(1,t*2))**2
            ink=cell_map(np.rint(255*(1-.105*(1+pulse)/2*np.sin(np.pi*min(1,t*2))**2)))
            source=Image.composite(held,Image.new("RGB",SIZE),Image.fromarray(ink))
            amount=smooth((t-start)/.62)
            mask=cell_map(np.rint(255*(.38*smooth(t)+.62*amount)))
            frame=Image.composite(first,source,Image.fromarray(mask))
        yield frame
