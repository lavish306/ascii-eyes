from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .config import MAX_BYTES, MAX_PIXELS, Problem

FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


@dataclass(frozen=True)
class Source:
    rgb: np.ndarray
    orientation: int
    original_size: tuple[int, int]


def load(path: Path) -> Source:
    fmt = FORMATS.get(path.suffix.lower())
    if not fmt:
        raise Problem("format", "Choose a JPG, PNG or WebP photograph.")
    try:
        if path.stat().st_size > MAX_BYTES:
            raise Problem("size", "Choose a file up to 20 MiB.")
        with Image.open(path, formats=list(set(FORMATS.values()))) as im:
            if im.format != fmt or getattr(im, "is_animated", False):
                raise Problem("format", "Use a still image matching its extension.")
            if im.width * im.height > MAX_PIXELS or max(im.size) > 8192 or min(im.size) < 48:
                raise Problem("dimensions", "Use 48–8192 pixels per side and at most 16 MP.")
            orientation = im.getexif().get(274, 1)
            upright = ImageOps.exif_transpose(im)
            if "A" in upright.getbands() or "transparency" in upright.info:
                layer = upright.convert("RGBA")
                upright = Image.new("RGB", layer.size, "white")
                upright.paste(layer, mask=layer.getchannel("A"))
            return Source(np.asarray(upright.convert("RGB")), orientation, im.size)
    except Problem:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise Problem("decode", "Couldn't read this photograph. Try another image.") from exc
