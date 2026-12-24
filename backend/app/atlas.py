from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import Problem, SIZE, Theme


@dataclass(frozen=True)
class Atlas:
    chars: str
    masks: np.ndarray
    coverage: np.ndarray
    luminance: np.ndarray


@lru_cache(maxsize=4)
def calibrate(theme: Theme) -> Atlas:
    if not 120 <= theme.columns <= 320:
        raise Problem("grid", "Choose 120–320 columns.")
    filename = theme.font
    if filename == "consolab.ttf":
        import sys
        if getattr(sys, "frozen", False):
            import os
            from pathlib import Path
            windows = Path(os.environ["SystemRoot"])/"Fonts"/filename
            filename = str(windows if windows.is_file() else Path(sys._MEIPASS)/"fonts/IBMPlexMono-Bold.ttf")
    try:
        font = ImageFont.truetype(filename, 64)
    except OSError as exc:
        raise Problem("font", "Supply an installed monospace TrueType font.") from exc
    advance = font.getlength("M")
    if any(abs(font.getlength(c) - advance) > .1 for c in theme.glyphs):
        raise Problem("font", "The font must be monospaced.")
    boxes = [font.getbbox(c, anchor="ls") for c in theme.glyphs]
    top, base = min(b[1] for b in boxes), max(b[3] for b in boxes)
    w = round(SIZE[0] / theme.columns)
    h = round((base - top + 3) * w / advance)
    samples = []
    for c in theme.glyphs:
        tile = Image.new("L", (round(advance), base - top + 3))
        ImageDraw.Draw(tile).text((0, 1 - top), c, font=font, fill=255, anchor="ls")
        samples.append(np.asarray(tile.resize((w, h), Image.Resampling.LANCZOS)))
    masks = np.stack(samples)
    density = masks.mean(axis=(1, 2)) / 255
    order = density.argsort(kind="stable")
    paper, ink = np.array([theme.paper, theme.ink]) @ [.2126, .7152, .0722]
    return Atlas("".join(theme.glyphs[i] for i in order), masks[order],
                 density[order], paper + density[order] * (ink - paper))
