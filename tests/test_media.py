import os
from pathlib import Path
import subprocess

import pytest

from backend.app import media, video
from backend.app.config import Problem


def test_ffmpeg_failure(monkeypatch):
    def failed(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "ffmpeg")
    monkeypatch.setattr(media, "tool", lambda name: name)
    monkeypatch.setattr(subprocess, "run", failed)
    with pytest.raises(Problem, match="ffmpeg failed"):
        media.execute("ffmpeg", "-version")


def test_private_directory_cleanup(tmp_path, monkeypatch):
    output = tmp_path/"out.mp4"
    other = tmp_path/"another.job"
    other.write_text("keep")
    def fail(frames, path):
        path.write_bytes(b"incomplete")
        raise Problem("encode", "failed")
    monkeypatch.setattr(video, "stream", fail)
    with pytest.raises(Problem, match="failed"):
        video.encode([], output)
    assert list(tmp_path.iterdir()) == [other]


def test_alignment_rejected(monkeypatch):
    streams = [{"codec_name":"h264", "pix_fmt":"yuv420p", "width":1920, "height":1080,
                "nb_frames":"270", "avg_frame_rate":"30/1", "start_time":"0", "duration":"9"},
               {"codec_name":"aac", "sample_rate":"44100", "channels":2,
                "start_time":"0.5", "duration":"9"}]
    monkeypatch.setattr(video, "probe", lambda path: {"streams":streams})
    with pytest.raises(Problem, match="timing"):
        video.verify(Path("test.mp4"))


@pytest.mark.skipif(not os.getenv("REFERENCE_MP4"), reason="set REFERENCE_MP4 to the source")
def test_master_extraction_and_reuse(tmp_path, monkeypatch):
    source = Path(os.environ["REFERENCE_MP4"])
    monkeypatch.setattr(media, "MASTER", tmp_path/"master.m4a")
    path = media.extract(source)
    before = path.stat().st_mtime_ns
    assert media.master() == media.extract(source)
    assert path.stat().st_mtime_ns == before
    path.write_bytes(b"corrupt")
    with pytest.raises(Problem):
        media.master()


MOVIE = Path("runtime/private-reference/cinematic.mp4")


@pytest.mark.skipif(not MOVIE.exists(), reason="requires completed private MP4")
def test_finished_movie():
    report = video.verify(MOVIE)
    assert len(report["streams"]) == 2
    actual = media.execute("ffmpeg", "-i", MOVIE, "-vn", "-c:a", "copy", "-f", "hash", "-")
    expected = media.execute("ffmpeg", "-i", media.master(), "-af", media.audio_filter(),
                             "-c:a", "aac", "-b:a", "192k", "-f", "hash", "-")
    assert actual == expected


def test_missing_master(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "MASTER", tmp_path/"missing.m4a")
    with pytest.raises(Problem, match="original MP4"):
        media.master()


def test_assembled_soundtrack_is_mapped_once_at_zero(monkeypatch,tmp_path):
    commands=[]
    monkeypatch.setattr(video,"stream",lambda *args,**kw: commands.append(kw))
    monkeypatch.setattr(video,"master",lambda:tmp_path/"master.m4a")
    def mux(*args):
        commands.append(args)
        args[-1].touch()
    monkeypatch.setattr(video,"execute",mux)
    monkeypatch.setattr(video,"verify",lambda *args,**kwargs: {"format":{}})
    video.encode_assembled([],[],tmp_path/"combined.mp4",audio=True,track=None,progress=None)
    opening,edit,mux_args=commands
    assert not opening["audio"] and not edit["audio"]
    assert mux_args.count("1:a:0")==1 and mux_args.count("-af")==1
    assert mux_args[mux_args.index("-af")+1]==(
        "atrim=start=0.072:duration=15,asetpts=PTS-STARTPTS,afade=t=out:st=14.64:d=0.36")


def test_missing_frame(monkeypatch):
    streams = [{"codec_name":"h264", "pix_fmt":"yuv420p", "width":1920, "height":1080,
                "nb_frames":"270", "avg_frame_rate":"30/1", "start_time":"0", "duration":"9"},
               {"codec_name":"aac", "sample_rate":"44100", "channels":2,
                "start_time":"0", "duration":"9"}]
    monkeypatch.setattr(video, "probe", lambda path: {"streams":streams})
    monkeypatch.setattr(video, "execute", lambda *args: "\n".join(str(i/30) for i in range(269)))
    with pytest.raises(Problem, match="timestamps"):
        video.verify(Path("missing.mp4"))
