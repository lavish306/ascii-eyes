"""Local media tools and the sole permitted soundtrack."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from .config import Problem, SECONDS

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "backend/assets/audio/reference.m4a"
# Hash of concatenated AAC packets, independent of MP4 metadata.
PACKETS = "a9d23bd4e3abcac73863320b71bdea2a176077a502f8922de17b2e7bd1dd6498"


def tool(name: str) -> str:
    local = ROOT / "runtime" / (name + ".exe")
    binary = str(local) if local.is_file() else (None if getattr(sys,"frozen",False) else shutil.which(name))
    if not binary:
        raise Problem("dependency", f"Install {name} first.")
    return binary


def execute(name: str, *args: str | Path) -> str:
    try:
        return sp.run([tool(name), "-v", "error", *args], check=True, timeout=120,
                       stdin=sp.DEVNULL, capture_output=True, text=True, encoding="utf8",
                       creationflags=sp.CREATE_NO_WINDOW if getattr(sys,"frozen",False) and os.name=="nt" else 0).stdout
    except (OSError, sp.SubprocessError) as exc:
        raise Problem("media", f"{name} failed to process the media.") from exc


def probe(path: Path) -> dict:
    return json.loads(execute("ffprobe", "-show_streams", "-show_format",
                              "-of", "json", path.resolve()))


def validate_audio(path: Path) -> dict:
    tracks = [s for s in probe(path)["streams"] if s["codec_type"] == "audio"]
    if len(tracks) != 1:
        raise Problem("soundtrack", "Expected one reference audio stream.")
    audio = tracks[0]
    digest = execute("ffmpeg", "-i", path.resolve(), "-map", "0:a:0",
                     "-c", "copy", "-f", "hash", "-").strip()
    if (digest != "SHA256=" + PACKETS or audio["codec_name"] != "aac"
            or audio["sample_rate"] != "44100" or audio["channels"] != 2
            or abs(float(audio["start_time"])) > .001
            or not 27.1 < float(audio["duration"]) < 27.4):
        raise Problem("soundtrack", "Audio differs from the approved reference.")
    return audio


def master() -> Path:
    if not MASTER.is_file():
        raise Problem("soundtrack", "Run scripts.extract_audio with the original MP4.")
    validate_audio(MASTER)
    return MASTER


def extract(source: Path) -> Path:
    validate_audio(source)
    if MASTER.exists():
        return master()
    MASTER.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=MASTER.parent) as work:
        tmp = Path(work) / "audio.m4a"
        execute("ffmpeg", "-i", source.resolve(), "-map", "0:a:0", "-map_metadata",
                "-1", "-c:a", "copy", tmp)
        validate_audio(tmp)
        # HE-AAC edit lists can change the reported tail after remuxing.
        def excerpt(path: Path) -> str:
            return execute("ffmpeg", "-i", path.resolve(), "-vn", "-t", str(SECONDS),
                           "-f", "hash", "-")
        if excerpt(source) != excerpt(tmp):
            raise Problem("alignment", "Remux changed the selected audio samples.")
        execute("ffmpeg", "-xerror", "-i", tmp, "-f", "null", "-")
        os.link(tmp, MASTER)
    return MASTER


def audio_filter(seconds=SECONDS, *, onset_ms=0) -> str:
    return (f"atrim=start={onset_ms/1000:g}:duration={seconds},asetpts=PTS-STARTPTS,"
            f"afade=t=out:st={seconds-.36}:d=0.36")
