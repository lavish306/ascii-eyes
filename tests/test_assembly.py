from pathlib import Path
from hashlib import sha256

import numpy as np
from PIL import Image

from backend.app.assembly import INTRO, assemble
from backend.app.config import SIZE, FRAMES, EXPORT_FRAMES
from backend.app.enhancement import Planes
from backend.app.pipeline import load, detect, compose, validate_motion, Motion, enhance


def test_black_scatter_settle_and_join():
    grid=np.full((90,160),.7,np.float32)
    blank=np.zeros_like(grid)
    target=Image.new("RGB",SIZE,(12,18,26))
    opening=assemble(Planes(grid,blank,blank,blank),target)
    snapshots={}
    for i,frame in enumerate(opening):
        if i in (0,5,30,90,130,139,160,179):
            snapshots[i]=np.asarray(frame.convert("L"))
    assert i+1==INTRO==EXPORT_FRAMES-FRAMES==180
    assert not snapshots[0].any() and not snapshots[5].any()
    assert 0<np.count_nonzero(snapshots[30])<np.count_nonzero(snapshots[90])
    assert np.array_equal(snapshots[130],snapshots[139])
    assert not np.array_equal(snapshots[139],snapshots[160])
    assert snapshots[130].max()>120 and snapshots[130].min()==0
    assert np.abs(snapshots[179].astype(float)-np.asarray(target.convert("L"))).mean()<3


def test_supplied_guide_images():
    files=sorted(Path("frontend/public").glob("guide-*.jpg"))
    assert len(files)==5 and len({p.read_bytes() for p in files})==5
    assert [sha256(p.read_bytes()).hexdigest() for p in files]==[
        "66f7da3c243f000b5c02bde6ca2209fed778d956d64c9467203a747d9d08cacc",
        "49d3d2e2ade5fba5f5e2bd7187c7bbbcd028c032e7800fbc4b84f7b7890bf349",
        "90789c4f1ee6cd0abdb0b2f6155eefdde3c9d8814745305a0daa9a0414910827",
        "7212e6857aab8dd9a7cc7cdfaf932da4ce2192c88743f792b5856bcba4f6b2c8",
        "d81841b1946171320a3eb035e9f8f0a13307a265c92c1924eb1c3f9a0171d3fa"]
    for i,path in enumerate(files):
        image=load(path)
        assert image.original_size==(1122,1402)
        if i<2:
            scene=compose(image,detect(image))
            assert scene.pair.method==("face" if i==0 else "cascade")
            assert all(len(e.lid)==16 and len(e.iris)==5 and len(e.brow)>=3 for e in scene.pair.eyes)
            validate_motion(scene,Motion(enhance(scene),scene.crop_eyes))
