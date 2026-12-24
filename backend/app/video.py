"""Bounded streaming encoder with verification before publication."""
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory, TemporaryFile
from typing import Iterable

from PIL import Image

from .config import FPS, FRAMES, Problem, SECONDS, SIZE, EXPORT_SECONDS, EXPORT_FRAMES
from .media import audio_filter, execute, master, probe, tool


def verify(path: Path, *, audio=True, seconds=SECONDS) -> dict:
    info = probe(path)
    if len(info["streams"]) != 1+int(audio):
        raise Problem("streams", "Unexpected number of media tracks.")
    v = info["streams"][0]
    if audio:
        a = info["streams"][1]
        if a["codec_name"] != "aac" or a["channels"] != 2 or a["sample_rate"] != "44100":
            raise Problem("profile", "Unexpected audio profile.")
    if (v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p"
            or (v["width"], v["height"]) != SIZE or int(v["nb_frames"]) != seconds*FPS
            or v["avg_frame_rate"] != f"{FPS}/1"):
        raise Problem("profile", "Unexpected MP4 stream profile.")
    for stream in info["streams"]:
        if abs(float(stream["duration"]) - seconds) > .025 or abs(float(stream["start_time"])) > .001:
            raise Problem("alignment", "Stream timing mismatch.")
    pts = execute("ffprobe", "-select_streams", "v:0", "-show_entries", "packet=pts_time",
                  "-of", "csv=p=0", path.resolve())
    stamps = sorted(float(p) for p in pts.splitlines())
    if len(stamps) != seconds*FPS or any(abs(t-i/FPS) > .00001 for i, t in enumerate(stamps)):
        raise Problem("timing", "Unexpected video presentation timestamps.")
    execute("ffmpeg", "-xerror", "-threads", "2", "-i", path.resolve(), "-map", "0",
            "-f", "null", "-")
    return info


def stream(frames: Iterable[Image.Image], path: Path, *, audio=True, track=None, seconds=SECONDS) -> None:
    inputs = ["-map","0:v","-an"]
    sound = []
    if audio:
        inputs = ["-i", str(track.resolve() if track else master()), "-map","0:v","-map","1:a"]
        sound = ["-af", audio_filter(seconds), "-c:a", "aac", "-b:a", "192k"]
    args = [tool("ffmpeg"), "-v", "error", "-nostdin", "-f", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{SIZE[0]}x{SIZE[1]}", "-framerate", str(FPS),
            "-i", "pipe:0", *inputs,
            "-map_metadata", "-1", "-c:v", "libx264", "-threads", "3",
            "-preset", "veryfast", "-crf", "16", "-g", str(seconds*FPS), "-sc_threshold", "0",
            "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p",
            *sound,
            "-movflags", "+faststart", str(path)]
    with TemporaryFile() as errors:
        try:
            proc = sp.Popen(args, stdin=sp.PIPE, stdout=sp.DEVNULL, stderr=errors,
                            creationflags=sp.CREATE_NO_WINDOW if getattr(sys,"frozen",False) and os.name=="nt" else 0)
            try:
                count = 0
                for frame in frames:
                    if frame.mode != "RGB" or frame.size != SIZE or count >= seconds*FPS:
                        raise Problem("frame", "Invalid RGB frame or excessive frame count.")
                    proc.stdin.write(frame.tobytes())
                    count += 1
                proc.stdin.close()
                if proc.wait(timeout=90) or count != seconds*FPS:
                    raise Problem("encode", "Encoder failed or frame sequence incomplete.")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                if not proc.stdin.closed:
                    proc.stdin.close()
        except (OSError, sp.SubprocessError) as exc:
            raise Problem("encode", "FFmpeg stream interrupted.") from exc


def encode(frames: Iterable[Image.Image], output: Path, *, audio=True, track=None, progress=None, seconds=SECONDS) -> dict:
    if output.suffix.lower() != ".mp4" or output.exists():
        raise Problem("output", "Choose an unused MP4 path.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".encode-") as work:
        path = Path(work).resolve() / "movie.mp4"
        if audio and track is None and seconds==SECONDS:
            stream(frames, path)
        else:
            stream(frames, path, audio=audio, track=track, seconds=seconds)
        if progress:
            progress("verifying", seconds*FPS)
        info = verify(path, audio=audio,seconds=seconds)
        os.link(path, output)
        info["format"]["filename"] = output.name
        return info


def encode_assembled(intro, original, output, *, audio, track, progress):
    """Independent closed GOPs preserve the nine-second encoder's frame history."""
    if output.suffix.lower()!=".mp4" or output.exists():
        raise Problem("output","Choose an unused MP4 path.")
    output.parent.mkdir(parents=True,exist_ok=True)
    opening_seconds = EXPORT_SECONDS-SECONDS
    with TemporaryDirectory(dir=output.parent,prefix=".encode-") as work:
        root=Path(work).resolve()
        stream(intro,root/"opening.mp4",audio=False,seconds=opening_seconds)
        stream(original,root/"edit.mp4",audio=False)
        playlist=root/"parts.txt"
        playlist.write_text("file opening.mp4\nfile edit.mp4\n",encoding="ascii")
        path=root/"assembled.mp4"
        sound=["-map","0:v","-an"]
        if audio:
            # Only the fingerprinted master has a measured 72 ms silent lead.
            mix=audio_filter(EXPORT_SECONDS,onset_ms=0 if track else 72)
            sound=["-i",track.resolve() if track else master(),"-map","0:v","-map","1:a:0",
                   "-af",mix,"-c:a","aac","-b:a","192k"]
        execute("ffmpeg","-nostdin","-f","concat","-safe","1","-i",playlist,*sound,
                "-map_metadata","-1","-c:v","copy","-movflags","+faststart",path)
        if progress:
            progress("verifying",EXPORT_FRAMES)
        info=verify(path,audio=audio,seconds=EXPORT_SECONDS)
        os.link(path,output)
        info["format"]["filename"]=output.name
        return info
