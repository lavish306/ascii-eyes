# Windows edition

[Installation and use](RELEASE.md) · [Test report](TEST-REPORT.md) · [Third-party software](NOTICES.md)

## Architecture

The web studio starts with a static Next.js build served by FastAPI.
Uploads enter a private SQLite queue; a worker runs `make_video` and
exposes a verified result via signed URLs. Development and production
have different admission and audio policies. None of these web services,
secrets, settings or quotas belong in a desktop installation.

`desktop.launch` instead starts a Qt Widgets window. It reads local photos
through the existing size, format and orientation checks. A spawned process
calls `scripts.render_image.run` for stills or `backend.app.pipeline.make_video`
for films. Its one-way pipe reports stages and actual frame counts. A Windows
Job Object ties encoder lifetime to the worker. Each render uses a private
temporary directory; cancelling stops the process and removes its workspace.
Unexpected power loss may leave an `ascii-eyes-*` directory in `%TEMP%`.
Save As uses exclusive file creation. Normal close discards unsaved previews.

The model, OpenCV cascades, fonts, image libraries, Qt playback plugin,
Python runtime and FFmpeg tools travel with the executable. PyInstaller
uses a directory bundle so DLLs can be replaced and startup does not
extract a second install tree. Inno Setup creates one per-user installer.
WebEngine is a build dependency because that wheel owns the PySide6
package bootstrap in this release. The application does not import or
ship a browser engine.

The desktop environment pins MediaPipe 0.10.33 separately because newer
Windows packages include a usage-metrics uploader. The model hash, five
shots, timing, partial blink and glyph algorithm are shared. Different
inference runtimes may return slightly different coordinates. Do not
assume byte-identical results across computers. The desktop app includes
no private reference files. Audio is optional: the selected recording
is decoded locally to a 15-second stereo WAV, then muxed once as AAC.
Only the fingerprinted recording has its measured 72 ms lead trimmed.
The default file is user-supplied, outside the installation directory.
`%LOCALAPPDATA%\ASCII EYES\studio.ini` holds the format, bundled or
system typeface choice and column count. No photos, custom file paths,
email addresses or usage history are stored in preferences.

The build copies the approved five guide images, emblem and About
illustration, and extracts the website's static captions, prompt and story
into `website.json`. It needs neither Node nor a running website. The
installer audit checks each packaged picture against the original.

## Build on Windows x64

Use a clean checkout with 64-bit CPython 3.15, its `py` launcher, PowerShell
7 and [Inno Setup 7.1.1 x64](https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1).
Verify the compiler installer signature and SHA-256
`8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0`.
Run from the repository root:

```powershell
.\desktop\build.ps1 -Compiler 'C:\path\to\ISCC.exe' -Environment runtime\desktop-clean
.\runtime\desktop-clean\Scripts\python -m desktop.smoke
```

Use a fresh environment path for release builds. The build downloads
pinned wheels, verifies the model, font, licence and media-tool hashes,
and checks native imports before packaging. It can reuse matching files
in `runtime`. The smoke test requires `runtime/ffmpeg.exe`,
`runtime/ffprobe.exe` and `runtime/models/face_landmarker.task` for the
source renderer. Copy them from `runtime/desktop-assets/runtime/` if absent.
It automates the UI with local dialog selections and a real render.

`desktop/__init__.py` supplies the product version. Update the notes with
each release. `runtime/release/` contains the installer, SHA-256 sidecar
and release notes. The process is repeatable; compiler timestamps can
change the hash. Only use artifacts from a successful build.

For missing libraries inspect `runtime/desktop-build/ASCII-EYES/warn-ASCII-EYES.txt`,
`desktop/audit.py` and the installed `_internal` directory. Use the bundled
`_internal\runtime\ffmpeg.exe -version` and `-encoders` to diagnose codecs.
For installation diagnostics add `/LOG="C:\path\to\install.log"` to Setup.
Keep logs private. Never disable Defender. Investigate detections before
distribution and submit suspected false positives to the security vendor.

## Publication gates

Before uploading any installer, verify on fresh Windows 10 and 11 x64
machines without build tools, disconnected from the internet. Exercise
Start, shortcuts, image selection, a still, a film with and without audio,
progress, cancellation, playback, saving, restart and removal. Verify that
originals and exports survive. Check the final signed or unsigned file
against its checksum. Signing changes the file; regenerate the checksum.

Review the exact third-party binaries and model redistribution terms,
including Microsoft runtime files and Qt Multimedia's codec libraries.
Provide the complete corresponding source and build material required
for the exact FFmpeg GPL build, including its libraries, and LGPL components
alongside the release. Upstream project links alone do not fulfil this
obligation. Keep the release private until these checks are complete.
Never commit build output, private media or signing credentials.
