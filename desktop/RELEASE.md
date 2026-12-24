# ASCII EYES Desktop V1.1 for Windows

[Download the installer](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/ASCII-EYES-Setup.exe)
for 64-bit Windows 10 (1809 or later) or Windows 11 with media support.
Version 1.1.0 is a public pre-release. It runs offline and includes Python and FFmpeg.

## Check the download

The installer is unsigned. To check it, open PowerShell in your download
folder and run `Get-FileHash .\ASCII-EYES-Setup.exe -Algorithm SHA256`.
Compare the result with the [published SHA-256 checksum](https://github.com/lavish306/ascii-eyes/releases/download/v1.1.0/ASCII-EYES-Setup.exe.sha256).
Stop if they differ or Windows reports a threat.

Open the installer and follow the prompts. The desktop shortcut is optional.
Start **ASCII EYES** from the Start menu.

## Create and save

Choose a photo with both eyes in focus. The **Photo Guide** has five examples
and a prompt you can copy. You can switch pages without losing your photo or
preview. Leaving Studio pauses playback.

- **Moving portrait:** Click **Create video**. Play, pause, seek or replay the
  15-second preview, then click **Save MP4 as…**.
- **Still image:** Pick a typeface and column count, click **Create image**,
  then **Save PNG as…**. If Consolas Bold is missing, the app uses IBM Plex Mono Bold.

Choose a new filename outside the install folder. The app won't overwrite
files. Save before you change photos, render again or close the app.
Your format, built-in typeface and column count carry over to the next session.

## Music

No music is bundled. Use **Add soundtrack…** to choose an MP3, M4A, WAV or
FLAC file you have permission to use. It needs at least 15 seconds of audio.
**Replace** changes the track and **Remove** makes the next video silent.
Your choice lasts until you close the app.

If you have permission to use the original Ruposh recording, put it at
`%LOCALAPPDATA%\ASCII EYES\Ruposh.m4a` before opening the app. Only that
exact recording loads automatically. **Use Ruposh** restores it.
Without it, the app starts silent.

## Shortcuts

| Action | Keys |
| --- | --- |
| Open a photo | Ctrl+O |
| Moving portrait / still image | Ctrl+1 / Ctrl+2 |
| Create | Ctrl+Enter |
| Cancel a render | Esc |
| Save | Ctrl+S |

To uninstall, go to **Settings → Apps → ASCII EYES**.
