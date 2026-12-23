from dataclasses import dataclass

import cv2
import numpy as np

from .geometry import Composition
from .config import SIZE


@dataclass(frozen=True)
class Planes:
    tone: np.ndarray
    dx: np.ndarray
    dy: np.ndarray
    focus: np.ndarray


def enhance(scene: Composition, local: float = .32, *, refine: bool = True) -> Planes:
    x, y, right, bottom = scene.box
    width = SIZE[0] * 2 // 3 if refine else SIZE[0] // 2
    height = round(width * (bottom - y) / (right - x))
    patch = scene.source.rgb[y:bottom, x:right]
    small = cv2.resize(patch, (width, height), interpolation=(
        cv2.INTER_AREA if patch.shape[1] > width else cv2.INTER_CUBIC))
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    equal = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(10, 6)).apply(gray)
    tone = cv2.addWeighted(gray, 1 - local, equal, local, 0).astype(np.float32)
    lo, hi = np.percentile(tone, [1, 99.7])
    tone = (tone - max(0., lo - 8)) / max(95., hi - max(0., lo - 8))
    tone = tone.astype(np.float32)
    yy, xx = np.ogrid[:height, :width]
    focus = np.zeros_like(tone)
    for eye in scene.crop_eyes:
        ex, ey = eye.center
        radius = eye.width * width
        for shift, strength in [(0, 1), (-.52, .5)]:
            u = (xx - ex * width) / radius
            v = (yy - ey * height) / radius - shift
            np.maximum(focus, strength * np.exp(-3 * u**2 - 13 * v**2), out=focus)
    fine = cv2.GaussianBlur(tone, (0, 0), 1.15)
    fine += focus * (tone - fine) * .7
    # Local adaptation separates dark iris detail from the eye socket.
    surround = cv2.GaussianBlur(fine, (0, 0), 11)
    fine += .48 * focus * (fine - surround)
    fine = np.maximum(fine, 0) ** (.97 - .24 * focus)
    detail = fine - cv2.GaussianBlur(fine, (0, 0), 3)
    tone = fine + (.24 + .68 * focus) * detail
    if refine:
        # Only strengthen ridges that exist in the source. Restrict the
        # response to the measured lash lines and corneal disk.
        for eye in scene.crop_eyes:
            if len(eye.lid) != 16 or len(eye.iris) != 5:
                continue
            span = eye.width*width
            points = np.rint(np.array(eye.lid)*[width,height]).astype(np.int32)
            band = np.zeros_like(tone)
            cv2.polylines(band, [points], True, 1., max(1, round(.105*span)))
            band = cv2.GaussianBlur(band, (0,0), .038*span)
            iris = np.array(eye.iris)*[width,height]
            r = np.mean(np.linalg.norm(iris[1:]-iris[0], axis=1))
            disk = np.exp(-(((xx-iris[0,0])**2+(yy-iris[0,1])**2)/max(1,r*r))**2)
            ridge = cv2.morphologyEx(fine, cv2.MORPH_BLACKHAT,
                                     cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)))
            tone -= .56*band*np.minimum(ridge,.16)
            tone += .42*disk*np.clip(fine-cv2.GaussianBlur(fine,(0,0),6),-.14,.14)
            np.maximum(focus, .88*band, out=focus)
    return Planes(tone.clip(0, 1), cv2.Sobel(fine, -1, 1, 0, scale=.125),
                  cv2.Sobel(fine, -1, 0, 1, scale=.125), focus)
