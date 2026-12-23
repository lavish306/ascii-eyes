"""Private, single-host job spool. SQLite transactions serialize admission and claims."""
from contextlib import contextmanager, closing
from dataclasses import dataclass
import hashlib
import hmac
import math
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import time

from .config import Problem
from .media import ROOT


@dataclass(frozen=True)
class Settings:
    root: Path
    secret: bytes
    origin: str
    music: bool
    retention: int = 1800
    timeout: int = 420
    capacity: int = 4
    quota: int = 1024
    ram: int = 1200
    track: Path | None = None
    production: bool = False
    formation: bool = True

    @classmethod
    def env(cls):
        e = os.environ
        mode = e.get("EYES_ENV","development")
        if mode not in ("production","development","test"):
            raise RuntimeError("Unknown EYES_ENV")
        prod = mode == "production"
        secret = e.get("EYES_SECRET","").encode()
        origin = e.get("EYES_ORIGIN","http://127.0.0.1:8000").rstrip("/")
        if prod and (len(secret)<32 or not origin.startswith("https://") or "*" in origin):
            raise RuntimeError("Configure HTTPS origin and a strong EYES_SECRET.")
        settings = cls(Path(e.get("EYES_STORAGE",ROOT/"runtime/jobs")).resolve(),
                   secret or secrets.token_bytes(32),origin,
                   e.get("EYES_AUDIO","off" if prod else "on")=="on" and
                   (not prod or e.get("EYES_AUDIO_RIGHTS")=="confirmed"),
                   *(int(e.get("EYES_"+key,default)) for key,default in (
                       ("TTL",1800),("TIMEOUT",420),("CAPACITY",4),
                       ("QUOTA_MB",1024),("RAM_MB",1200))),
                   Path(e["EYES_TRACK"]).resolve() if e.get("EYES_TRACK") else None,prod,
                   e.get("EYES_FORMATION","on")=="on")
        if (min(settings.timeout,settings.retention,settings.capacity,
                settings.quota,settings.ram)<1 or settings.retention>86400
                or settings.timeout*settings.capacity>86400):
            raise RuntimeError("Use positive limits and expiry within one day.")
        return settings


class Rejected(Problem):
    def __init__(self,status,code,message,retry=None):
        super().__init__(code,message)
        self.status,self.retry = status,retry


class Store:
    def __init__(self, cfg):
        self.cfg = cfg
        self.root = cfg.root
        if self.root.is_relative_to((ROOT/"frontend").resolve()):
            raise RuntimeError("Use a private storage directory.")
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        with self.db() as conn:
            conn.executescript("""
              CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, owner TEXT UNIQUE, digest TEXT, suffix TEXT,
                audio INTEGER, state TEXT, stage TEXT, frames INTEGER DEFAULT 0,
                created INTEGER, expires INTEGER, code TEXT, message TEXT);
              CREATE TABLE IF NOT EXISTS limits(bucket TEXT, at INTEGER);
              CREATE TABLE IF NOT EXISTS creations(id TEXT PRIMARY KEY, visitor TEXT, admitted REAL);
              CREATE INDEX IF NOT EXISTS window_by_ip ON creations(visitor,admitted);
              CREATE INDEX IF NOT EXISTS buckets ON limits(bucket,at);
            """)

    @contextmanager
    def db(self, *, read=False):
        with closing(sqlite3.connect(self.root/"jobs.sqlite",timeout=8)) as conn, conn:
            conn.row_factory = sqlite3.Row
            # Status reads must not reserve the writer lock. Retain the journal
            # between writes to avoid delete/recreate races on Windows.
            if read:
                conn.execute("PRAGMA query_only=ON")
            else:
                conn.execute("PRAGMA journal_mode=PERSIST")
            conn.execute("BEGIN" if read else "BEGIN IMMEDIATE")
            yield conn

    def sign(self, value):
        return hmac.digest(self.cfg.secret,value.encode(),"sha256").hex()

    def rate(self,conn,ip,kind,maximum,period):
        now = int(time.time())
        bucket = self.sign(kind+":"+ip)
        conn.execute("DELETE FROM limits WHERE at<=?",(now-3600,))
        count,oldest = conn.execute("SELECT count(*),min(at) FROM limits WHERE bucket=? AND at>?",
                                    (bucket,now-period)).fetchone()
        if count >= maximum:
            raise Rejected(429,"limit","Please wait before trying again.",oldest+period-now)
        conn.execute("INSERT INTO limits VALUES(?,?)",(bucket,now))

    def remaining(self,conn,ip):
        if not self.cfg.production:
            return 0
        now=time.time()
        third=conn.execute("""SELECT admitted FROM creations WHERE visitor=? AND admitted>?
                              ORDER BY admitted DESC LIMIT 1 OFFSET 2""",
                           (self.sign("visitor:"+ip),now-900)).fetchone()
        return math.ceil(third[0]+900-now) if third else 0

    def get(self,jid,owner=None):
        with self.db(read=True) as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
        if not row or (owner is not None and not secrets.compare_digest(owner,row["owner"])):
            raise Rejected(404,"missing","This creation is unavailable. Upload your photo again.")
        if row["expires"]<=time.time():
            raise Rejected(410,"expired","This creation has expired. Upload your photo again.")
        return row

    def submit(self,ip,owner,data,suffix,audio):
        now = int(time.time())
        digest = hashlib.sha256(data).hexdigest()
        with self.db() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE owner=?",(owner,)).fetchone()
            if row:
                if row["digest"]!=digest or row["audio"]!=audio or row["suffix"]!=suffix:
                    raise Rejected(409,"duplicate","Start a new creation for a different photo or sound setting.")
                return row["id"]
            if audio and not self.cfg.music:
                raise Rejected(409,"soundtrack","Sound is unavailable. Switch it off and try again.")
            retry = self.remaining(conn,ip)
            if retry:
                raise Rejected(429,"cooldown","Three creations per network every 15 minutes.",retry)
            active = conn.execute("SELECT count(*) FROM jobs WHERE state IN ('running','queued')").fetchone()[0]
            if active>=self.cfg.capacity:
                raise Rejected(503,"busy","The queue is full. Please try again shortly.",30)
            # Reserve a bounded workspace per outstanding render.
            used = sum(f.stat().st_size for f in self.root.glob("*/*") if f.is_file())
            reserve = (active+1)*96*2**20
            if used+reserve>self.cfg.quota*2**20 or shutil.disk_usage(self.root).free<reserve:
                raise Rejected(507,"storage","Temporary storage is full. Try again later.")
            jid = secrets.token_hex(16)
            folder = self.root/jid
            folder.mkdir(mode=0o700)
            try:
                (folder/".eyes-job").touch()
                (folder/("input"+suffix)).write_bytes(data)
                if self.cfg.production:
                    conn.execute("INSERT INTO creations VALUES(?,?,?)",
                                 (jid,self.sign("visitor:"+ip),time.time()))
                conn.execute("""INSERT INTO jobs(id,owner,digest,suffix,audio,state,stage,created,expires)
                    VALUES(?,?,?,?,?,'queued','queued',?,?)""",
                    (jid,owner,digest,suffix,int(audio),now,now+self.cfg.timeout*self.cfg.capacity))
            except Exception:
                shutil.rmtree(folder,ignore_errors=True)
                raise
        return jid

    def claim(self):
        with self.db() as conn:
            if conn.execute("SELECT 1 FROM jobs WHERE state='running'").fetchone():
                return None
            row = conn.execute("SELECT id FROM jobs WHERE state='queued' AND expires>? ORDER BY created,rowid LIMIT 1",(time.time(),)).fetchone()
            if row:
                conn.execute("UPDATE jobs SET state='running',stage='checking',expires=? WHERE id=?",
                             (int(time.time())+self.cfg.timeout+10,row[0]))
                return row[0]

    def finish(self,jid,code=None,message=None):
        state = "failed" if code else "ready"
        with self.db() as conn:
            updated=conn.execute("""UPDATE jobs SET state=?,stage=?,code=?,message=?,expires=?
                          WHERE id=? AND state='running'""",
                         (state,state,code,message,int(time.time())+self.cfg.retention,jid))
            if updated.rowcount and code:
                conn.execute("DELETE FROM creations WHERE id=?",(jid,))

    def clean(self):
        now = int(time.time())
        with self.db() as conn:
            conn.execute("DELETE FROM limits WHERE at<=?",(now-3600,))
            conn.execute("""UPDATE jobs SET state='failed',stage='failed',code='timeout',
                          message='The worker timed out. Please try again.',expires=?
                          WHERE expires<=? AND state IN ('running','queued')""",
                         (now+self.cfg.retention,now))
            conn.execute("""DELETE FROM creations WHERE admitted<=?
                          OR id IN (SELECT id FROM jobs WHERE state='failed')""",(time.time()-900,))
            ids = conn.execute("SELECT id FROM jobs WHERE expires<=? OR state='failed'",(now,)).fetchall()
            for row in ids:
                folder = self.root/row[0]
                if folder.exists():
                    shutil.rmtree(folder,ignore_errors=True)
                if not folder.exists():
                    conn.execute("DELETE FROM jobs WHERE id=? AND expires<=?",(row[0],now))
            # Recover a directory left between creation and transaction commit.
            for folder in self.root.iterdir():
                if (folder.is_dir() and not folder.is_symlink() and (folder/".eyes-job").is_file()
                        and len(folder.name)==32 and
                        all(c in "0123456789abcdef" for c in folder.name) and
                        not conn.execute("SELECT 1 FROM jobs WHERE id=?",(folder.name,)).fetchone()):
                    shutil.rmtree(folder,ignore_errors=True)
