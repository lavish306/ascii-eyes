# ASCII EYES

I wanted to see how much of an expression I could draw with the characters
on a keyboard. ASCII EYES takes one photograph and makes a 15-second film
of the eyes. Look closely and you can see the individual marks that make up
the eyelids, shadows and reflections.

![ASCII EYES studio and interactive character portrait](docs/studio.webp)

## Windows desktop download

The native Windows edition is in release testing. When approved,
[`ASCII-EYES-Setup.exe` will be available on GitHub Releases](https://github.com/lavish306/ascii-eyes/releases).
There is no public installer yet. See the [Windows instructions](desktop/RELEASE.md)
and [desktop build guide](desktop/README.md).

Desktop 1.1 includes Studio, Photo Guide and About. It works on local
files, with no account or generation quota. Save stills as PNG and movies
as MP4. Music is supplied separately. The remaining instructions on
this page cover the web studio.

## Make a portrait

Choose a clear front-facing photograph or a close-up with both eyes in
focus. The Photo Guide has five examples. Drop a JPEG, PNG or WebP into
the studio, check the preview and press **Create Video**. The photograph
stays in the browser until you press that button.

The page shows the processing stage and the number of frames rendered.
You can reload the same tab while the worker runs. When the film is ready,
play it or download the MP4. **Create Another** deletes the previous result.
Results expire after 30 minutes by default.

## Run locally

The tested setup is Windows x64, Python 3.15, Node.js 26 with npm, Consolas
Bold installed, and FFmpeg 9.1 with `libx264` and AAC. Put `ffmpeg` and
`ffprobe` on PATH or their executables in `runtime/`. From PowerShell:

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

Start the API after the build completes. It serves the static frontend and
calculates the Content Security Policy for that build. Restart it after
rebuilding. The public checkout contains no music, so use silent mode in
both terminals.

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

The Next.js frontend draws the interactive demo on Canvas. FastAPI checks
the upload and reserves a job in SQLite. A separate Python worker uses
MediaPipe and OpenCV to locate the eyes and check the eyelid and iris
geometry. It measures each glyph's ink coverage and stroke direction,
then chooses characters for the changing light and contours in each frame.

Six seconds of assembling type lead into five shots over nine seconds.
FFmpeg joins the two independently encoded segments, adds one continuous
soundtrack if enabled, and checks timing and decoding before release.
The result is 450 frames at 1920 × 1080, 30 fps, H.264 yuv420p. Sound is
stereo AAC at 44.1 kHz; silent files contain only video.

## Limits and privacy

- **Local development:** unlimited generations. No creation quota or timer.
  One worker renders at a time. The queue, upload size, memory, time and
  disk limits still protect the machine.
- **Production:** three admissions per source IP in a rolling 15 minutes.
  People on the same network may share that IP. A fourth request receives
  HTTP 429 and a countdown. Rejected uploads take no slot. Queued jobs
  reserve one; failures release it. Cancellation keeps the reservation
  until its original expiry. Retrying the same job with its key is free.
- Still images only: up to 20 MiB, 16 megapixels, 48–8192 pixels per side.
  Hair, heavy shadows, tightly clipped brows or a steep angle can prevent
  reliable movement even when the eyes are visible.
- Inputs are removed after decoding or by cleanup. The service keeps
  temporary results in private storage. Treat signed links as private
  until they expire. There is no gallery, face identification or training.

## Configuration and hosting

[`.env.example`](.env.example) lists the settings. Supply backend values as
process environment variables. Python does not load that file automatically.
`NEXT_PUBLIC_*` values are public and fixed at build time.

Feedback is optional. It appears when server-side SMTP delivery is
configured. Messages go to a fixed inbox without being saved in the job
database. For audio, supply a recording you have permission to use and
configure its title and credits.

See [deployment instructions](DEPLOYMENT.md) for HTTPS, trusted proxy
settings, storage, email, sound and the production checklist. Hosting
requires the API, worker and a shared private disk on one machine.

## Tests

With the model installed and the web studio running:

```powershell
.\.venv\Scripts\python -m pytest -q -rs
npm --prefix frontend test
```

Playwright uses installed Chrome. Some tests require private media and
skip when it is absent. `REFERENCE_MP4` selects the original authorised
audio source for extraction tests. Set `EYES_QA_MOVIE` to an absolute path
to the approved fixture's assembled export for full browser playback and
byte comparison. `python -m scripts.check_continuity <movie.mp4>` also
requires the private master and `runtime/private-reference/refined.mp4`.
The separate HTTPS quota test is described in the deployment guide.

## Licence

Original code: [MIT](LICENSE), Lavish Sharma. [Artwork, fonts and
third-party materials](ASSETS.md) have separate terms. Private source
media and the soundtrack are not part of this repository.
