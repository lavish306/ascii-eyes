# ASCII EYES for Windows 1.0.0 — release candidate

For Windows 10 (1809 or newer) and Windows 11 on x64. Use a standard
Windows installation with media support. No account, browser, Python,
FFmpeg installation or internet connection is required to render.

1. Download `ASCII-EYES-Setup.exe` and its `.sha256` file. Check the
   installer with `Get-FileHash .\ASCII-EYES-Setup.exe -Algorithm SHA256`
   in PowerShell. Stop if it differs or Windows reports a threat.
2. Open the installer. Choose whether to create a desktop shortcut.
3. Launch **ASCII EYES** from Start. Choose a clear photograph with both
   eyes visible. Select a still image or a 15-second film. For a film,
   optionally choose a local recording you have permission to use.
4. Choose **Create**, then **Save as** to keep the finished PNG or MP4.
   Save before replacing the photograph, rendering again or closing.
   Existing files are never replaced. Rendering speed depends on your PC.

Uninstall from Settings → Apps → ASCII EYES. Save your work in your
personal folders, outside the installation directory.

This build is unsigned. The private music and reference film are excluded.
Consolas Bold is used when available; the bundled IBM Plex Mono Bold
fallback changes the appearance of individual characters.
