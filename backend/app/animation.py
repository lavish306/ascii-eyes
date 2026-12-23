"""Inverse deformation in observed crop coordinates. No per-frame inference."""
import cv2
import numpy as np

from .edit import Pose, camera, ease
from .blink import Surface
from .enhancement import Planes
from .geometry import Eye


def supported(eye: Eye, shape: tuple[int, int]) -> bool:
    if len(eye.lid) != 16 or len(eye.iris) != 5:
        return False
    h, w = shape
    contour = np.array(eye.lid, np.float32) * np.float32([w, h])
    iris = np.array(eye.iris) * [w, h]
    span = eye.width*w
    radius = np.mean(np.linalg.norm(iris[1:] - iris[0], axis=1))
    return (span >= 45 and .10 < radius/span < .32
            and contour[8, 0]-contour[0, 0] > .8*span
            and .10 < (contour[12, 1]-contour[4, 1])/span < .55
            and cv2.pointPolygonTest(contour, tuple(iris[0]), True) > .04*span)


class Lid:
    """Observed cornea and two independently sampled, corner-pinned lid surfaces."""
    def __init__(self, eye: Eye, shape: tuple[int, int]):
        h, w = shape
        span = eye.width*w
        points = np.array(eye.lid)*[w, h]
        self.span = span
        self.iris = np.array(eye.iris[0])*[w, h]
        lo, hi = points.min(axis=0), points.max(axis=0)
        x0, y0 = np.maximum(0, lo - [.03*span, .52*span]).astype(int)
        x1, y1 = np.minimum([w, h], hi + [.03*span, .32*span]).astype(int)
        self.region = np.s_[y0:y1, x0:x1]
        x = np.arange(x0, x1, dtype=np.float32)
        left, right = points[[0, 8], 0]
        self.u = np.clip((x-left)/(right-left), 0, 1).astype(np.float32)
        self.pin = 4*self.u*(1-self.u)

        def arc(part):
            # Cubic interpolation along the contour, sampled at fixed x.
            path = np.pad(part, ((1,1),(0,0)), mode="edge")
            a, b, c, d = (path[i:i+8,None,:] for i in range(4))
            t = np.linspace(0, 1, 17)[None,:,None]
            curve = b + .5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a)))
            curve = curve.reshape(-1, 2)
            ordered = curve[curve[:, 0].argsort()]
            return np.interp(x, *ordered.T).astype(np.float32)

        self.top = arc(points[:9])
        self.bottom = arc(points[[0,15,14,13,12,11,10,9,8]])
        self.aperture = np.where(self.pin > 0, np.maximum(0, self.bottom-self.top), 0)
        self.bottom = self.top+self.aperture
        self.y = np.arange(y0, y1, dtype=np.float32)[:, None]
        self.x = x.astype(np.float32)
        radius = np.mean(np.linalg.norm(np.array(eye.iris[1:])*[w,h]-self.iris, axis=1))
        clearance = min(self.iris[0]-left, right-self.iris[0])-radius
        self.limit = max(0., min(.035*span, .185*radius, .3*clearance))
        # Keep one translation throughout the iris core. Blend into sclera
        # and taper to zero at both observed margins and canthi.
        rim = np.minimum(self.y-self.top, self.bottom-self.y)
        self.track = ease(rim/max(2., .28*radius))
        self.track *= 1-ease((abs(x-self.iris[0])-radius-self.limit)/(.16*span))
        self.visible = ease((rim-.012*span)/max(2.,.11*radius)).astype(np.float32)
        self.globe = (1-ease((abs(x-self.iris[0])-radius-self.limit)/(.16*span))).astype(np.float32)
        self.side = 0

    def excursion(self, pose):
        # Slight transient binocular difference; both eyes settle together.
        q = pose.gaze
        return float(.64*self.limit*q*(1+self.side*.065*(1-q)))

    def shift(self, image, surface, pose):
        """Move the exposed globe under fixed lids, excluding lash donors."""
        patch = image[self.region]
        x = surface.cols-self.excursion(pose)*self.globe
        def sample(a):
            return cv2.remap(a,x,surface.rows,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        alpha = self.visible*sample(self.visible)
        if patch.ndim == 3:
            alpha = alpha[...,None]
        patch[:] = patch+(sample(patch)-patch)*alpha

    def arcs(self, closure: float):
        # The centre leads the corners. Lower rim engages late in closure.
        closure = float(closure)
        travel = closure*(1 + .22*(1-closure)*self.pin)
        seam = self.bottom - (.085+.055*self.pin)*self.aperture
        return (self.top+(seam-self.top)*travel,
                self.bottom+(seam-self.bottom)*travel**2)

    def gaze(self, mx, my, pose):
        if pose.precision:
            return
        if pose.attention and pose.shot in (0,1,4):
            mx[self.region] -= self.limit*pose.gaze*self.track
            return
        distance = np.minimum(self.y-self.top, self.bottom-self.y)
        mask = ease(distance/(.068*self.span))
        mask *= 1-ease((abs(self.x-self.iris[0])/self.span-.20)/.18)
        mx[self.region] -= .054*self.span*pose.gaze*mask
        my[self.region] -= .039*self.span*pose.down*mask
        if pose.narrow:
            # Displace only the observed rims. Both weights vanish at the
            # corners and rapidly fall to zero toward the pupil.
            outer = np.exp(-((self.y-self.top)/(.097*self.span))**2)
            inner = np.exp(-((self.y-self.bottom)/(.09*self.span))**2)
            my[self.region] += pose.narrow*self.aperture*(.062*inner-.075*outer)

    def close(self, tone: np.ndarray, closure: float, mesh: bool = True):
        """Fold the skin behind an intact lash strip; composite over the globe."""
        upper, lower = self.arcs(closure)
        descent = upper-self.top
        rise = self.bottom-lower
        distance = upper-self.y
        if mesh:
            # Inverse piecewise linear mesh. Lash thickness is conserved and
            # the crease travels only a fraction of the leading edge distance.
            lash = .062*self.span
            fold = .19*self.span + .73*descent
            first = np.clip((distance-lash)/(fold-lash), 0, 1)
            second = np.clip((distance-fold)/(.28*self.span+.27*descent), 0, 1)
            offset = descent*(1-.73*first-.27*second)
        else:
            offset = descent*ease(1-distance/(.39*self.span+descent))
        lower_offset = rise*ease(1-(self.y-lower)/(.24*self.span+rise))
        strip = tone[self.region]
        rows, cols = np.indices(strip.shape[:2], dtype=np.float32)
        def sample(dy):
            return cv2.remap(strip, cols, rows+dy, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
        feather = max(1., .008*self.span)
        lid = sample(-offset)
        cheek = sample(lower_offset)
        under = ease((self.y-lower+feather)/feather)
        over = ease((distance+feather)/feather)
        if strip.ndim == 3:
            under, over = under[...,None], over[...,None]
        # No interpolation through the iris, even on the fully closed frame.
        strip[:] = (strip*(1-under)+cheek*under)*(1-over)+lid*over


class Motion:
    def __init__(self, planes: Planes, eyes: tuple[Eye, Eye]):
        self.planes = planes
        self.eyes = eyes
        h, w = planes.tone.shape
        self.y, self.x = np.indices((h, w), dtype=np.float32)
        self.lids = ([Lid(e, (h, w)) for e in eyes]
                     if all(supported(e, (h, w)) for e in eyes) else [])
        self.surfaces = [Surface(lid, side) for lid, side in zip(self.lids, (1, -1))]
        if self.lids:
            fraction = min(l.limit/l.span for l in self.lids)
            for lid, side in zip(self.lids, (-1,1)):
                lid.side = side
                lid.limit = fraction*lid.span
        self.mx, self.my = np.empty_like(self.x), np.empty_like(self.y)
        self.brow = np.zeros((h, w), np.float32)
        self.socket = np.zeros_like(self.brow)
        self.cheek = np.zeros_like(self.brow)
        for e in eyes:
            if e.brow:
                bx, by = np.mean(e.brow, axis=0)*[w, h]
                span = e.width*w
                self.brow += .035*span*np.exp(-((self.x-bx)/(.82*span))**2
                                              -((self.y-by)/(.40*span))**2)
                u, v = (self.x-e.center[0]*w)/span, (self.y-e.center[1]*h)/span
                self.socket += span*np.exp(-6*u*u-44*(v+.26)**2)
                self.cheek += span*np.exp(-3*u*u-15*(v-.31)**2)

    def deform(self, pose: Pose, mesh: bool | None = None, *,
               source: np.ndarray | None = None) -> np.ndarray:
        """One Motion per job; reuse coordinate buffers for RGB and tone."""
        mx, my = self.mx, self.my
        np.copyto(mx, self.x)
        np.copyto(my, self.y)
        if self.lids:
            for lid in self.lids:
                lid.gaze(mx, my, pose)
            my -= self.socket*(.027*pose.down+(.0015 if pose.precision else .006)*pose.gaze)
            my += self.cheek*(.009*pose.response+.007*pose.down+.006*pose.breath+.014*pose.narrow)
        my += pose.lift*self.brow
        tone = cv2.remap(self.planes.tone if source is None else source, mx, my, cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)
        if pose.precision and pose.gaze:
            for surface in self.surfaces:
                surface.lid.shift(tone,surface,pose)
        if pose.blink:
            for surface in self.surfaces:
                if mesh is None:
                    surface.composite(tone, pose.blink, pose.skew)
                else:
                    surface.lid.close(tone, pose.blink, mesh)
        return tone

    def at(self, pose: Pose) -> Planes:
        h, w = self.x.shape
        affine = camera(self.eyes, pose)
        affine[:,2] *= [w,h]
        def project(a):
            return cv2.warpAffine(a, affine, (w,h), borderMode=cv2.BORDER_REPLICATE)
        tone, focus = project(self.deform(pose)), project(self.planes.focus)
        return Planes(tone, cv2.Sobel(tone, -1, 1, 0, scale=.125),
                      cv2.Sobel(tone, -1, 0, 1, scale=.125), focus)
