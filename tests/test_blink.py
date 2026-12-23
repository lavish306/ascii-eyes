from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from backend.app.animation import Lid, Motion, supported
from backend.app.blink import QUICK, SOFT, RELAX, Surface
from backend.app.edit import Pose
from backend.app.enhancement import Planes
from backend.app.geometry import Eye
from backend.app.rendering import History, render
from backend.app.media import execute
from backend.app.video import verify


@pytest.fixture
def eye():
    theta = np.arange(16)*np.pi/8
    lid = tuple(zip(.5-.25*np.cos(theta), .5-.09*np.sin(theta)))
    return Eye((.5,.5), .5, lid, (), ((.5,.5),(.6,.5),(.5,.4),(.4,.5),(.5,.6)))


@pytest.mark.parametrize("cycle", [QUICK, SOFT, RELAX])
def test_continuous_trajectory(cycle, eye):
    ts = np.arange(-.1, .7, .001)
    depth, skin = np.array([cycle.sample(t) for t in ts]).T
    assert depth[0] == depth[-1] == skin[0] == skin[-1] == 0
    assert np.isclose(depth.max(),cycle.depth)
    assert skin[95] > 0 and depth[95] == 0
    assert np.max(abs(np.diff(depth,2))) < .001
    lid = Lid(eye,(200,200))
    surfaces = [Surface(lid,s) for s in (-1,1)]
    prev = lid.aperture
    for t in np.linspace(0,cycle.closing,51):
        a,b = [s.position(cycle.sample(t)[0],cycle.skew) for s in surfaces]
        assert np.max(abs(a[0]-b[0])) < .08*lid.aperture.max()
        corners = np.isin(lid.x,[50,150])
        assert np.allclose(a[0][corners],100) and np.allclose(a[1][corners],100)
        gap = a[1]-a[0]
        assert np.all(gap >= -1e-5) and np.all(gap <= prev+1e-4)
        prev = gap
    if cycle.depth == 1:
        assert np.allclose(prev,0,atol=1e-4)


def test_lash_follows_rim_and_iris_is_occluded(eye):
    lid = Lid(eye,(200,200))
    surface = Surface(lid, 1)
    source = np.zeros((200,200,3),np.float32)
    source[79:82,98:103,0] = 1  # lash marker
    source[87:113,94:106,1] = 1  # globe marker
    visible = []
    for depth in np.linspace(0,1,21):
        im = source.copy()
        surface.composite(im,depth)
        target = surface.position(depth)[0][lid.x==100].item()
        peak = np.flatnonzero(im[:,100,0]>.45)
        assert len(peak) and abs(peak.mean()+2-target) < 1.1
        assert np.array_equal(im[:,50],source[:,50])
        visible.append(im[...,1].sum())
    assert visible[-1] == 0
    assert np.max(np.diff(visible)) < .001


def test_masked_motion_repeatability_and_recovery(eye):
    yy,xx = np.indices((200,200),np.float32)
    tone = (yy+xx)/400
    planes = Planes(tone, tone*0, tone*0, tone*0)
    def shifted(offset):
        def move(points):
            return tuple((x+offset,y) for x,y in points)
        return replace(eye, center=(.5+offset,.5), lid=move(eye.lid), iris=move(eye.iris))
    eyes = (shifted(-.25),shifted(.25))
    motion = Motion(planes,eyes)
    original = tuple(e.lid for e in motion.eyes)
    assert len(motion.lids)==2 and supported(eye,tone.shape)
    pose = Pose(.36,0,0,1,0,1)
    first = motion.deform(pose)
    assert not np.array_equal(first,tone)
    assert np.array_equal(motion.deform(replace(pose,blink=0)),tone)
    assert np.array_equal(motion.deform(pose),first)
    assert original == tuple(e.lid for e in motion.eyes)
    images = []
    for _ in range(2):
        state = History()
        render(motion.at(replace(pose,blink=0)),history=state)
        images.append(render(motion.at(pose),history=state).tobytes())
    assert images[0] == images[1]


PRIVATE = Path("runtime/private-reference")


@pytest.mark.parametrize("movie",["blink-review/blink-study.mp4","refined.mp4"])
def test_export_and_approved_audio(movie):
    if not (PRIVATE/movie).is_file() or not (PRIVATE/"cinematic.mp4").is_file():
        pytest.skip("requires private review exports")
    verify(PRIVATE/movie)
    def audio(name):
        return execute("ffmpeg","-i",PRIVATE/name,"-vn","-c:a","copy","-f","hash","-")
    assert audio(movie) == audio("cinematic.mp4")
