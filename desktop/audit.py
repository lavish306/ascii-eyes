"""Refuse incomplete, contaminated or unexpected release trees before packaging."""
from pathlib import Path
import sys
import pefile

folder=Path("runtime/desktop-dist/ASCII EYES")
files=[p for p in folder.rglob("*") if p.is_file()]
names={p.name.lower() for p in files}
required={"website.json","qwebp.dll","instrumentserif-italic.ttf",
          "haarcascade_eye.xml","haarcascade_eye_tree_eyeglasses.xml",
          "ascii eyes.exe","python315.dll","qwindows.dll","ffmpegmediaplugin.dll",
          "qt6widgets.dll","qt6multimedia.dll","libmediapipe.dll","face_landmarker.task",
          "ffmpeg.exe","ffprobe.exe","ibmplexmono-bold.ttf","manrope.ttf",
          "instrumentserif-regular.ttf","gpl-3.0.txt","lgpl-3.0.txt","notices.md"}
missing=required-names
public=folder/"_internal/frontend/public"
for name in ["mark.webp","study.webp"]+[f"guide-{i}.jpg" for i in range(5)]:
    if (public/name).read_bytes()!=(Path("frontend/public")/name).read_bytes():
        sys.exit("Unexpected website asset: "+name)
for p in files:
    if p==folder/"_internal/certifi/cacert.pem":
        import certifi
        if p.read_bytes()!=Path(certifi.where()).read_bytes():
            sys.exit("Unexpected CA bundle")
        continue
    if p.name.lower()=="libmediapipe.dll":
        raw=p.read_bytes().lower()
        if any(term in raw for term in (b"clearcut",b"play.googleapis.com",b"wininet.dll",b"winhttp.dll",b"ws2_32.dll")):
            sys.exit("Unexpected network support in the desktop detector. Review before release.")
    if p.suffix.lower() in (".mp4",".m4a",".sqlite",".key",".env",".log",".ps1",".pem") or \
            "webengine" in p.name.lower() or (p.suffix.lower()==".jpg" and
            p not in [public/f"guide-{i}.jpg" for i in range(5)]):
        sys.exit(f"Unexpected file in bundle: {p}")
    if p.suffix.lower() not in (".exe",".dll",".pyd"):
        continue
    with pefile.PE(str(p),fast_load=True) as pe:
        if pe.FILE_HEADER.Machine!=0x8664:
            sys.exit(f"Unexpected architecture: {p}")
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        for entry in getattr(pe,"DIRECTORY_ENTRY_IMPORT",[]):
            name=entry.dll.decode().lower()
            if name.startswith(("vcruntime","msvcp14","concrt14","qt6","avcodec-","avutil-",
                                "avformat-","swresample-","swscale-","python3")) and name not in names:
                missing.add(name)
if missing:
    sys.exit("Missing bundled dependencies: "+", ".join(sorted(missing)))
print("Verified release inventory and direct imports:",len(files),"files")
