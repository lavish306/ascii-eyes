# Windows test results: ASCII EYES Desktop V1.1

I tested [V1.1](https://github.com/lavish306/ascii-eyes/releases/tag/v1.1.0)
on Windows 10 Pro x64, build 19045, on 24 December 2026.

Installer: `ASCII-EYES-Setup.exe` (1.1.0, unsigned, 196,913,420 bytes).
The build audit checked 1,158 files. Defender found no threats in a local scan.
The installer matched its published SHA-256:
`e16855ebce1e248ab6156f4124c89d87d040b49e8c542f41462e66691088b2c5`.

## Packaged app

I ran the packaged app with only Windows and System32 on `PATH`.
Windows UI Automation covered navigation, file selection, rendering,
preview, replay and Save As. I also checked replacing the music with a WAV,
removing it and restoring a verified local copy of Ruposh.

The five guide photos, logo and About illustration matched the website files
byte for byte. The guide uses the same captions and prompt. The installer
contains no private photos, music or videos.

## Video and audio

I used FFprobe and decoded the full video. Both streams started at zero
and lasted 15 seconds.

- Video: 1920 × 1080, 30 fps, H.264 yuv420p. All 450 frames matched the
  reference export, including the 270 frames in the nine-second sequence.
- Audio: stereo AAC at 44.1 kHz. The lowest correlation with the aligned
  reference was 0.99335 across 150 consecutive 100 ms samples.

The original video and audio hashes stayed the same.

## Automated tests

The [desktop smoke test](smoke.py) covered:

- Startup, navigation, guide labels, photo proportions and previews at
  800 × 480, 1180 × 700 and 1440 × 850.
- File selection, simulated drag and drop, IBM Plex Mono stills, PNG and MP4
  export, overwrite protection, cancellation and temporary file cleanup.
- Soundtrack selection across photos, rejection of a mismatched default
  recording, decoded audio buffers, pause, resume, seek and replay.

I also checked that the format, font and column count survived a restart
in a separate process.

Four desktop checks and 23 Playwright tests passed, including the production
quota test. The Python suite passed 85 tests and skipped one because it
needed a separate full-face photo with consent.

These automated checks covered the packaged app and source. They didn't test
the V1.1 upgrade or uninstall process, Windows 11, a clean offline PC,
SmartScreen or speaker output. See the [V1.0 report](TEST-REPORT-1.0.md)
for the earlier installer tests.
