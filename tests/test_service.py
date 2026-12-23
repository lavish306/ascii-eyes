from dataclasses import replace
from pathlib import Path
import secrets
import time

from fastapi.testclient import TestClient
import pytest

from backend.app.api import create_app
from backend.app.jobs import Settings,Store,Rejected
from backend.app.worker import render_one


@pytest.fixture
def cfg(tmp_path):
    return Settings(tmp_path,secrets.token_bytes(32),"http://testserver",True)


def headers(mime="image/jpeg"):
    return {"Authorization":"Bearer "+secrets.token_hex(32),"Content-Type":mime}


JPEG=b"\xff\xd8\xffbad"


def test_access_and_link_expiration(cfg):
    app=create_app(cfg)
    store=app.state.store
    client=TestClient(app)
    h=headers()
    def submit():
        return client.post("/api/jobs",headers=h,content=JPEG).json()["id"]
    jid=submit()
    assert submit()==jid
    url="/api/jobs/"+jid
    assert client.get(url,headers=headers()).status_code==404
    assert client.delete(url,headers=headers()).status_code==404
    assert client.get(url).status_code==401
    assert client.get("/api/jobs/../invalid",headers=h).status_code==404
    assert client.get(url,headers=h).json()["state"]=="queued"
    assert store.claim()==jid
    assert Store(cfg).claim() is None
    file=cfg.root/jid/"portrait.mp4"
    file.write_bytes(b"fixture")
    store.finish(jid)
    result=client.get(url,headers=h).json()
    assert client.get(result["preview"],headers={"Range":"bytes=0-2"}).content==b"fix"
    assert client.get(result["download"]).content==b"fixture"
    assert client.get(result["download"].replace("download","preview")).status_code==403
    sig=store.sign(f"{jid}:1:preview")
    assert client.get(f"/api/media/{jid}/preview?until=1&sig={sig}").status_code==410
    file.unlink()
    assert client.get(result["download"]).status_code==410
    assert client.get(url,headers=h).status_code==410
    client.delete(url,headers=h)
    store.clean()
    assert not (cfg.root/jid).exists()


def test_upload_safety(cfg):
    app=create_app(cfg)
    client=TestClient(app)
    for mime,body,status in [("image/png",JPEG,415),("video/mp4",JPEG,415),
                             ("image/webp",b"RIFF1234junk",415),("image/jpeg",b"",413)]:
        assert client.post("/api/jobs",content=body,headers=headers(mime)).status_code==status
    assert client.post("/api/jobs",headers={**headers(),"Content-Length":"20971521"},content=JPEG).status_code==413
    assert client.post("/api/jobs",headers={**headers(),"Origin":"https://outside.invalid"},content=JPEG).status_code==403
    h={**headers(),"Content-Disposition":'attachment; filename="../../evil.jpg"'}
    jid=client.post("/api/jobs",headers=h,content=JPEG).json()["id"]
    assert list((cfg.root/jid).glob("*.jpg"))==[cfg.root/jid/"input.jpg"]
    assert not (cfg.root.parent/"evil.jpg").exists()
    assert client.post("/api/jobs",headers=h,content=JPEG+b"x").status_code==409
    store=app.state.store
    render_one(store,store.claim())
    assert store.get(jid)["code"]=="decode"
    store.clean()
    assert not (cfg.root/jid).exists()


def test_queue_restart_and_expiry(cfg):
    store=Store(replace(cfg,capacity=1))
    jid=store.submit("one","owner",JPEG,".jpg",False)
    with pytest.raises(Rejected,match="queue"):
        store.submit("two","owner2",JPEG,".jpg",False)
    restarted=Store(cfg)
    assert restarted.claim()==jid
    with restarted.db() as db:
        db.execute("UPDATE jobs SET expires=?",(time.time()-3,))
    with pytest.raises(Rejected,match="expired"):
        restarted.get(jid)
    restarted.clean()
    assert not (cfg.root/jid).exists()


def test_admission_limits(cfg):
    client=TestClient(create_app(replace(cfg,production=True,music=False)),base_url="https://testserver")
    assert client.post("/api/jobs?audio=true",headers=headers(),content=JPEG).status_code==409
    for _ in range(3):
        assert client.post("/api/jobs",headers=headers(),content=JPEG).status_code==202
    r=client.post("/api/jobs",headers=headers(),content=JPEG)
    assert r.status_code==429 and int(r.headers["retry-after"])>0
    with pytest.raises(Rejected,match="storage"):
        Store(replace(cfg,quota=1)).submit("other","key",JPEG,".jpg",False)


def test_production_defaults(monkeypatch):
    monkeypatch.setenv("EYES_ENV","production")
    monkeypatch.delenv("EYES_SECRET",raising=False)
    with pytest.raises(RuntimeError):
        Settings.env()
    monkeypatch.setenv("EYES_SECRET",secrets.token_hex(32))
    monkeypatch.setenv("EYES_ORIGIN","https://site.invalid")
    monkeypatch.delenv("EYES_AUDIO",raising=False)
    assert not Settings.env().music
    monkeypatch.setenv("EYES_AUDIO","on")
    monkeypatch.delenv("EYES_AUDIO_RIGHTS",raising=False)
    assert not Settings.env().music
    monkeypatch.setenv("EYES_AUDIO_RIGHTS","confirmed")
    assert Settings.env().music


def test_production_headers_and_origin(cfg):
    secure=replace(cfg,origin="https://site.invalid",production=True,music=False)
    client=TestClient(create_app(secure),base_url=secure.origin)
    config=client.get("/api/config")
    assert config.json()["music"] is False
    assert "no-store" in config.headers["cache-control"]
    assert "max-age" in config.headers["strict-transport-security"]
    assert "frame-ancestors 'none'" in config.headers["content-security-policy"]
    assert client.get("/api/config",headers={"Origin":"https://other.invalid"}).status_code==403
    assert client.get("http://site.invalid/api/config").status_code==403


def test_public_window_restart_cancel_and_local_default(cfg,monkeypatch):
    secure=replace(cfg,origin="https://studio.invalid",production=True)
    now=[1_900_000_000]
    monkeypatch.setattr(time,"time",lambda:now[0])
    client=TestClient(create_app(secure),base_url=secure.origin)
    h=headers()
    def create(h):
        return client.post("/api/jobs",content=JPEG,headers=h)
    jid=create(h).json()["id"]
    assert create(h).json()["id"]==jid
    assert client.get("/api/config").json()["retry"]==0
    for _ in range(2):
        assert create(headers()).status_code==202
    assert client.get("/api/config").json()["retry"]==900
    assert client.delete("/api/jobs/"+jid,headers=h).status_code==200
    now[0]+=61
    client=TestClient(create_app(secure),base_url=secure.origin)
    assert client.get("/api/config").json()["retry"]==839
    denied=create({**headers(),"X-Forwarded-For":"203.0.113.7","Host":"localhost"})
    assert denied.status_code==429 and denied.headers["retry-after"]=="839"
    now[0]+=839
    assert create(headers()).status_code==202
    local=Store(cfg)
    with local.db() as db:
        assert local.remaining(db,"testclient")==0


def test_retiming_and_formation():
    import numpy as np
    from backend.app.pipeline import poses
    from backend.app.rendering import reveal
    original=list(poses())
    extended=list(poses(True))
    assert len(extended)==450
    assert [p.blink for p in extended if p.blink]==[p.blink for p in original if p.blink]
    for shot in range(5):
        old=[p for p in original if p.shot==shot]
        new=[p for p in extended if p.shot==shot]
        assert (old[0],old[-1])==(new[0],new[-1])
    gains=np.stack([reveal(10,288,i/30) for i in range(31)])
    assert np.all(np.diff(gains,axis=0)>=0)
    assert gains[0].mean()<.5 and np.allclose(gains[-1],1)


def test_formation_does_not_change_later_frames():
    from backend.app.pipeline import frames,load,detect,compose,Motion,enhance
    from itertools import islice
    path=Path("runtime/private-reference/original.jpg")
    if not path.exists():
        pytest.skip("private fixture absent")
    source=load(path)
    scene=compose(source,detect(source))
    motion=Motion(enhance(scene),scene.crop_eyes)
    before=frames(motion,extended=True)
    after=frames(motion,extended=True,formation=True)
    for i,(a,b) in enumerate(islice(zip(before,after),32)):
        assert (a.tobytes()==b.tobytes()) == (i>=30)


def test_oversized_dimensions_rejected_before_decode(tmp_path):
    import struct,zlib
    from PIL import Image
    from backend.app.ingest import load,Problem
    path=tmp_path/"oversize.png"
    Image.new("RGB",(64,64)).save(path)
    data=bytearray(path.read_bytes())
    for width,height in [(8193,64),(4096,4096),(50000,50000)]:
        data[16:24]=struct.pack(">II",width,height)
        data[29:33]=struct.pack(">I",zlib.crc32(data[12:29]))
        path.write_bytes(data)
        with pytest.raises(Problem) as exc:
            load(path)
        assert exc.value.code in {"dimensions","decode"}


def test_concurrent_rate_admission_and_reads(cfg):
    from concurrent.futures import ThreadPoolExecutor
    store=Store(replace(cfg,production=True))
    def admit(i):
        try:
            return store.submit("network",str(i),JPEG,".jpg",False)
        except Rejected as exc:
            assert exc.status==429 and exc.code=="cooldown"
    with ThreadPoolExecutor(max_workers=6) as pool:
        admitted=[jid for jid in pool.map(admit,range(12)) if jid]
        assert len(admitted)==3
        with store.db() as writer:
            writer.execute("UPDATE jobs SET frames=5")
            # The last committed version remains readable under a reserved lock.
            assert pool.submit(store.get,admitted[0]).result(timeout=2)["frames"]==0
        assert store.get(admitted[0])["frames"]==5


def test_unlimited_development(tmp_path,monkeypatch):
    monkeypatch.setenv("EYES_ENV","development")
    monkeypatch.setenv("EYES_STORAGE",str(tmp_path))
    monkeypatch.setenv("EYES_COOLDOWN","on")
    monkeypatch.setenv("EYES_HOURLY","1")
    store=Store(Settings.env())
    for i in range(8):
        jid=store.submit("network",str(i),JPEG,".jpg",False)
        assert store.claim()==jid
        store.finish(jid)
        with store.db(read=True) as db:
            assert store.remaining(db,"network")==0
            assert db.execute("SELECT count(*) FROM creations").fetchone()[0]==0


def test_rolling_validation_and_refund(cfg,monkeypatch):
    now=[1_900_000_000.5]
    monkeypatch.setattr(time,"time",lambda:now[0])
    app=create_app(replace(cfg,production=True))
    client=TestClient(app,base_url="https://testserver")
    store=app.state.store
    def create(data=JPEG):
        return client.post("/api/jobs",headers=headers(),content=data)
    assert create(b"bad").status_code==415
    bad=create().json()["id"]
    assert store.claim()==bad
    for _ in range(2):
        assert create().status_code==202
        now[0]+=100
    assert create().status_code==429
    render_one(store,bad)
    assert store.get(bad)["code"]=="decode"
    assert create().status_code==202
    assert create().headers["retry-after"]=="700"
    now[0]+=699.9
    assert create().headers["retry-after"]=="1"
    now[0]+=.1
    assert create().status_code==202
    assert create().headers["retry-after"]=="100"


def test_real_expiry_and_cancellation(cfg,monkeypatch):
    app=create_app(cfg)
    store=app.state.store
    client=TestClient(app)
    h=headers()
    jid=client.post("/api/jobs",headers=h,content=JPEG).json()["id"]
    assert store.claim()==jid
    (cfg.root/jid/"portrait.mp4").write_bytes(b"fixture")
    store.finish(jid)
    url="/api/jobs/"+jid
    data=client.get(url,headers=h).json()
    monkeypatch.setattr(time,"time",lambda:data["expires"]+1)
    assert client.get(data["download"]).status_code==410
    assert client.get(url,headers=h).status_code==410
    store.clean()
    assert not (cfg.root/jid).exists()
    jid=client.post("/api/jobs",headers=headers(),content=JPEG).json()["id"]
    assert client.delete("/api/jobs/"+jid,headers=h).status_code==404


def test_injection_strings_stay_out_of_encoder(cfg):
    client=TestClient(create_app(cfg))
    h={**headers(),"Content-Disposition":'attachment; filename="x.jpg; ffmpeg -i bad"'}
    assert client.post("/api/jobs?audio=true%3Bcmd",headers=h,content=JPEG).status_code==400
    jid=client.post("/api/jobs",headers=h,content=JPEG).json()["id"]
    assert set(p.name for p in (cfg.root/jid).iterdir())=={"input.jpg",".eyes-job"}
    assert client.get("/api/jobs/"+jid+"%3Bcmd",headers=h).status_code==404


def test_silent_export_without_master(tmp_path,monkeypatch):
    from backend.app import video
    from backend.app.config import FRAMES,SIZE
    from PIL import Image
    def missing():
        raise AssertionError("silent export touched soundtrack")
    monkeypatch.setattr(video,"master",missing)
    image=Image.new("RGB",SIZE,"#10131c")
    report=video.encode((image for _ in range(FRAMES)),tmp_path/"silent.mp4",audio=False)
    assert [s["codec_name"] for s in report["streams"]]==["h264"]


def test_multiple_faces(monkeypatch):
    import numpy as np
    from backend.app import detection
    from contextlib import nullcontext
    from types import SimpleNamespace
    if not detection.MODEL.exists():
        pytest.skip("local model absent")
    model=SimpleNamespace(detect=lambda _: SimpleNamespace(face_landmarks=[[],[]]))
    monkeypatch.setattr(detection.mp.tasks.vision.FaceLandmarker,"create_from_options",lambda _:nullcontext(model))
    with pytest.raises(detection.Problem,match="one face"):
        detection.face(np.zeros((160,160,3),dtype=np.uint8),1)


@pytest.mark.parametrize("variant",["single","dark","blur","sideways"])
def test_bad_photos(variant,tmp_path):
    import cv2
    from backend.app.pipeline import make_video
    from backend.app.config import Problem
    src=Path("runtime/private-reference/original.jpg")
    if not src.exists():
        pytest.skip("consented fixture absent")
    rgb=cv2.imread(str(src))
    if variant=="single":
        rgb=rgb[:,:850]
    elif variant=="dark":
        rgb=rgb//100
    elif variant=="sideways":
        rgb=cv2.rotate(rgb,cv2.ROTATE_90_CLOCKWISE)
    else:
        rgb=cv2.resize(cv2.resize(rgb,(16,12)),(1536,1024))
    cv2.imwrite(str(tmp_path/"sample.png"),rgb)
    with pytest.raises(Problem) as err:
        make_video(tmp_path/"sample.png",tmp_path/"fail.mp4",audio=False)
    assert err.value.code in ("no_pair","clipped","geometry")


def test_timeout_recovery_and_isolation(cfg):
    # The local queue is bounded by resource capacity, never by the user's IP.
    cfg=replace(cfg,capacity=2)
    store=Store(cfg)
    orphan=cfg.root/("f"*32)
    orphan.mkdir()
    jid=store.submit("a","one",JPEG,".jpg",False)
    assert store.claim()==jid
    next_id=store.submit("a","two",JPEG,".jpg",False)
    with pytest.raises(Rejected,match="queue") as rejection:
        store.submit("a","three",JPEG,".jpg",False)
    assert rejection.value.status==503
    with store.db() as db:
        db.execute("UPDATE jobs SET expires=0 WHERE id=?",(jid,))
    Store(cfg).clean()
    assert store.get(jid)["code"]=="timeout"
    assert orphan.exists() and store.claim()==next_id
    assert not (cfg.root/jid).exists()


def test_technical_error_sanitized(cfg,monkeypatch):
    from backend.app import pipeline
    from backend.app.config import Problem
    def fail(*args,**kwargs):
        raise Problem("encode","internal encoder details")
    monkeypatch.setattr(pipeline,"make_video",fail)
    store=Store(cfg)
    jid=store.submit("test","owner",JPEG,".jpg",False)
    render_one(store,store.claim())
    row=store.get(jid)
    assert row["code"]=="processing" and "internal" not in row["message"]
    assert not (cfg.root/jid/"input.jpg").exists()


@pytest.mark.parametrize("fmt,mime",[("JPEG","image/jpeg"),("PNG","image/png"),("WEBP","image/webp")])
def test_upright_upload_to_motion(cfg,fmt,mime):
    from backend.app.ingest import load
    from backend.app.detection import detect
    from backend.app.geometry import compose
    from backend.app.animation import Motion
    from backend.app.enhancement import enhance
    from backend.app.pipeline import validate_motion
    from PIL import Image
    import io
    photo=Path("runtime/private-reference/original.jpg")
    if not photo.exists():
        pytest.skip("consented photo absent")
    output=io.BytesIO()
    with Image.open(photo) as im:
        im.save(output,format=fmt,quality=98,lossless=True)
    app=create_app(cfg)
    client=TestClient(app)
    res=client.post("/api/jobs",headers=headers(mime),content=output.getvalue())
    assert res.status_code==202
    src=load(next((cfg.root/res.json()["id"]).glob("input.*")))
    scene=compose(src,detect(src))
    validate_motion(scene,Motion(enhance(scene),scene.crop_eyes))
