# ASCII EYES for Windows 1.1.0 — release candidate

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

### New in 1.1

Studio, Photo Guide and About share one window. The Photo Guide includes
the five original examples and a prompt you can copy. Switching pages keeps
your photograph and result. Video playback pauses when you leave Studio.
Play, pause, seek and replay from the preview. Use Ctrl+O to open a photo,
Ctrl+1 for a film, Ctrl+2 for a still, Ctrl+Enter to create, Esc to cancel
and Ctrl+S to save.

If you have permission to use the original Ruposh recording, place the
verified project recording at `%LOCALAPPDATA%\ASCII EYES\Ruposh.m4a`
before launching. Only the exact recording is recognised automatically.
Choose **Replace** to change it, **Remove** for silence or **Use Ruposh**
to restore it. Other recordings can be selected manually. A selection
lasts for this session. Without the verified recording the app starts silent.
Your last format, built-in typeface and column count are remembered locally.

This build is unsigned. The private music and reference film are excluded.
Consolas Bold is used when available; the bundled IBM Plex Mono Bold
fallback changes the appearance of individual characters.
