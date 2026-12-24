"""Disposable offline renderer. Only the parent handles user exports."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import wave

from backend.app.config import EXPORT_SECONDS, Problem, Theme


def contain_children():
    """Keep the job handle in this process only. Killing it reaps FFmpeg too."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    job = wintypes.HANDLE(kernel.CreateJobObjectW(None, None))
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, Win64. LimitFlags at offset 16.
    info = ctypes.create_string_buffer(144)
    ctypes.c_uint32.from_buffer(info, 16).value = 0x2000  # KILL_ON_JOB_CLOSE
    if not (job and kernel.SetInformationJobObject(job, 9, info, len(info)) and
            kernel.AssignProcessToJobObject(job, wintypes.HANDLE(kernel.GetCurrentProcess()))):
        raise Problem("job", "Windows could not isolate the renderer. Restart ASCII EYES.")
    return job


def soundtrack(source, target, ffmpeg):
    formats = {".mp3": "mp3", ".wav": "wav", ".flac": "flac", ".m4a": "mov"}
    fmt = formats.get(source.suffix.lower())
    if not fmt or not source.is_file():
        raise Problem("track", "Choose a local MP3, M4A, WAV or FLAC file.")
    try:
        subprocess.run([ffmpeg,"-nostdin","-v","error","-protocol_whitelist","file",
                        "-f",fmt,"-i",source,"-map","0:a:0","-vn","-t",str(EXPORT_SECONDS),
                        "-ar","44100","-ac","2","-c:a","pcm_s16le","-n",target],
                       check=True,timeout=45,stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        with wave.open(str(target)) as wav:
            if wav.getnframes() < EXPORT_SECONDS*44100:
                raise Problem("track", "Choose a soundtrack at least 15 seconds long.")
    except (subprocess.SubprocessError, wave.Error, EOFError) as exc:
        raise Problem("track", "Couldn’t read this track. Try a different audio file.") from exc
    return target


def render_job(pipe, folder, source, video, font, columns, music):
    try:
        job = contain_children()
        # Keep Matplotlib's incidental MediaPipe import out of the user profile.
        os.environ.update(MPLBACKEND="Agg", MPLCONFIGDIR=str(folder/"mpl"),
                          OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="2")
        import cv2
        from backend.app.media import ROOT
        from backend.app.pipeline import make_video
        from scripts.render_image import run
        cv2.setNumThreads(2)
        def progress(stage, count=0):
            pipe.send((stage,count))
        if video:
            for name in ("ffmpeg.exe","ffprobe.exe"):
                if not (ROOT/"runtime"/name).is_file():
                    raise Problem("tool", "Missing video tools. Reinstall ASCII EYES.")
            track = None
            if music:
                progress("sound")
                track = soundtrack(music, folder/"sound.wav", ROOT/"runtime/ffmpeg.exe")
            make_video(source,folder/"portrait.mp4",audio=bool(track),track=track,progress=progress)
        else:
            progress("detecting")
            run(source,folder/"portrait.png",Theme(font=font,columns=columns))
        pipe.send(("ready",0))
    except Problem as exc:
        pipe.send(("error","Missing or damaged face model. Reinstall ASCII EYES."
                   if exc.code=="model" else str(exc)))
    except (OSError,ImportError):
        pipe.send(("error","Check the selected files, free space and installation."))
    except Exception:
        pipe.send(("error","Rendering failed. Try another photograph or reinstall ASCII EYES."))
    finally:
        pipe.close()


def export_file(source, destination):
    """Exclusive creation prevents accidental replacement, including the input."""
    if destination.suffix.lower()!=source.suffix.lower():
        raise ValueError("Choose the matching output extension.")
    import shutil
    with source.open("rb") as original:
        with destination.open("xb") as output:
            shutil.copyfileobj(original,output)
