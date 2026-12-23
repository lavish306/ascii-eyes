"""All detector coordinates are pixels in the upright photograph."""
from dataclasses import dataclass
from typing import Literal

import numpy as np

from .config import Problem, SIZE
from .ingest import Source

Point = tuple[float, float]


@dataclass(frozen=True)
class Eye:
    center: Point
    width: float
    lid: tuple[Point, ...] = ()
    brow: tuple[Point, ...] = ()
    iris: tuple[Point, ...] = ()


@dataclass(frozen=True)
class Pair:
    method: Literal["face", "cascade"]
    eyes: tuple[Eye, Eye]
    # Native classifier evidence, never a fabricated probability.
    confidence: float | None = None


@dataclass(frozen=True)
class Composition:
    source: Source
    pair: Pair
    box: tuple[int, int, int, int]
    crop_eyes: tuple[Eye, Eye]
    padded: bool


def plausible(a: Eye, b: Eye) -> bool:
    dx = b.center[0] - a.center[0]
    dy = abs(b.center[1] - a.center[1])
    return (min(a.width, b.width) >= 12 and dy <= .32 * dx
            and .62 <= a.width / b.width <= 1.61
            and 1.25 <= dx / ((a.width + b.width) / 2) <= 3.6)


def compose(source: Source, pair: Pair, span: float = 2.12) -> Composition:
    h, w = source.rgb.shape[:2]
    a, b = pair.eyes
    if not plausible(a, b):
        raise Problem("geometry", "Try a clearer front-facing eye pair.")
    dx = b.center[0] - a.center[0]
    cx, cy = np.mean([a.center, b.center], axis=0)
    # Preserve close framing; shift the whole window at boundaries.
    width = min(w, round(dx * span))
    height = min(h, round(width * SIZE[1] / SIZE[0]))
    x = int(np.clip(round(cx - width / 2), 0, w - width))
    y = int(np.clip(round(cy - .56 * height), 0, h - height))

    def normal(p: Point) -> Point:
        return ((p[0] - x) / width, (p[1] - y) / height)

    def project(e: Eye) -> Eye:
        points = (e.center, *e.lid, *e.brow, *e.iris)
        if (abs(e.center[0] - x - width / 2) + .44 * e.width > width / 2
                or any(not 0 <= v <= 1 for p in points for v in normal(p))):
            raise Problem("clipped", "Leave more space around both eyes and brows.")
        return Eye(normal(e.center), e.width / width, tuple(map(normal, e.lid)),
                   tuple(map(normal, e.brow)), tuple(map(normal, e.iris)))

    return Composition(source, pair, (x, y, x + width, y + height),
                       (project(a), project(b)), height < round(width * 9 / 16))
