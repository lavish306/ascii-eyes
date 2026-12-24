# ASCII EYES 1.0.0 Windows release candidate

Tested 23–24 December 2026 on Windows 10 Pro x64, build 19045.
The host already contained development tools. The build used a fresh
Python 3.15 virtual environment, PyInstaller 6.22.3, PySide6 6.12.1
and Inno Setup 7.1.1. The installed application ran with only the
Windows and System32 directories on its initial PATH.

**Installer:** `ASCII-EYES-Setup.exe`, 195,726,827 bytes.
Verified SHA-256:
`fc616eb9f56faaefa93939e73fc38be9fc7fd54cdb9f44fe658a6c39f8d45a9b`.
The installer is unsigned. Windows Defender's local custom scan reported
no threats. This is not a guarantee about other scanners or SmartScreen.

## Passed

- Pinned dependency installation, package consistency, four desktop
  checks, native import audit and SHA-256 sidecar comparison.
- Silent per-user installation with optional desktop shortcut enabled.
  All 1,149 installed payload files matched the build. The final installer
  excludes Matplotlib sample datasets and documentation examples.
- Launch via Start Menu shortcut, native file picker, eye detection on
  the private reference, 1920 × 1080 PNG creation, 15-second silent MP4,
  playback through 0:15, pause/resume, Save As to selected paths and
  restart via desktop shortcut. Windows UI Automation operated the controls.
- FFprobe and full decode verified 450 frames, 30 fps, H.264 yuv420p.
  All 450 decoded frames matched the verified assembled export exactly,
  including the 270 previously approved frames. Consolas Bold was available.
  Original private video and soundtrack hashes remained unchanged.
- Uninstall exited successfully. Application, shortcuts and uninstall
  registration were removed. The original and both saved outputs retained
  their hashes. The test installation was left uninstalled.
- The same frozen binaries before excluding the sample files also passed
  cancellation at frame 95, encoder termination, temporary cleanup and a
  15-second video with a local synthetic tone. One AAC stream started at
  zero, had signal in every second and accompanied 450 matching frames.
- Source smoke test: IBM Plex Mono still, cancellation, silent render,
  playback controls, byte comparison on export and full decode.
- Web regression: 85 Python tests passed, one independent consented
  full-face fixture unavailable. All 23 Playwright tests passed in two
  groups, including the isolated HTTPS quota test. The running web API
  predated the desktop changes; the renderer and Python tests ran from
  the current source.

## Issues found and corrected

Early builds encountered a Qt method collision, a missing Qt bootstrap,
Windows pipe closure after the worker finished, and missing OpenCV cascade
files. Integration checks also caught unneeded cross-platform audio files.
MediaPipe 0.10.32 changed landmark measurements, so it was rejected.
The 0.10.33 Windows build matched the web detector's landmarks on the
three comparison photos. The package check rejects known uploader markers
and common networking imports in its detector DLL.

## Unverified and publication blockers

No fresh Windows VM or Sandbox was available. Windows 11, machines without
developer software, a physically disconnected network, non-ASCII profile
paths, the interactive installer wizard and SmartScreen remain unverified.
No TCP/UDP connections were observed in process snapshots; these snapshots
do not establish network isolation. The installed test used a local tone,
without a subjective listening review. Complete third-party source and
redistribution checks in the [build guide](README.md) before publication.
No installer was uploaded to GitHub Releases.
