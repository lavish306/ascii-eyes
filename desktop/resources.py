"""Build-time downloads only. Reject unexpected upstream changes."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT/"runtime"
ASSETS = RUNTIME/"desktop-assets"
FONTS = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
TOOLS = {
    "ffmpeg.exe":"ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07",
    "ffprobe.exe":"df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08",
}
DOWNLOADS = [
    ("fonts/InstrumentSerif-Italic.ttf",FONTS+"instrumentserif/InstrumentSerif-Italic.ttf","08939b8bdf534afec24ae0ef5e03f948940cd9a8fe08e7fecbad040e62327385"),
    ("fonts/IBMPlexMono-Bold.ttf",FONTS+"ibmplexmono/IBMPlexMono-Bold.ttf","ac27abd6450a64dd94467580a02fe6235156d5b92f2926ebbc8e7489df64e0be"),
    ("licenses/IBM-Plex-Mono.txt",FONTS+"ibmplexmono/OFL.txt","7e6b2818edbd8f6a01ae80641cc8f16a51080d08fb4e532be3a0b6f74adb07da"),
    ("fonts/InstrumentSerif-Regular.ttf",FONTS+"instrumentserif/InstrumentSerif-Regular.ttf","498efd461f6ddfcb7a111bf9a565709d2085d48201d501ead960d93e84ffbb88"),
    ("fonts/Manrope.ttf",FONTS+"manrope/Manrope%5Bwght%5D.ttf","3ae11c49db0455a3cc33e37d380f20fdb8c7f8b41dc07625c177e3d87a9d6ae6"),
    ("licenses/GPL-3.0.txt","https://raw.githubusercontent.com/FFmpeg/FFmpeg/n9.1/COPYING.GPLv3","8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903"),
    ("licenses/LGPL-3.0.txt","https://raw.githubusercontent.com/qt/qtbase/v6.12.1/LICENSES/LGPL-3.0-only.txt","da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768"),
    ("runtime/models/face_landmarker.task","https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task","64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
]


def matches(path,digest):
    return path.is_file() and sha256(path.read_bytes()).hexdigest()==digest


def fetch(item):
    name,url,digest=item
    path=ASSETS/name
    if matches(path,digest):
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    if name.startswith("runtime/") and matches(ROOT/name,digest):
        shutil.copyfile(ROOT/name,path)
        return
    with urllib.request.urlopen(url,timeout=180) as response:
        data=response.read()
    if sha256(data).hexdigest()!=digest:
        raise RuntimeError("Hash mismatch: "+name)
    path.write_bytes(data)


if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch,DOWNLOADS))
    for name,digest in TOOLS.items():
        path=ASSETS/"runtime"/name
        if matches(path,digest):
            continue
        if matches(RUNTIME/name,digest):
            shutil.copyfile(RUNTIME/name,path)
        else:
            archive="ffmpeg-9.1-essentials_build.zip"
            fetch((archive,"https://www.gyan.dev/ffmpeg/builds/packages/"+archive,
                   "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd"))
            with zipfile.ZipFile(ASSETS/archive) as package:
                path.write_bytes(package.read(next(n for n in package.namelist() if n.endswith("/bin/"+name))))
        if not matches(path,digest):
            raise RuntimeError("Hash mismatch: "+name)
    for name in ("instrument-serif-license.txt","manrope-license.txt"):
        shutil.copyfile(ROOT/"frontend/public"/name,ASSETS/"licenses"/name)
    print("Verified desktop tools, fonts, model and licences.")
