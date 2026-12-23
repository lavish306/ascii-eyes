"""One supervisor, one disposable renderer at a time, no network listener."""
import json
import sqlite3
from contextlib import suppress
import subprocess
import sys
import time

import psutil

from .config import Problem
from .jobs import Settings, Store

FAILURE = "Creation was interrupted. Please try your photo again."


def render_one(store, jid):
    import cv2
    from .pipeline import make_video
    cv2.setNumThreads(2)
    row = store.get(jid)
    folder = store.root/jid
    photo = folder/("input"+row["suffix"])

    def progress(stage,count):
        with store.db() as db:
            if not db.execute("UPDATE jobs SET stage=?,frames=? WHERE id=? AND state='running'",
                              (stage,count,jid)).rowcount:
                raise Problem("expired","This creation has expired.")
    try:
        if row["audio"] and not store.cfg.music:
            raise Problem("soundtrack","Sound unavailable.")
        make_video(photo,folder/"portrait.mp4",audio=bool(row["audio"]),track=store.cfg.track,
                   progress=progress,consume=True,formation=store.cfg.formation)
        store.finish(jid)
    except Problem as exc:
        safe = {"format","size","dimensions","decode","multiple","no_pair","geometry","clipped"}
        if exc.code in safe:
            store.finish(jid,exc.code,str(exc))
        elif exc.code=="soundtrack" or (row["audio"] and exc.code in ("encode","streams","alignment")):
            store.finish(jid,"soundtrack","Couldn’t prepare the soundtrack. Try again with sound off.")
        else:
            store.finish(jid,"processing",FAILURE)
    finally:
        photo.unlink(missing_ok=True)


def supervise(store,jid):
    start = time.monotonic()
    proc = psutil.Popen([sys.executable,"-m","backend.app.worker",jid],
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    peak = disk = 0
    cpu = {}
    reason = None
    try:
        while proc.poll() is None:
            rss = 0
            for child in [proc,*proc.children(recursive=True)]:
                with suppress(psutil.NoSuchProcess), child.oneshot():
                    rss += child.memory_info().rss
                    t = child.cpu_times()
                    cpu[child.pid] = t.user+t.system
            peak = max(peak,rss)
            size = 0
            for path in (store.root/jid).rglob("*"):
                try:
                    if path.is_file():
                        size += path.stat().st_size
                except FileNotFoundError:
                    pass
            disk = max(disk,size)
            try:
                with store.db(read=True) as db:
                    row = db.execute("SELECT state FROM jobs WHERE id=?",(jid,)).fetchone()
                cancelled = not row or row["state"]=="cancelled"
            except sqlite3.OperationalError as exc:
                # A single failed cancellation probe must not kill a healthy
                # renderer. Progress writes also check cancellation.
                cancelled = False
                print(json.dumps(dict(event="probe_error",code=getattr(exc,"sqlite_errorname",""))),flush=True)
            if cancelled:
                reason = "cancelled"
            elif time.monotonic()-start>store.cfg.timeout:
                reason = "timeout"
            elif peak>store.cfg.ram*2**20 or disk>96*2**20:
                reason = "resources"
            if reason:
                break
            time.sleep(.35)
    except psutil.NoSuchProcess:
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            terminate(proc)
    complete(store,jid,proc,start,peak,disk,cpu,reason)


def terminate(proc):
    try:
        children = proc.children(recursive=True)
        proc.kill()
        for child in children:
            try:
                child.kill()
            except psutil.NoSuchProcess:
                pass
        proc.wait(timeout=5)
    except psutil.NoSuchProcess:
        pass


def complete(store,jid,proc,start,peak,disk,cpu,reason):
    if reason or proc.returncode:
        store.finish(jid,reason or "processing",
                     "Rendering timed out. Try a smaller photo." if reason=="timeout" else FAILURE)
    with store.db() as db:
        row = db.execute("SELECT state,code FROM jobs WHERE id=?",(jid,)).fetchone()
    print(json.dumps(dict(event="render",seconds=round(time.monotonic()-start,2),
                          cpu_seconds=round(sum(cpu.values()),2),peak_mib=round(peak/2**20,2),
                          disk_mib=round(disk/2**20,2),exit=proc.returncode,
                          state=row["state"] if row else "removed",
                          reason=reason or (row and row["code"]))),flush=True)


def main():
    store = Store(Settings.env())
    if len(sys.argv)==2:
        render_one(store,sys.argv[1])
        return
    while True:
        jid = None
        try:
            store.clean()
            jid = store.claim()
            if jid:
                supervise(store,jid)
            else:
                time.sleep(1)
        except Exception as exc:
            print(json.dumps(dict(event="worker_error",kind=type(exc).__name__)),flush=True)
            if jid:
                store.finish(jid,"processing",FAILURE)
            time.sleep(2)


if __name__=="__main__":
    main()
