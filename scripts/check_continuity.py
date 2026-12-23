"""Private regression check for an assembled export of the approved fixture."""
import argparse
from pathlib import Path
import subprocess

import cv2
import numpy as np

from backend.app.assembly import INTRO
from backend.app.config import EXPORT_SECONDS, EXPORT_FRAMES, FPS, FRAMES
from backend.app.media import master, tool
from backend.app.video import verify


def pcm(path):
    data = subprocess.check_output([tool("ffmpeg"), "-nostdin", "-v", "error", "-i", path,
                                    "-map", "0:a:0", "-f", "f32le", "-"], timeout=60)
    return np.frombuffer(data, np.float32).reshape(-1, 2)


def check_audio(movie):
    rate = 44100
    n = rate * EXPORT_SECONDS
    offset = round(.072 * rate)
    expected = pcm(master())[offset:offset+n].copy()
    fade = round(.36 * rate)
    expected[-fade:] *= np.linspace(1, 0, fade)[:, None]
    actual = pcm(movie)[:n]
    assert actual.shape == expected.shape == (n, 2)
    windows = actual.reshape(-1, rate//10, 2)
    correlations = [np.corrcoef(a.ravel(), b.ravel())[0, 1]
                    for a,b in zip(windows, expected.reshape(windows.shape), strict=True)]
    rms = np.sqrt(np.mean(windows**2, axis=(1,2)))
    print("First frame peak, minimum 100ms RMS, minimum aligned correlation:",
          abs(actual[:rate//FPS]).max(), rms.min(), min(correlations))
    assert abs(actual[:rate//FPS]).max() > .01
    assert rms.min() > .0001 and np.all(np.array(correlations) > .95)


def check(movie, folder):
    folder.mkdir(exist_ok=True, parents=True)
    info=verify(movie, seconds=EXPORT_SECONDS)
    for stream in info["streams"]:
        print(stream["codec_name"], stream["start_time"], stream["duration"])
    check_audio(movie)
    reference=cv2.VideoCapture("runtime/private-reference/refined.mp4")
    cap=cv2.VideoCapture(str(movie))
    delta,level,join,overview=[],[],[],[]
    try:
        for i in range(EXPORT_FRAMES):
            ok,frame=cap.read()
            assert ok
            gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            level.append(gray.mean())
            delta.append(cv2.absdiff(gray,last).mean() if i else 0)
            last=gray
            if i==0:
                assert not frame.any()
            if i>=INTRO:
                assert np.array_equal(reference.read()[1],frame),i
            if 138<=i<=182:
                join.append(cv2.resize(frame,(240,135),interpolation=cv2.INTER_AREA))
            if i%15==0 or i==449 or i==448:
                overview.append(cv2.resize(frame,(260,146),interpolation=cv2.INTER_AREA))
        assert not cap.read()[0] and not reference.read()[0]
    finally:
        cap.release()
        reference.release()
    for frames,cols,name in [(join,5,"join"),(overview,4,"timeline")]:
        assert cv2.imwrite(str(folder/(name+".png")),np.vstack(
            [np.hstack(frames[i:i+cols]) for i in range(0,len(frames),cols)]))
    print("Identical approved frames:",FRAMES,"join delta:",delta[INTRO],
          "max dissolve delta:",max(delta[140:INTRO]),"peak mean luma step:",
          max(abs(np.diff(level[139:INTRO+1]))))
    assert min(level[130:INTRO+1])>0 and max(delta[140:INTRO+1])<5
    assert max(abs(np.diff(level[139:INTRO+1])))<2.5


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("movie",type=Path)
    args=parser.parse_args()
    check(args.movie,args.movie.with_suffix(".review"))
