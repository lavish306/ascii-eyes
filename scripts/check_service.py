"""Opt-in end-to-end test on an isolated local service, using a consented fixture."""
import hashlib
from pathlib import Path
import secrets
import time

import httpx
import cv2
import numpy as np

from backend.app.media import execute
from backend.app.video import verify


def compare(reference, movie):
    """Compare the opening and corresponding shot endpoints in decoded pixels."""
    def samples(path, indices):
        cap=cv2.VideoCapture(str(path))
        try:
            for i in range(max(indices)+1):
                assert cap.grab()
                if i in indices:
                    ok, image=cap.retrieve()
                    assert ok
                    yield image
        finally:
            cap.release()
    result=[]
    old=samples(reference,[0,42,86,128,179,269])
    new=samples(movie,[180,222,266,308,359,449])
    for a,b in zip(old,new,strict=True):
        result.append(round(float(np.mean(cv2.absdiff(a,b))),3))
    print("Opening and five end poses, decoded mean absolute RGB differences:",result,flush=True)
    assert max(result)==0
    return result


def main():
    source = Path("runtime/private-reference")
    baseline = source/"refined.mp4"
    out = Path("runtime")/("validation-"+secrets.token_hex(4))
    out.mkdir()
    print(out,flush=True)
    def video_hash(path):
        return execute("ffmpeg","-i",path,"-map","0:v","-c","copy","-f","hash","-")
    with httpx.Client(base_url="http://127.0.0.1:8011",timeout=40) as api:
        jobs = []
        for audio in (True,False):
            header = {"Authorization":"Bearer "+secrets.token_hex(32),"Content-Type":"image/jpeg"}
            def post():
                r = api.post("/api/jobs",params={"audio":audio},content=(source/"original.jpg").read_bytes(),headers=header)
                return r.raise_for_status().json()["id"]
            jid = post()
            assert post()==jid
            jobs.append((audio,header,"/api/jobs/"+jid))
        for audio,header,path in jobs:
            deadline = time.monotonic()+520
            states = []
            while time.monotonic()<deadline:
                data = api.get(path,headers=header).raise_for_status().json()
                if data["stage"] not in states:
                    states.append(data["stage"])
                if data["state"] in ("ready","failed"):
                    break
                time.sleep(1)
            print(states,data.get("error"),flush=True)
            assert data["state"]=="ready"
            assert api.get(data["preview"],headers={"Range":"bytes=0-99"}).status_code==206
            file = out/("music.mp4" if audio else "silent.mp4")
            file.write_bytes(api.get(data["download"]).raise_for_status().content)
            verify(file,audio=audio,seconds=15)
            print(audio,file.stat().st_size,hashlib.sha256(file.read_bytes()).hexdigest(),
                  "video",video_hash(file),flush=True)
            if audio:
                compare(baseline,file)
            else:
                assert video_hash(file)==video_hash(out/"music.mp4")
            api.delete(path,headers=header).raise_for_status()


if __name__=="__main__":
    main()
