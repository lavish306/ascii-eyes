# ASCII EYES

Turn your photographs into ASCII art and cinematic videos.

**[Download ASCII EYES V1.1 for Windows](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/ASCII-EYES-Setup.exe)**

## Watch the Launch Trailer

[![Watch the ASCII EYES V1.1 launch trailer — a photograph turning into ASCII characters](docs/launch-trailer.webp)](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/ASCII-EYES-V1.1-Launch-Trailer.mp4)

I made this [40-second trailer](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/ASCII-EYES-V1.1-Launch-Trailer.mp4) to show how a single photo becomes a moving ASCII portrait.

## How to install

For **64-bit Windows 10 (1809 or later) and Windows 11** with media support.
Python and FFmpeg are included.

1. Download `ASCII-EYES-Setup.exe` using the link above.
2. Open it and follow the installation steps.
3. Open **ASCII EYES** from the Start menu.
4. Choose a photo and select **Moving portrait** or **Still image**.
5. Click **Create video** or **Create image**, then save your work.

The installer is unsigned, so Windows may show a warning.
The [Windows guide](desktop/RELEASE.md) explains how to check the download.

## What does it do?

I wanted to see how much of an expression I could draw with the characters
on a keyboard. Start with a photo where both eyes are in focus.

![Studio with the photo picker and an eye drawn in characters](docs/windows-studio.webp)

Drop in a JPG, PNG or WebP. If you're unsure which photo to use, the
Photo Guide shows how lighting and camera angle affect the result.

![Photo Guide comparing two clear photos with a side view](docs/windows-guide.webp)

Save a still as a PNG, or watch the characters form a portrait in a
15-second video. You can add your own music or keep it silent.

![Finished video paused at eight seconds in Studio](docs/windows-preview.webp)

## Privacy

The Windows app processes your photos and music on your computer.
It works offline. There's no account or limit on how many portraits you can make.

## Project status

[ASCII EYES Desktop V1.1](https://github.com/lavish306/ascii-eyes/releases/tag/v1.1.0)
is available as a public pre-release. I added the Photo Guide, playback controls
and saved preferences. Here's [what I tested on Windows 10](desktop/TEST-REPORT.md).

## For developers

To build the Windows app, follow the [desktop build instructions](desktop/README.md#build-on-windows-x64).
The [web studio](WEB.md) has its own setup guide.

## Licence

The original code is under the [MIT licence](LICENSE).
See [artwork and music](ASSETS.md) and [third-party notices](desktop/NOTICES.md)
for the other licences.
