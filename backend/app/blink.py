"""Two-surface blink study. All distances live in the working image."""
from dataclasses import dataclass
from typing import TYPE_CHECKING

import cv2
import numpy as np

if TYPE_CHECKING:
    from .animation import Lid


def smooth(x):
    t = np.clip(x, 0, 1)
    return t*t*t*(10+t*(-15+6*t))


@dataclass(frozen=True)
class Cycle:
    closing: float
    contact: float
    opening: float
    depth: float
    skew: float = 0.  # seconds of inter-eye lead at mid-closure
    prepare: float = .075
    recover: float = .145

    def sample(self, t: float) -> tuple[float, float]:
        """Seconds relative to onset. Rim and surrounding tissues recover separately."""
        start = self.closing+self.contact
        end = start+self.opening
        engage = smooth((t+self.prepare)/(self.prepare+self.closing))
        release = 1-smooth((t-start)/(self.opening+self.recover))
        # Bias the peak speed earlier during reopening, with a soft final tail.
        u = np.clip((t-start)/self.opening, 0, 1)
        lift = smooth(u+.32*u*(1-u))
        depth = self.depth*smooth(t/self.closing)*(1-lift)
        return float(np.clip(depth,0,1)), float(engage*release*self.depth)


QUICK = Cycle(.125, .033, .18, 1.)
SOFT = Cycle(.155, .044, .215, 1., .006)
RELAX = Cycle(.155, .033, .215, .36, .005)


class Surface:
    """Lash ribbon, skin behind it, and lower rim over a stationary globe."""

    def __init__(self, lid: "Lid", side: int):
        self.lid = lid
        self.side = side
        self.rows, self.cols = np.indices((len(lid.y), len(lid.x)), dtype=np.float32)
        # Fit a smooth closing arc in corner-relative coordinates. The measured
        # lower margin can have a steep return at the temporal corner. Never
        # copy that hook into the upper lid.
        u = lid.u
        chord = (1-u)*lid.top[0]+u*lid.top[-1]
        mid = (u > .25) & (u < .75)
        bow = np.median((lid.bottom[mid]-chord[mid]) / lid.pin[mid])
        seam = chord+lid.pin*(bow-.048*lid.span)
        self.seam = np.clip(seam, lid.top+.38*lid.aperture, lid.bottom)
        self.travel = self.seam-lid.top
        self.lower = lid.bottom-self.seam
        self.lead = (u-.5)*side*lid.pin
        self.feather = max(1., .012*lid.span)
        self.edge = .053*lid.span

    def position(self, depth: float, skew: float = 0.) -> tuple[np.ndarray, np.ndarray]:
        """A bounded sub-frame lead shared across the arc; pin both end states."""
        q = float(depth)
        # Quintic speed at mid-closure is 1.875/duration. Offset both sides
        # equally, tapering to zero at complete closure and reopening.
        phase = q+q*(1-q)*(self.lead*.24+self.side*float(skew)*3.75/SOFT.closing)
        # Projection of rotation over a convex globe. Lower lid follows later.
        angle = (phase-.5)*1.24
        upper = .5 + np.sin(angle)/(2*np.sin(.62))
        return (self.lid.top+self.travel*upper.astype(np.float32),
                self.lid.bottom-self.lower*phase**1.45)

    def composite(self, image: np.ndarray, depth: float, skew: float = 0.):
        depth = float(depth)
        if depth <= 0:
            return
        lid = self.lid
        patch = image[lid.region]
        high, low = self.position(depth, skew)
        fall, rise = high-lid.top, lid.bottom-low
        distance = high-lid.y

        def sample(dy, dx=0.):
            return cv2.remap(patch, self.cols+dx, self.rows+dy, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)

        def mix(base, overlay, weight):
            if base.ndim == 3:
                weight = weight[..., None]
            return base+(overlay-base)*weight

        # Carry the observed edge at native scale. Keep the crease attached
        # to the socket, not the advancing lash edge. The newly uncovered
        # interval is backed by low-frequency colour from adjacent lid skin.
        edge = sample(-fall)
        crease = .13*fall*smooth(1+(lid.y-lid.top)/(.42*lid.span))
        skin = sample(-crease)
        gap = fall-crease
        fold = lid.top+crease-.122*lid.span
        # Sample behind the roots in *source* coordinates. A moving donor
        # line would sample lashes again and stamp a dark band onto the lid.
        progress = np.clip((lid.y-fold)/(gap+.065*lid.span),0,1)
        donor = sample(lid.top-lid.y-(.123-.027*progress)*lid.span)
        donor = cv2.GaussianBlur(donor, (0,0), max(1., .035*lid.span))
        reveal = smooth((lid.y-fold)/(.056*lid.span))*smooth(gap/(.065*lid.span))
        skin = mix(skin, donor, reveal)
        face = mix(skin, edge, smooth((self.edge*1.65-distance)/self.edge))
        lower_weight = smooth(1-(lid.y-low)/(.25*lid.span))
        medial = self.side*.011*lid.span*depth*lid.pin*lower_weight
        lower = sample(rise*lower_weight, -medial)
        lower_alpha = smooth((lid.y-low+self.feather)/self.feather)
        upper_alpha = smooth((distance+self.feather)/self.feather)
        patch[:] = mix(mix(patch, lower, lower_alpha), face, upper_alpha)
