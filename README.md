# ASCII EYES

Turn your photographs into ASCII art and cinematic videos.

**Want to try it?**

**[Download ASCII EYES V1.1 for Windows](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/ASCII-EYES-Setup.exe)**

## How to install

1. Use the link above to download `ASCII-EYES-Setup.exe` directly from GitHub.
2. Open the downloaded file.
3. Follow the installation steps.
4. Open **ASCII EYES** from the Start menu.
5. Choose a photograph, pick a video or still image, then click **Create**.

Python and FFmpeg come with the app. You don't need to install them separately.

The app is for **64-bit Windows 10 and 11** with media support. I've tested it on Windows 10.
The installer is unsigned, so Windows may show a warning.

## What does it do?

I wanted to see how much of an expression I could draw with the characters
on a keyboard. Start with a photo where both eyes are in focus.

![Studio with the photo picker and an eye drawn in characters](docs/windows-studio.webp)

Drop in a JPG, PNG or WebP. If you're unsure which photo to use, the
Photo Guide shows how lighting and camera angle affect the result.

![Photo Guide comparing two clear photos with a side view](docs/windows-guide.webp)

Save a still as a PNG, or watch the characters form a portrait in a
15-second video. You can add your own music or keep it silent.
Use **Save MP4 as…** to keep the video.

![Finished video paused at eight seconds in Studio](docs/windows-preview.webp)

## Privacy

The Windows app processes your photos and music on your computer.
It works offline. There's no account or limit on how many portraits you can make.

## Project status

I've released [ASCII EYES Desktop V1.1](https://github.com/lavish306/ascii-eyes/releases/tag/v1.1.0)
as a public pre-release. I added the Photo Guide, playback controls and saved preferences.
Here's [what I've tested](desktop/TEST-REPORT.md).

## For developers

To build the Windows app, follow the [desktop build instructions](desktop/README.md#build-on-windows-x64).
The [web studio](WEB.md) has its own setup guide.

## Licence

The original code is under the [MIT licence](LICENSE).
See [artwork and music](ASSETS.md) and [third-party notices](desktop/NOTICES.md)
for the other licences.
