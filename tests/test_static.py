from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from backend.app import ingest
from backend.app.atlas import calibrate
from backend.app.config import MODEL, SIZE, Problem, Theme
from backend.app.detection import detect
from backend.app.enhancement import enhance
from backend.app.geometry import Eye, Pair, compose, plausible
from backend.app.ingest import Source, load
from backend.app.rendering import render, select
from scripts.render_image import run


@pytest.mark.parametrize("suffix", ["png", "jpg", "webp"])
def test_orientation(tmp_path, suffix):
    path = tmp_path / f"test.{suffix}"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (90, 50)).save(path, exif=exif)
    source = load(path)
    assert source.orientation == 6 and source.original_size == (90, 50)
    assert source.rgb.shape == (90, 50, 3)


def test_corrupt(tmp_path):
    path = tmp_path / "test.png"
    path.write_bytes(b"bad")
    with pytest.raises(Problem, match="read"):
        load(path)


def test_validation(tmp_path, monkeypatch):
    path = tmp_path / "animated.png"
    Image.new("RGB", (64, 64), "black").save(
        path, save_all=True, append_images=[Image.new("RGB", (64, 64), "white")])
    with pytest.raises(Problem, match="still image"):
        load(path)
    Image.new("RGB", (47, 64)).save(path)
    with pytest.raises(Problem, match="pixels"):
        load(path)
    Image.new("RGB", (60, 60)).save(path, format="JPEG")
    with pytest.raises(Problem, match="extension"):
        load(path)
    Image.new("RGBA", (60, 60)).save(path)
    assert load(path).rgb.min() == 255
    monkeypatch.setattr(ingest, "MAX_BYTES", 10)
    with pytest.raises(Problem, match="MiB"):
        load(path)


@pytest.fixture
def scene():
    arr = np.tile(np.arange(256, dtype=np.uint8)[None, :, None], (100, 1, 3))
    return compose(Source(arr, 1, (256, 100)),
                   Pair("cascade", (Eye((64, 45), 53), Eye((192, 50), 52)), 2.5))


def test_common_transform(scene):
    assert scene.padded and scene.box == (0, 0, 256, 100)
    assert scene.crop_eyes[0].center == (.25, .45)
    assert scene.crop_eyes[1].center == (.75, .5)
    a, b = scene.pair.eyes
    assert not plausible(b, a)
    assert not plausible(a, replace(b, center=(192, 99)))
    with pytest.raises(Problem, match="space"):
        compose(scene.source, Pair("face", (replace(a, brow=((60, -1),)), b)))


def test_atlas():
    atlas = calibrate(Theme())
    assert atlas.chars[0] == " " and atlas.coverage[0] == 0
    assert np.all(np.diff(atlas.luminance) >= 0)
    np.testing.assert_allclose(atlas.masks.mean((1, 2)) / 255, atlas.coverage)
    assert calibrate(Theme()) is atlas


def test_determinism_and_tones(scene):
    planes = enhance(scene)
    first = np.asarray(render(planes))
    assert first.shape == (SIZE[1], SIZE[0], 3)
    assert np.array_equal(first, np.asarray(render(enhance(scene))))
    assert np.all(first[0] == Theme.paper)
    assert first[:, :400].mean() < first[:, -400:].mean()
    blank = replace(planes, tone=np.zeros_like(planes.tone))
    assert np.all(np.asarray(render(blank)) == Theme.paper)


def test_edge_direction(scene):
    planes = enhance(scene)
    ones = np.ones_like(planes.tone)
    base = replace(planes, tone=ones * .12, focus=ones)
    atlas = calibrate(Theme())
    def glyph(x, y):
        return atlas.chars[select(replace(base, dx=ones*x, dy=ones*y), atlas, (1, 1)).item()]
    assert glyph(1, 0) == "|"
    assert glyph(0, 1) in "-="


@pytest.mark.skipif(not MODEL.exists(), reason="requires local Face Landmarker")
def test_no_silent_crop(tmp_path):
    path = tmp_path / "plain.png"
    Image.new("RGB", (600, 320), "gray").save(path)
    with pytest.raises(Problem) as error:
        detect(load(path))
    assert error.value.code == "no_pair"
    with pytest.raises(Problem, match="new PNG"):
        run(path, path, Theme())
