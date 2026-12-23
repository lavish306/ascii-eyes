from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pytest

from backend.app.animation import Lid
from backend.app.blink import Surface
from backend.app.edit import opening, timeline
from backend.app.geometry import Eye
from backend.app import media, video
from scripts.evaluate import run


def test_only_opening_changes():
    for i in range(270):
        base,trial = timeline(i),timeline(i,precision=True)
        if i >= 87:
            assert trial == base
        else:
            assert replace(trial,gaze=base.gaze,precision=False) == base
    assert timeline(196,precision=True).gaze == -.087
    with pytest.raises(ValueError):
        timeline(0,precision=True,attention=True)


def test_one_fixation_across_cut():
    q = np.array([opening(i) for i in np.arange(0,87,.01)])
    assert q.min() == q[0] == q[-1] == 0
    assert max(q) == 1 and opening(42) == opening(43) == 1
    assert min(np.diff(q[:4300])) >= -1e-12
    assert max(np.diff(q[4300:])) <= 1e-12
    assert max(abs(np.diff(q,2))) < .00006
    assert max(abs(np.diff(q[::100]))) < .52


def test_globe_and_fixed_rims():
    angle = np.arange(16)*np.pi/8
    eye = Eye((.5,.5),.5,tuple(zip(.5-.25*np.cos(angle),.5-.09*np.sin(angle))),
              (),((.5,.5),(.6,.5),(.5,.4),(.4,.5),(.5,.6)))
    lid = Lid(eye,(200,200))
    y,x = np.indices((200,200),np.float32)
    source = np.stack([x,y,x+y],axis=2)
    for i in (32,33,34,35,43,69,73,78):
        pose = timeline(i,precision=True)
        offsets = []
        for side in (-1,1):
            lid.side = side
            offsets.append(lid.excursion(pose))
            im = source.copy()
            lid.shift(im,Surface(lid,side),pose)
            assert np.array_equal(im[y<=82],source[y<=82])
            assert np.array_equal(im[y>=118],source[y>=118])
            assert np.array_equal(im[:,[50,150]],source[:,[50,150]])
            assert np.allclose((source-im)[96:105,85:116,0],offsets[-1],atol=.017)
            assert np.array_equal(im[:,:,1],y)
        assert abs(offsets[1]-offsets[0]) < .001*lid.span
        assert max(offsets) <= .023*lid.span


def test_batch_isolates_invalid_inputs(tmp_path):
    inbox = tmp_path/"inbox/full-face"
    inbox.mkdir(parents=True)
    for name in ("a.jpg","b.jpg"):
        (inbox/name).write_bytes(b"invalid")
    (inbox/"b.jpg.json").write_text('{"subject":"p01","consent":true}')
    run(tmp_path,"trial",False)
    folder = tmp_path/"runs/trial"
    reports = [json.loads(p.read_text()) for p in sorted(folder.glob("*/report.json"))]
    assert [r["code"] for r in reports] == ["consent","decode"]
    assert not list(folder.rglob("*.mp4"))
    with pytest.raises(FileExistsError):
        run(tmp_path,"trial",False)


@pytest.mark.parametrize("name",["precision.mp4","precision-ab/comparison.mp4"])
def test_precision_media(name):
    root = Path("runtime/private-reference")
    if not all((root/n).exists() for n in (name,"refined.mp4")):
        pytest.skip("private comparison missing")
    video.verify(root/name)
    def packets(n):
        return media.execute("ffmpeg","-i",root/n,"-vn","-c:a","copy","-f","hash","-")
    assert packets(name) == packets("refined.mp4")
