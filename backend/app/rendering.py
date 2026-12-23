"""Only calibrated type and dot masks can deposit ink."""
from dataclasses import dataclass
from functools import lru_cache
import cv2
import numpy as np
from PIL import Image

from .atlas import Atlas, calibrate
from .config import SIZE, Theme
from .enhancement import Planes


@dataclass
class History:
    tone: np.ndarray | None = None
    ids: np.ndarray | None = None


@lru_cache(maxsize=6)
def variation(rows: int, cols: int) -> np.ndarray:
    return np.random.default_rng(81).uniform(-1, 1, (rows, cols)).astype(np.float32)


def select(planes: Planes, atlas: Atlas, grid: tuple[int, int],
           history: History | None = None) -> np.ndarray:
    def sample(field):
        return cv2.resize(field, grid, interpolation=cv2.INTER_AREA)

    tone, focus = sample(planes.tone), sample(planes.focus)
    if history is not None and history.tone is not None:
        change = np.abs(tone - history.tone)
        still = np.clip(1 - change / .06, 0, 1)
        tone += .55 * still * (history.tone - tone)
    dx, dy = sample(planes.dx), sample(planes.dy)
    edge = np.clip(np.hypot(dx, dy) * (18 + 18 * focus), 0, 1)
    # Choose strokes along the tangent. Penalise mismatched shapes smoothly.
    tangent = np.rint(np.arctan2(dx, -dy) * (4 / np.pi)).astype(int) % 4
    cost = np.full_like(tone, np.inf)
    indices = np.zeros(tone.shape, np.uint8)
    target = .068 + .35 * tone**.84 + .032 * focus
    target += variation(*tone.shape) * (.038 - .031 * edge)
    for i, c in enumerate(atlas.chars):
        score = np.abs(float(atlas.coverage[i]) - target)
        if c in "-=\\|/":
            direction = 0 if c == "=" else "-\\|/".index(c)
            score -= .09 * edge * (tangent == direction)
        elif c in ".,:;'`":
            score -= .042 * (1 - focus) * (1 - edge)
        if history is not None and history.ids is not None:
            score -= (history.ids == i) * (.012 + .048 * still)
        indices[score < cost] = i
        np.minimum(cost, score, out=cost)
    if history is not None:
        history.ids, history.tone = indices, tone
    return indices


@lru_cache(maxsize=4)
def dot_screen(height: int, width: int) -> np.ndarray:
    """A fixed, jittered microdot lattice, reused across the whole shot."""
    field = np.zeros((height, width), np.float32)
    y, x = np.mgrid[1:height-1:3, 1:width-1:3]
    rng = np.random.default_rng(178)
    dy, dx = rng.integers(-1, 2, (2, *y.shape))
    field[y + dy, x + dx] = 1
    return np.minimum(cv2.GaussianBlur(field, (5, 5), .79) * 3.9, 1)


def reveal(rows, cols, phase):
    """Stable character arrival order. No changes to glyph selection or history."""
    delay = np.random.default_rng(1729).random((rows,cols),dtype=np.float32)
    radius = np.abs(np.linspace(-1,1,cols,dtype=np.float32))
    t = np.clip((phase+.24-.65*delay-.21*radius)/.38,0,1)
    return .18+.82*t*t*(3-2*t)


def render(planes: Planes, theme: Theme = Theme(), history: History | None = None,
           exposure: float = 1., formation: float = 1.) -> Image.Image:
    atlas = calibrate(theme)
    _, h, w = atlas.masks.shape
    cols = theme.columns
    height = min(SIZE[1], round(SIZE[0] * planes.tone.shape[0] / planes.tone.shape[1]))
    rows = max(1, round(height * cols * w / (SIZE[0] * h)))
    ids = select(planes, atlas, (cols, rows), history)
    tiles = atlas.masks[ids]
    if formation < 1:
        tiles = tiles * reveal(rows, cols, formation)[:,:,None,None]
    # Sample within each glyph to retain thin lid edges and catchlights.
    def subcells(field):
        return cv2.resize(field, (cols * w, rows * h), interpolation=cv2.INTER_LINEAR)

    tone = subcells(planes.tone)
    focus = subcells(planes.focus)
    # Fixed sub-row offsets break up diagonal patterning in smooth skin.
    def stagger(field: np.ndarray) -> np.ndarray:
        cells = field.reshape(rows * h, cols, w)
        for offset, fraction in enumerate((0, .42, .14, .55, .27, .04, .5)):
            shift = round(h * fraction)
            if shift:
                column = cells[:, offset::7]
                head = column[h-shift:h].copy()
                column[shift:] = column[:-shift].copy()
                column[:shift] = head
        return field

    mask = stagger(tiles.transpose(0, 2, 1, 3).reshape(rows * h, cols * w))
    light = tone * exposure
    screen = dot_screen(rows*h, cols*w)
    glyph = mask * np.minimum(1., light * (.94 + .46 * focus))
    dots = screen * light * (247 - 120 * focus)
    if formation < 1:
        dots *= formation**2*(3-2*formation)
    alpha = np.minimum(255, glyph + dots * (1 - glyph / 255))
    layer = cv2.resize(alpha.astype(np.uint8), (SIZE[0], height), interpolation=cv2.INTER_LINEAR)
    out = Image.new("RGB", SIZE, theme.paper)
    out.paste(theme.ink, (0, (SIZE[1] - height) // 2, SIZE[0], (SIZE[1] + height) // 2),
              Image.fromarray(layer))
    return out
