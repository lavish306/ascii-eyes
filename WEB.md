# ASCII EYES web studio

These instructions are for running the web version on your computer.
For the Windows app, see the [main README](README.md).

![ASCII EYES studio and interactive character portrait](docs/studio.webp)

## Make a portrait

Drop a JPEG, PNG or WebP into Studio. Check that both eyes are in focus.
Your photo stays in the browser until you press **Create Video**.

You can reload the same tab to check progress. Play or download the MP4
before clicking **Create Another**, which deletes the previous result.
Videos expire after 30 minutes by default.

## Run locally

I used Windows x64, Python 3.15, Node.js 26 with npm, Consolas Bold and
FFmpeg 9.1 with `libx264` and AAC. Put `ffmpeg` and `ffprobe` on `PATH`
or copy both executables into `runtime/`. Run this in PowerShell:

```powershell
git clone https://github.com/lavish306/ascii-eyes.git
cd ascii-eyes
python -m venv .venv
.\.venv\Scripts\python -m pip install --only-binary=:all: -r backend/requirements.txt
New-Item -Force -ItemType Directory runtime/models
curl.exe -fsSL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o runtime/models/face_landmarker.task
Get-FileHash runtime/models/face_landmarker.task
npm --prefix frontend ci
npm --prefix frontend run build
```

The model SHA-256 must be
`64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`.
Detection checks it before opening the model.

Start the API after the build finishes. Restart it after each rebuild so
the Content Security Policy matches the files it serves. I don't include
music in the repository, so turn audio off in both terminals.

```powershell
$env:EYES_ENV='development'
$env:EYES_AUDIO='off'
.\.venv\Scripts\python -m uvicorn backend.app.api:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log --limit-concurrency 24
```

In a second PowerShell window in the same directory:

```powershell
$env:EYES_ENV='development'
$env:EYES_AUDIO='off'
.\.venv\Scripts\python -m backend.app.worker
```

Open [127.0.0.1:8000](http://127.0.0.1:8000). To try the renderer without
the web server, use the included front-facing example and an unused filename:

```powershell
.\.venv\Scripts\python -m scripts.render_video frontend/public/guide-0.jpg runtime/example.mp4 --silent
```

## How it works

Next.js draws the demo on Canvas. FastAPI checks the upload and queues it
in SQLite. A Python worker uses MediaPipe and OpenCV to find the eyes.
It picks characters by matching their ink coverage and stroke direction
to the light and edges in each frame.

The portrait forms over six seconds. Five shots follow over nine seconds.
FFmpeg joins both parts and adds music if enabled. The worker checks timing
and decodes the result before making it available.

The MP4 has 450 frames at 1920 × 1080, 30 fps, H.264 yuv420p.
Audio is optional: stereo AAC at 44.1 kHz.

## Limits and privacy

- Use a still image up to 20 MiB and 16 megapixels, with each side between
  48 and 8192 pixels. Avoid heavy shadows, steep angles and cropped brows.
- Development and test runs have no generation quota. Production allows
  three accepted jobs per IP in any 15 minutes. People on the same network
  may share this limit. See [how the queue works](DEPLOYMENT.md#limits-and-operations).
- The server deletes uploads after decoding or during cleanup. It stores
  results temporarily. Keep signed links private until they expire.
  The studio doesn't publish photos, identify people or train on uploads.

## Configuration and hosting

[`.env.example`](.env.example) lists the settings. Set backend values in
the process environment. Python doesn't read this file automatically.
`NEXT_PUBLIC_*` values are visible to visitors and fixed at build time.
Never put secrets there.

The [deployment guide](DEPLOYMENT.md) covers HTTPS, storage, email and music.

## Tests

With the model installed and the web studio running:

```powershell
.\.venv\Scripts\python -m pytest -q -rs
npm --prefix frontend test
```

Playwright uses installed Chrome. Some tests skip when private files are missing.

- `REFERENCE_MP4` selects the authorised source video for audio extraction tests.
- Set `EYES_QA_MOVIE` to the absolute path of the reference export to test
  browser playback and compare the downloaded bytes.
- `python -m scripts.check_continuity <movie.mp4>` needs the private audio
  master and `runtime/private-reference/refined.mp4`.
- See the [HTTPS quota test](DEPLOYMENT.md#test-the-production-limit) and
  [photo evaluation guide](GENERALISATION.md) for the other checks.

## Licence

Original code: [MIT](LICENSE), Lavish Sharma. [Artwork, fonts and
third-party materials](ASSETS.md) have separate terms. Private source
media and the soundtrack are not part of this repository.
