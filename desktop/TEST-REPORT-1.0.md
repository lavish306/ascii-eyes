# Windows test results: ASCII EYES Desktop V1.0

These results are for 1.0.0. See the [V1.1 report](TEST-REPORT.md) for
the current release.

I tested on Windows 10 Pro x64, build 19045, on 23–24 December 2026.
I used a fresh Python 3.15 environment, PyInstaller 6.22.3, PySide6 6.12.1
and Inno Setup 7.1.1.

The unsigned `ASCII-EYES-Setup.exe` was 195,726,827 bytes. Defender found
no threats in a local scan. The installer matched its SHA-256 file:
`fc616eb9f56faaefa93939e73fc38be9fc7fd54cdb9f44fe658a6c39f8d45a9b`.

## Installation and export

- Dependency checks, four desktop tests and the native import audit passed.
  All 1,149 files matched after a silent install for the current user.
- With only Windows and System32 on `PATH`, Windows UI Automation opened
  the app from Start, selected a photo, saved a 1920 × 1080 PNG and a
  silent 15-second MP4, paused and resumed playback, and restarted the
  app from the desktop shortcut.
- FFprobe and a full decode confirmed H.264 yuv420p at 30 fps. All 450
  frames matched the reference export, including the original 270 frames.
  The test used Consolas Bold. The private video and audio hashes didn't change.
- Uninstall removed the app, shortcuts and registration. The original photo
  and both exports kept their hashes.

## Other checks

Before I excluded Matplotlib samples, I tested the same binaries with a
local tone. The AAC track started at zero and had audio every second.
All 450 frames matched. Cancelling at frame 95 stopped the encoder and
cleared the temporary files.

The source smoke test covered an IBM Plex Mono still, cancellation,
silent video, playback, byte-for-byte export comparison and decoding.
MediaPipe 0.10.33 matched the web detector's landmarks on three photos.
Version 0.10.32 gave different coordinates.

The Python suite passed 85 tests and skipped one that needed a separate
consented full-face photo. All 23 Playwright tests passed, including the
HTTPS quota test. The running web API predated the desktop changes.

I used a development PC. This run didn't cover a clean offline install,
Windows 11, non-ASCII profile paths, the installer wizard, SmartScreen or
speaker output. Process snapshots showed no TCP or UDP connections, but
they couldn't rule out activity between checks.
