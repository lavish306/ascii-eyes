"""Anonymous same-site API. Raw image bodies, no user-supplied filesystem paths."""
import asyncio
from base64 import b64encode
import hashlib
from contextlib import asynccontextmanager, suppress
import re
import secrets
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.concurrency import run_in_threadpool

from .config import MAX_BYTES, EXPORT_FRAMES, FPS, SIZE
from .jobs import Rejected, Settings, Store
from .media import ROOT
from . import feedback

TYPES = {"image/png":(".png",b"\x89PNG\r\n\x1a\n"),"image/jpeg":(".jpg",b"\xff\xd8\xff"),
         "image/webp":(".webp",b"RIFF")}


def error(exc):
    return JSONResponse({"error":{"code":exc.code,"message":str(exc),"retry":exc.retry}},
                        status_code=exc.status,headers={"Retry-After":str(exc.retry)} if exc.retry else {})


def owner(req):
    token = req.headers.get("authorization","")
    if not re.fullmatch(r"Bearer [0-9a-f]{64}",token):
        raise Rejected(401,"token","Start a new creation.")
    # A high-entropy client key survives a restart even when dev signing keys rotate.
    return hashlib.sha256(token.encode()).hexdigest()


def identifier(jid):
    if not re.fullmatch("[0-9a-f]{32}",jid):
        raise Rejected(404,"missing","This creation is unavailable.")
    return jid


def create_app(cfg):
    store = Store(cfg)
    slots = asyncio.Semaphore(2)
    mail_slots = asyncio.Semaphore(2)
    static = ROOT/"frontend/out"
    # Static Next export uses inline bootstrap scripts; pin only this build.
    hashes = set()
    for page in static.rglob("*.html"):
        for script in re.findall(r"<script>(.*?)</script>",page.read_text(encoding="utf8"),re.S):
            digest = b64encode(hashlib.sha256(script.encode()).digest()).decode()
            hashes.add(f"'sha256-{digest}'")
    policy = ("default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
              "img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
              "script-src 'self' "+" ".join(sorted(hashes)))

    @asynccontextmanager
    async def lifespan(app):
        async def janitor():
            while True:
                try:
                    await run_in_threadpool(store.clean)
                except Exception as exc:
                    print('{"event":"cleanup_error","kind":"%s"}'%type(exc).__name__,flush=True)
                await asyncio.sleep(20)
        task = asyncio.create_task(janitor())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    app = FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    app.state.store = store
    app.add_middleware(CORSMiddleware,allow_origins=[cfg.origin],allow_methods=["GET","POST","DELETE","HEAD"],
                       allow_headers=["Authorization","Content-Type","Range"],expose_headers=["Retry-After"])

    def request_limit(ip):
        with store.db() as db:
            store.rate(db,ip,"requests",180,60)

    @app.middleware("http")
    async def guard(req,call_next):
        try:
            if cfg.production and req.url.scheme!="https":
                raise Rejected(403,"https","Use a secure connection.")
            if req.url.path.startswith("/api/"):
                if req.headers.get("origin",cfg.origin)!=cfg.origin:
                    raise Rejected(403,"origin","Use the original website.")
                if cfg.production:
                    await run_in_threadpool(request_limit,req.client.host)
            res = await call_next(req)
        except Rejected as exc:
            res = error(exc)
        except Exception as exc:
            print('{"event":"request_error","kind":"%s","sqlite":"%s"}'%(
                type(exc).__name__,getattr(exc,"sqlite_errorname","")),flush=True)
            res = error(Rejected(503,"service","Service unavailable. Try again shortly."))
        res.headers.update({"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff",
                            "Referrer-Policy":"no-referrer","X-Frame-Options":"DENY",
                            "Permissions-Policy":"camera=(), microphone=(), geolocation=()",
                            "Content-Security-Policy":policy})
        if cfg.production:
            res.headers["Strict-Transport-Security"]="max-age=31536000"
        return res

    @app.exception_handler(Rejected)
    async def handle(req,exc):
        return error(exc)

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(HTTPException)
    async def invalid(req,exc):
        return error(Rejected(getattr(exc,"status_code",400),"request","This request is unavailable."))

    @app.get("/api/config")
    def config(request:Request):
        with store.db(read=True) as db:
            retry = store.remaining(db,request.client.host)
        return {"music":cfg.music,"feedback":feedback.configured(),"ttl":cfg.retention,"frames":EXPORT_FRAMES,
                "size":SIZE,"fps":FPS,"maxBytes":MAX_BYTES,"retry":retry}

    def mail_limit(ip):
        with store.db() as db:
            store.rate(db,ip,"feedback",3,900)
            store.rate(db,"all","mail-total",40,3600)

    @app.post("/api/feedback")
    async def send_feedback(request:Request):
        if request.headers.get("origin")!=cfg.origin:
            raise Rejected(403,"origin","Use the original website.")
        if request.headers.get("content-type","").split(";")[0].strip().lower()!="application/json":
            raise Rejected(415,"format","Send a plain text message using the form.")
        size=request.headers.get("content-length","")
        if not size.isdigit() or len(size)>5 or not 0<int(size)<=16384:
            raise Rejected(413,"size","The message is too large.")
        if not feedback.configured():
            raise Rejected(503,"mail","Email is unavailable right now. Please try later.")
        if mail_slots.locked():
            raise Rejected(503,"busy","Please try again shortly.")
        async with mail_slots:
            await run_in_threadpool(mail_limit,request.client.host)
            data=bytearray()
            try:
                async with asyncio.timeout(10):
                    async for chunk in request.stream():
                        if len(data)+len(chunk)>int(size):
                            raise ValueError
                        data.extend(chunk)
                note=feedback.Feedback.model_validate_json(data)
            except (ValueError,TimeoutError):
                raise Rejected(422,"message","Check your message and optional email address.")
            try:
                await run_in_threadpool(feedback.deliver,note)
            except Exception:
                raise Rejected(503,"mail","Email delivery couldn't be confirmed. Please try later.")
        return {"sent":True}

    @app.post("/api/jobs",status_code=202)
    async def submit(request:Request,audio:bool=False):
        key = owner(request)
        if cfg.production:
            def flood_limit():
                with store.db() as db:
                    store.rate(db,request.client.host,"upload",20,60)
            await run_in_threadpool(flood_limit)
        mime = request.headers.get("content-type","").lower()
        if mime not in TYPES:
            raise Rejected(415,"format","Choose a JPG, PNG or WebP photograph.")
        length = request.headers.get("content-length","")
        if not length.isdigit() or len(length)>9 or not 0<int(length)<=MAX_BYTES:
            raise Rejected(413,"size","Choose a photo up to 20 MiB.")
        if slots.locked():
            raise Rejected(503,"busy","Uploads are busy. Try again shortly.",10)
        suffix,magic = TYPES[mime]
        async with slots:
            data = bytearray()
            try:
                async with asyncio.timeout(35):
                    async for chunk in request.stream():
                        if len(data)+len(chunk)>int(length):
                            raise Rejected(413,"size","Upload exceeds its declared size.")
                        data.extend(chunk)
            except TimeoutError:
                raise Rejected(408,"timeout","Upload timed out. Try again.")
            if (len(data)!=int(length) or not data.startswith(magic)
                    or (suffix==".webp" and data[8:12]!=b"WEBP")):
                raise Rejected(415,"format","Photo data doesn't match the file type. Choose another photo.")
            jid = await run_in_threadpool(store.submit,request.client.host,key,data,suffix,audio)
        return {"id":jid}

    @app.get("/api/jobs/{jid}")
    def status(jid:str,request:Request):
        row = store.get(identifier(jid),owner(request))
        data = {k:row[k] for k in ("state","stage","frames","expires","audio")}
        data["remaining"] = max(0,row["expires"]-int(time.time()))
        if row["state"]=="failed":
            data["error"] = {"code":row["code"],"message":row["message"],"retry":None}
        if row["state"]=="ready":
            if not (store.root/jid/"portrait.mp4").is_file():
                raise Rejected(410,"expired","Your video is unavailable. Upload your photo again.")
            until = min(row["expires"],int(time.time())+300)
            for action in ("preview","download"):
                sig = store.sign(f"{jid}:{until}:{action}")
                data[action] = f"/api/media/{jid}/{action}?until={until}&sig={sig}"
        return data

    @app.delete("/api/jobs/{jid}")
    def remove(jid:str,request:Request):
        store.get(identifier(jid),owner(request))
        with store.db() as db:
            db.execute("UPDATE jobs SET expires=0,state='cancelled' WHERE id=?",(jid,))
        return {"state":"cancelled"}

    @app.api_route("/api/media/{jid}/{action}",methods=["GET","HEAD"])
    def media(jid:str,action:str,until:int,sig:str):
        identifier(jid)
        if (action not in ("preview","download") or not re.fullmatch("[0-9a-f]{64}",sig)
                or not secrets.compare_digest(sig,store.sign(f"{jid}:{until}:{action}"))):
            raise Rejected(403,"link","Request a new video link.")
        if until<=time.time():
            raise Rejected(410,"expired","Request a fresh video link.")
        row = store.get(jid)
        path = store.root/jid/"portrait.mp4"
        if row["state"]!="ready" or not path.is_file() or (cfg.production and row["audio"] and not cfg.music):
            raise Rejected(410,"expired","Your video is unavailable.")
        return FileResponse(path,media_type="video/mp4",filename="ascii-eyes.mp4",
                            content_disposition_type="inline" if action=="preview" else "attachment")

    if static.is_dir():
        app.mount("/",StaticFiles(directory=static,html=True))
    return app


app = create_app(Settings.env())
