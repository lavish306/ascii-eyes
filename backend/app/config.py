from dataclasses import dataclass
from pathlib import Path

MODEL = Path(__file__).resolve().parents[2] / "runtime/models/face_landmarker.task"
MODEL_HASH = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
MAX_BYTES = 20 * 1024**2
MAX_PIXELS = 16_000_000
SIZE = (1920, 1080)
FPS = 30
SECONDS = 9
FRAMES = FPS * SECONDS
# Reference time stays in the original edit's coordinates.
EXPORT_SECONDS = 15
EXPORT_FRAMES = FPS * EXPORT_SECONDS


class Problem(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class Theme:
    font: str = "consolab.ttf"
    columns: int = 288
    paper: tuple[int, int, int] = (16, 19, 28)
    ink: tuple[int, int, int] = (231, 220, 198)
    glyphs: str = " .,:;!il|/\\-=+xnou*#%&@"
