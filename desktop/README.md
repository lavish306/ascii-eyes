# Building the Windows app

[Windows guide](RELEASE.md) · [V1.1 test results](TEST-REPORT.md) · [Third-party notices](NOTICES.md)

## How it works

I built the desktop app with Qt Widgets. It uses the [web studio's renderer](../WEB.md#how-it-works)
directly. You don't need Node.js, a server or a database.

`desktop.launch` opens the window. After checking the photo's size, format
and orientation, the app starts a worker for each render. It calls
`scripts.render_image.run` for stills or `backend.app.pipeline.make_video`
for videos. The worker sends the current stage and frame count over a pipe.

A Windows Job Object stops the encoder with the worker. Cancelling clears
the temporary folder. A power loss can leave `ascii-eyes-*` folders in
`%TEMP%`. Save As creates a new file. Closing the app discards unsaved previews.

The app saves the format, built-in font choice and column count in
`%LOCALAPPDATA%\ASCII EYES\studio.ini`. It doesn't save photos or custom file paths there.
It converts local music to a 15-second stereo WAV, then encodes it once as
AAC. Only the verified Ruposh recording gets its 72 ms quiet start trimmed.

## Build on Windows x64

Use a clean checkout, 64-bit CPython 3.15 with the `py` launcher, PowerShell 7
and [Inno Setup 7.1.1 x64](https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1).
Check the compiler installer's signature and SHA-256:
`8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0`.

Run these commands from the repository root. Use a fresh environment for
each release. Before the second command, check that `runtime/ffmpeg.exe`,
`runtime/ffprobe.exe` and `runtime/models/face_landmarker.task` exist.
Copy missing files from `runtime/desktop-assets/runtime/`, keeping the same paths.

```powershell
.\desktop\build.ps1 -Compiler 'C:\path\to\ISCC.exe' -Environment runtime\desktop-clean
.\runtime\desktop-clean\Scripts\python -m desktop.smoke
```

The [build script](build.ps1) installs pinned packages, checks native imports
and verifies the model, fonts, licences and media tools by hash. It reuses
matching files in `runtime/`. The smoke test uses the UI to render a real photo.

PyInstaller keeps the DLLs replaceable in a directory bundle. Inno Setup
packages it for the current user. A successful build puts the installer,
checksum and release notes in `runtime/release/`. The version comes from
[`desktop/__init__.py`](__init__.py).

### Dependencies

- I pinned MediaPipe 0.10.33 because newer Windows packages include a
  usage-metrics uploader. Check landmark positions before changing versions.
- The WebEngine wheel supplies part of the PySide6 startup code at build time.
  The app doesn't ship a browser engine.
- The build bundles Python, the model, OpenCV cascades, fonts, image and
  playback libraries and FFmpeg. It copies the five guide photos, emblem and
  About illustration, and reads the web copy into `website.json`.
  The [audit](audit.py) compares the images with the originals.

## Troubleshooting

For missing libraries, check `runtime/desktop-build/ASCII-EYES/warn-ASCII-EYES.txt`,
`desktop/audit.py` and the installed `_internal` folder. Check codecs with
`_internal\runtime\ffmpeg.exe -version` and `-encoders`.

For an install log, pass `/LOG="C:\path\to\install.log"` to Setup. Keep logs
private. Never disable Defender. Investigate detections before distributing
a build and report suspected false positives to the security vendor.

## Release checklist

1. Test offline on clean Windows 10 and 11 x64 machines without build tools.
   Check installation, shortcuts, photo selection, stills, videos with and
   without audio, progress, cancellation, playback, saving and restart.
   Uninstall and check that originals and exports are intact.
2. Review redistribution rights for the exact model and binaries, including
   Microsoft runtimes and Qt Multimedia codecs. Include the complete
   corresponding source and build materials for FFmpeg, its linked libraries
   and the LGPL components. Links to project homepages alone aren't enough.
3. Update the release notes. Verify the final installer against its checksum.
   Build timestamps can change the hash. Regenerate it after signing.

Keep new builds private until the checks pass. Never commit build output,
private media or signing credentials.
