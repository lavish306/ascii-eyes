"""Collect actual installed distribution notices, independent of the developer's site-packages."""
from pathlib import Path
import importlib.metadata as metadata
import shutil
import sys

root=Path(__file__).resolve().parents[1]
target=root/"runtime/desktop-dist/ASCII EYES/licenses"
target.mkdir(exist_ok=True)
# PyInstaller's sounddevice hook includes 32-bit and optional ASIO variants.
# The x64 renderer never records sound or uses OpenCV's video file backend.
internal=target.parent/"_internal"
for path in (internal/"_sounddevice_data/portaudio-binaries").glob("libportaudio*"):
    if path.name!="libportaudio64bit.dll":
        path.unlink()
import cv2
for name in ("haarcascade_eye.xml","haarcascade_eye_tree_eyeglasses.xml"):
    shutil.copyfile(Path(cv2.data.haarcascades)/name,internal/"cv2/data"/name)
for path in internal.rglob("opencv_videoio_ffmpeg*.dll"):
    path.unlink()
for source in [root/"LICENSE",root/"ASSETS.md",root/"desktop/NOTICES.md",
               Path(sys.base_prefix)/"LICENSE.txt"]:
    shutil.copyfile(source,target/("Python.txt" if source.name=="LICENSE.txt" else source.name))
catalog=[]
for dist in metadata.distributions():
    name=dist.name
    if name.lower().replace("-","_") in ("pyside6_webengine","pyside6_pdf","pip","setuptools"):
        continue
    catalog.append(f"{name} {dist.version}")
    for entry in dist.files or []:
        if (entry.name.lower().startswith(("license","licence","copying","notice","copyright")) and
                not entry.name.startswith("LicenseRef-Qt-Commercial") and entry.suffix.lower() in ("",".txt",".md",".rst")):
            path=dist.locate_file(entry)
            if path.is_file():
                dest=target/name/("-".join(entry.parts[-3:]).replace("..","_"))
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,dest)
(target/"components.txt").write_text("\n".join(sorted(catalog))+"\n",encoding="utf8")
