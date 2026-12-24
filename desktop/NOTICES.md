# ASCII EYES for Windows

Original code © 2026 Lavish Sharma, MIT. See LICENSE and ASSETS.md.
No soundtrack is included. Choose audio you are allowed to use.

## Qt

The app uses dynamically linked Qt and PySide6 6.12.1 and Shiboken
under LGPLv3. You may replace those shared libraries with compatible builds,
modify them and reverse engineer the application to debug those modifications.

[Qt source](https://download.qt.io/archive/qt/6.12/6.12.1/submodules/) ·
[PySide source](https://download.qt.io/official_releases/QtForPython/pyside6/)

Qt Multimedia uses its own playback libraries. The installer includes
notices and licence texts in `licenses` and `_internal/licenses`.

## FFmpeg

FFmpeg and FFprobe are separate, unmodified command-line programs from
Gyan's Windows essentials build 9.1, configured with --enable-gpl,
--enable-version3 and libx264. They are distributed under GPLv3; run
`ffmpeg -buildconf` to see the complete configuration. FFmpeg is copyright
the FFmpeg developers. See `GPL-3.0.txt`.

I included the [source archive](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/FFmpeg-9.1-Essentials-Sources.zip)
with V1.1. It contains [FFmpeg commit 74e4393595](https://github.com/FFmpeg/FFmpeg/commit/74e4393595),
the linked libraries, licences and build instructions for
[Gyan's 9.1 build](https://github.com/GyanD/codexffmpeg/releases/tag/9.1).
See the [release checklist](README.md#release-checklist) before redistribution.

## Other software and fonts

Python is distributed under the PSF licence. NumPy, Pillow, OpenCV,
Matplotlib, MediaPipe 0.10.33 and their dependencies retain their respective
licences. The Face Landmarker task comes from Google's MediaPipe model
distribution. The application's renderer prefers the installed Windows
Consolas Bold font; it does not redistribute it. IBM Plex Mono Bold,
Manrope and Instrument Serif are included under SIL OFL 1.1.

Packaged with PyInstaller (GPL with bootloader exception) and Inno Setup
by Jordan Russell and Martijn Laan, https://jrsoftware.org/.
