"""Frame-accurate edit of the fixed nine-second master excerpt."""
from dataclasses import dataclass
from math import sin, pi

import numpy as np

from .blink import RELAX, smooth
from .config import FPS, FRAMES


def ease(x):
    u = np.clip(x, 0, 1)
    return u*u*(3 - 2*u)


@dataclass(frozen=True)
class Shot:
    name: str
    start: int
    stop: int
    scale: tuple[float, float]
    level: float  # Position of eye line within the destination
    pan: tuple[float, float]
    detail: bool = False


# Boundaries follow spectral attacks at 1.425, 2.885, 4.305 and 6.015 s.
SHOTS = (
    Shot("First look", 0, 43, (1.18, 1.245), .57, (0, 0)),
    Shot("Glance", 43, 87, (1.018, 1.025), .61, (-.008, .01)),
    Shot("Pause", 87, 129, (1.19, 1.17), .48, (.01, -.005)),
    Shot("Soft expression", 129, 180, (2.34, 2.34), .55, (-.045, .008), True),
    Shot("Eye contact", 180, FRAMES, (1.15, 1.26), .56, (0, 0)),
)


@dataclass(frozen=True)
class Pose:
    blink: float
    gaze: float
    lift: float
    zoom: float
    drift: float
    exposure: float
    down: float = 0
    breath: float = 0
    shot: int = 0
    narrow: float = 0
    response: float = 0
    skew: float = 0
    attention: bool = False
    precision: bool = False


def opening(index: float) -> float:
    """One fixation across the cut. Resolve the fast part over three samples."""
    def step(start, duration):
        u = np.clip((index-start)/duration, 0., 1.)
        return float(smooth(u+.16*u*(1-u)))
    acquire = .92*step(32,3.5)+.08*step(33,7)
    release = .95*step(67,4.5)+.05*step(69,9)
    return acquire*(1-release)


def timeline(index: int, *, attention: bool = False, precision: bool = False) -> Pose:
    if attention and precision:
        raise ValueError("Choose one gaze profile.")
    if not 0 <= index < FRAMES:
        raise IndexError(index)
    number = next(i for i, s in enumerate(SHOTS) if s.start <= index < s.stop)
    s = SHOTS[number]
    local = index-s.start
    duration = s.stop-s.start-1
    u = ease(local/(duration-17 if s is SHOTS[-1] else duration))

    def beat(start, peak, leave, end):
        return ease((local-start)/(peak-start)) * (1-ease((local-leave)/(end-leave)))

    def fixation(start, peak, leave, end):
        # Short acquisition, slower release. Zero velocity and acceleration
        # at each join, with a slightly earlier peak velocity on acquisition.
        t = np.clip((local-start)/(peak-start), 0., 1.)
        return float(smooth(t+.22*t*(1-t))*(1-smooth((local-leave)/(end-leave))))

    gaze = down = lift = blink = response = skew = 0.
    if number == 0:
        lift = .25*beat(0, 24, 25, 42)
        if attention:
            gaze = -.26*fixation(10, 16, 24, 34)
    elif number == 1:
        gaze = beat(4, 11, 28, 36)
        if attention:
            gaze = fixation(6, 12, 25, 34)
        lift = .64*beat(5, 16, 26, 43)
    elif number == 2:
        # One incomplete blink. Preserve the original gaze and camera.
        blink, response = RELAX.sample((local-16)/FPS)
        skew = RELAX.skew
        lift = -.17*response
    elif number == 3:
        down = beat(5, 15, 27, 43)
        lift = -.55*beat(5, 21, 23, 49)
    else:
        gaze = -.087*beat(12, 16, 25, 31)
        if attention:
            gaze += .145*fixation(59, 63, 64, 71)
        lift = .42*beat(2, 23, 34, 68)
    precision = precision and number < 2
    if precision:
        gaze = opening(index)
    return Pose(blink, gaze, lift, s.scale[0]+u*(s.scale[1]-s.scale[0]),
                s.pan[0]+u*(s.pan[1]-s.pan[0]), .84+.16*ease(index/10),
                down, sin(pi*u)**2, number, response=response, skew=skew,
                attention=attention, precision=precision)


def camera(eyes, pose: Pose) -> np.ndarray:
    """Source-normalised viewport mapped to unit output, clipped to valid pixels."""
    shot = SHOTS[pose.shot]
    detail = shot.detail and all(e.lid for e in eyes)
    targets = [max(eyes, key=lambda e: e.width)] if detail else eyes
    points = [point for e in targets for point in
              (e.lid or ((e.center[0]-.47*e.width, e.center[1]),
                         (e.center[0]+.47*e.width, e.center[1])))]
    lo, hi = np.min(points, axis=0), np.max(points, axis=0)
    size = min(1., max(1/pose.zoom, float(np.max(hi-lo))+.085))
    wanted = (lo+hi)/2 - size*np.array([.5+pose.drift, shot.level])
    origin = np.clip(wanted, np.maximum(0, hi+.03-size), np.minimum(1-size, lo-.03))
    x, y = np.clip(origin, 0, 1-size)
    return np.float32([[1, 0, -x], [0, 1, -y]]) / size
