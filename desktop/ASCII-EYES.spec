# Run from the repository root with desktop/build.ps1.
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_dynamic_libs
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct,
    VarFileInfo, VarStruct)

root=Path(SPECPATH).parent
sys.path.insert(0,str(root))
from desktop import VERSION
ver=tuple(map(int,VERSION.split(".")))+(0,)
version=VSVersionInfo(
    ffi=FixedFileInfo(filevers=ver,prodvers=ver,mask=63,flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),
    kids=[StringFileInfo([StringTable("040904B0",[
        StringStruct("CompanyName","Lavish Sharma"),
        StringStruct("FileDescription","ASCII EYES"),
        StringStruct("FileVersion",VERSION),
        StringStruct("ProductName","ASCII EYES"),
        StringStruct("OriginalFilename","ASCII EYES.exe"),
        StringStruct("ProductVersion",VERSION)])]),
        VarFileInfo([VarStruct("Translation",[1033,1200])])])
icon=str(root/"frontend/public/favicon.ico")
assets=root/"runtime/desktop-assets"
datas=[(icon,"frontend/public"),(str(root/"frontend/app/portrait.json"),"frontend/app")]
from desktop.content import website
import json
copy_path=assets/"website.json"
copy_path.write_text(json.dumps(website(root)),encoding="utf8")
datas.append((str(copy_path),"."))
for name in ["mark.webp","study.webp"]+[f"guide-{i}.jpg" for i in range(5)]:
    datas.append((str(root/"frontend/public"/name),"frontend/public"))
from desktop.resources import DOWNLOADS,TOOLS
for name in ([item[0] for item in DOWNLOADS]+["runtime/"+n for n in TOOLS]+
             ["licenses/instrument-serif-license.txt","licenses/manrope-license.txt"]):
    datas.append((str(assets/name),Path(name).parent.as_posix()))

a=Analysis([str(root/"desktop/launch.py")],pathex=[str(root)],
    binaries=collect_dynamic_libs("mediapipe"),datas=datas,
    hiddenimports=["mediapipe.tasks.c","PIL.WebPImagePlugin","PIL.JpegImagePlugin","PIL.PngImagePlugin"],
    hooksconfig={"matplotlib":{"backends":["Agg"]}},
    excludes=["tkinter","pytest","IPython","fastapi","uvicorn","PySide6.QtWebEngineCore",
              "PySide6.QtWebEngineWidgets","PySide6.QtWebEngineQuick","PySide6.QtPdf","PySide6.QtQml",
              "PySide6.QtQuick","PySide6.QtQuickWidgets","PySide6.QtMultimediaQuick"])
# Keep upstream plotting examples out of the audited tree as well as Setup.
a.datas=[entry for entry in a.datas if not {"sample_data","plot_directive"}.intersection(Path(entry[0]).parts)]
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name="ASCII EYES",icon=icon,version=version,
        console=False,debug=False,strip=False,upx=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name="ASCII EYES")
