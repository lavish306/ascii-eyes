# ASCII EYES Desktop 1.1.0 — Windows test report

24 December 2026 · Windows 10 Pro x64, build 19045

**Local release candidate:** `ASCII-EYES-Setup.exe` (196,913,420 bytes)

SHA-256: `e16855ebce1e248ab6156f4124c89d87d040b49e8c542f41462e66691088b2c5`

## Verified

- The PyInstaller and Inno Setup build completed with 1,158 payload files.
  The SHA-256 sidecar matched the installer. A local Windows Defender
  custom scan reported no threats. The build is unsigned.
- The packaged executable launched directly from the build directory
  with only Windows and System32 on its initial PATH. Windows UI Automation
  exercised navigation, the native file dialogs, a real render, preview,
  replay, Save As, replacing the track with a local WAV, removing it and
  restoring Ruposh. The user's open V1.0 installation was left untouched.
- Five packaged JPEGs, the logo and About illustration matched the website
  files byte for byte. The guide reads the original captions and prompt.
  The package contains no private audio, video or personal photos.
- The default soundtrack was a separate, fingerprint-verified local copy.
  FFprobe and full decode verified one 1920 × 1080, 30 fps H.264 yuv420p
  video and one stereo 44.1 kHz AAC stream. Both began at zero and lasted
  15 seconds. All 450 frames matched the verified assembled export, including
  all 270 frames of the approved nine-second sequence. Minimum aligned audio
  correlation across 150 consecutive 100 ms windows was 0.99335.
  The original reference video and master hashes remained unchanged.
- The native source smoke test checked startup, page switching, guide
  labels, image proportions and classifications, preview sizes at 800 × 480,
  1180 × 700 and 1440 × 850, file selection, simulated Qt drag-and-drop,
  still generation with IBM Plex Mono, PNG and MP4 export, existing-file
  protection, worker cancellation and cleanup. It verified session track
  persistence, rejection of an incorrectly named default, actual Qt audio
  buffers, pause, resume, seek, replay, and preference recovery in a new
  window. A separate pair of Python processes also saved and reloaded
  the format, font and column count. Audio output was checked programmatically.
- Desktop checks: 4 passed. Python regression suite: 85 passed, 1 skipped
  because an independent consented full-face fixture was absent. Playwright:
  23 passed including the production quota test. No web code changed.

## Corrections during testing

The first guide layout allocated zero height to the photos. The corrected
layout was inspected and image geometry is now asserted. A cancellation
test found that Windows could retain an encoder handle briefly; cleanup
now retries in the background. The final test passed. The inventory audit
also caught an upstream Matplotlib sample photo. Example data is now
excluded before the audit.

## Not verified

V1.1 installation, upgrade, shortcuts and uninstall were not run on this
host because V1.0 was open. [V1.0 results](TEST-REPORT-1.0.md) are separate.
No clean machine, disconnected-network test, Windows 11 run, subjective
speaker review or SmartScreen check was available.
Public distribution remains on hold pending the licensing and clean-machine
checks in the [build guide](README.md). Nothing was published.
