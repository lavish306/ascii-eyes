from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import cv2

from backend.app.animation import Lid, Motion, supported
from backend.app.edit import SHOTS, timeline, camera
from backend.app.atlas import calibrate
from backend.app.config import FRAMES, Theme
from backend.app.detection import detect, face
from backend.app.enhancement import Planes
from backend.app.geometry import Eye, compose
from backend.app.ingest import load
from backend.app.rendering import History, select


def test_timing():
    poses = [timeline(i) for i in range(FRAMES)]
    assert len(poses) == 270
    assert all(p.blink == 0 for p in poses if p.shot != 2)
    assert 0 < max(p.blink for p in poses) < .4
    assert sum(a.blink == 0 < b.blink for a,b in zip(poses,poses[1:])) == 1
    assert poses[61].gaze == 1 and poses[-1].gaze == 0
    assert poses[108].blink == .36 and poses[151].down == 1
    assert poses[252] == poses[269]
    assert [i for s in SHOTS for i in range(s.start, s.stop)] == list(range(FRAMES))
    assert all(abs(p.gaze) <= 1 and 0 <= p.down <= 1 and abs(p.lift) <= 1 for p in poses)
    for shot in SHOTS[1:]:
        for p in poses[shot.start-1:shot.start+1]:
            assert p.gaze == p.lift == p.down == p.narrow == 0
            assert p.exposure == 1.
    with pytest.raises(IndexError):
        timeline(270)


@pytest.fixture
def eye():
    angle = np.arange(16)*np.pi/8
    return Eye((.5,.5), .5, tuple(zip(.5-.25*np.cos(angle), .5-.09*np.sin(angle))),
               (), ((.5,.5),(.6,.5),(.5,.4),(.4,.5),(.5,.6)))


def test_lid_occludes_and_gaze_stays_inside(eye):
    shape = (200, 200)
    lid = Lid(eye, shape)
    y, x = np.indices(shape, dtype=np.float32)
    lid.gaze(x, y, timeline(61))
    assert 94 < x[100,100] < 100 and x[80,100] == 100
    cover = np.zeros(shape, np.float32)
    cover[88:112,88:112] = 1
    lid.close(cover, 1.)
    assert cover.max() == 0
    p = Planes(cover, cover, cover, cover)
    assert not Motion(p, (eye, replace(eye, iris=()))).lids


def test_hysteresis():
    atlas = calibrate(Theme())
    state = History()
    z = np.zeros((64,64), np.float32)
    def ids(value):
        return select(Planes(z+value,z,z,z), atlas, (16,16), state)
    original = ids(.4)
    assert np.array_equal(original, ids(.402))
    assert np.all(original != ids(.95))


def test_fixed_hold_and_repeatability(eye):
    y, x = np.indices((200,200), dtype=np.float32)
    tone = (x+y)/400
    z = np.zeros_like(x)
    motion = Motion(Planes(tone, z, z, z), (eye, replace(eye, iris=())))
    first = motion.at(timeline(252)).tone
    assert np.array_equal(first, motion.at(timeline(269)).tone)
    assert not np.array_equal(first, tone)
    assert first.min() > 0 and first.max() < tone.max()
    # A failed contour check on either side suppresses both eyes together.
    pose = timeline(61)
    assert np.array_equal(motion.at(pose).tone, motion.at(replace(pose, gaze=0)).tone)


def test_lid_paths_and_anchors(eye):
    assert supported(eye, (200,200))
    assert not supported(replace(eye, lid=eye.lid[:8]), (200,200))
    lid = Lid(eye, (200,200))
    prev = lid.aperture
    corners = np.isin(lid.x, [50,150])
    for k in np.linspace(0,1,21):
        top, bottom = lid.arcs(k)
        assert np.allclose(top[corners],100) and np.allclose(bottom[corners],100)
        assert np.all(bottom-top <= prev+1e-4)
        assert np.all(bottom-top >= -1e-4)
        prev = bottom-top
    assert np.allclose(top,bottom)
    for mesh in (False,True):
        tone = np.zeros((200,200), np.float32)
        tone[88:112,88:112] = 1
        lid.close(tone,1.,mesh)
        assert tone.max() == 0


def test_camera_continuity_and_bounds(eye):
    for shot in SHOTS:
        previous = None
        for index in range(shot.start, shot.stop):
            affine = camera((eye, eye), timeline(index))
            inv = cv2.invertAffineTransform(affine)
            corners = inv @ np.array([[0,1],[0,1],[1,1]])
            assert corners.min() >= -1e-6 and corners.max() <= 1+1e-6
            if previous is not None:
                assert np.max(abs(previous-affine)) < .01
            previous = affine


PRIVATE = Path("runtime/private-reference")


@pytest.mark.skipif(not (PRIVATE/"original.jpg").exists(), reason="private eye input absent")
def test_private_eye_pair():
    s = load(PRIVATE/"original.jpg")
    scene = compose(s, detect(s))
    assert scene.pair.method == "cascade" and scene.pair.confidence >= 1
    assert all(len(e.iris) == 5 and len(e.lid) == 16 for e in scene.crop_eyes)


@pytest.mark.skipif(not (PRIVATE/"original.jpg").exists(), reason="private eye input absent")
def test_face_landmarker_coordinate_contract():
    # Exercise the native mesh on the padded close-up. This is not the
    # independent full-face photograph acceptance test below.
    s = load(PRIVATE/"original.jpg")
    rgb = cv2.resize(s.rgb, None, fx=.5, fy=.5)
    padded = cv2.copyMakeBorder(rgb, 100, 220, 100, 220, cv2.BORDER_REPLICATE)
    result = face(padded, .5, 100)
    assert result is not None
    for e in compose(s, result).crop_eyes:
        assert 0 < e.iris[0][0] < 1 and 0 < e.iris[0][1] < 1


@pytest.mark.skipif(not (PRIVATE/"full-face.jpg").exists(), reason="no consented full-face photo")
def test_private_full_face():
    s = load(PRIVATE/"full-face.jpg")
    pair = face(s.rgb, 1)
    assert pair and pair.method == "face"
    assert all(e.brow and e.lid for e in compose(s, pair).crop_eyes)
