from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from backend.app import media, pipeline, video
from backend.app.animation import Lid
from backend.app.config import Problem
from backend.app.edit import timeline
from backend.app.geometry import Eye, Pair
from backend.app.ingest import Source


def test_edit_preserved():
    for i in range(270):
        old = timeline(i)
        new = timeline(i, attention=True)
        assert replace(new, attention=False, gaze=old.gaze) == old
        if old.shot in (2,3) or 180 <= i <= 239 or i >= 251:
            assert old.gaze == new.gaze


@pytest.mark.parametrize("start,peak,leave,end,amplitude", [
    (10,16,24,34,-.26), (49,55,68,77,1.), (239,243,244,251,.145)])
def test_fixation(start,peak,leave,end,amplitude):
    values = np.array([timeline(i, attention=True).gaze for i in range(start,end+1)])
    assert values[0] == values[-1] == 0
    v = values/amplitude
    assert np.all(np.diff(v[:peak-start+1]) > 0)
    assert np.all(v[peak-start:leave-start+1] == 1)
    assert np.all(np.diff(v[leave-start:]) < 0)
    assert np.max(abs(np.diff(values))) < .34
    assert np.max(abs(np.diff(values,2))) < .19


@pytest.mark.parametrize("height,radius",[(12,13),(18,20),(24,26)])
def test_core_moves_together_and_corners_stay_fixed(height,radius):
    angle = np.arange(16)*np.pi/8
    lid = tuple(zip(.5-.25*np.cos(angle), .5-height/200*np.sin(angle)))
    iris = ((.5,.5),)+tuple(lid_point for lid_point in
        zip(.5+radius/200*np.cos(angle[::4]),.5+radius/200*np.sin(angle[::4])))
    eye = Lid(Eye((.5,.5),.5,lid,(),iris),(200,200))
    for i in (16,55,243,269):
        y,x = np.indices((200,200),dtype=np.float32)
        pose = timeline(i,attention=True)
        eye.gaze(x,y,pose)
        assert np.allclose(x[98:103,95:106]-np.arange(95,106),-eye.limit*pose.gaze,atol=1e-5)
        assert x[100,50] == 50 and x[100,150] == 150
        assert x[100-height,100] == 100 and x[100+height,100] == 100
        assert abs(x[100,100]-100) <= .035*eye.span
        assert np.all(np.diff(x,axis=1)>0)


def test_boxes_alone_cannot_generate_video(monkeypatch,tmp_path):
    source = Source(np.zeros((300,500,3),np.uint8),1,(500,300))
    pair = Pair("cascade",(Eye((140,150),100),Eye((360,150),100)))
    monkeypatch.setattr(pipeline,"load",lambda _:source)
    monkeypatch.setattr(pipeline,"detect",lambda _:pair)
    with pytest.raises(Problem,match="visible irises"):
        pipeline.make_video(tmp_path/"test.jpg",tmp_path/"bad.mp4")
    assert not (tmp_path/"bad.mp4").exists()


@pytest.mark.parametrize("name",["attention.mp4","gaze/comparison.mp4"])
def test_private_motion_movie(name):
    root = Path("runtime/private-reference")
    if not all((root/n).exists() for n in (name,"refined.mp4")):
        pytest.skip("private motion comparison unavailable")
    video.verify(root/name)
    def audio(n):
        return media.execute("ffmpeg","-i",root/n,"-vn","-c:a","copy","-f","hash","-")
    assert audio(name) == audio("refined.mp4")
