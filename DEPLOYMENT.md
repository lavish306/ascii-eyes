# Running the hosted studio

Run one API process and one worker on the same machine with persistent
local storage. The API serves the Next.js build. Caddy handles HTTPS.
Static hosting alone can't render videos.

## Sizing

Start with two CPU cores, 4 GiB of RAM plus room for Windows (8 GiB preferred),
Consolas Bold and at least 1 GiB of private job storage beyond the software.
My local renders took 94–235 seconds and used up to about 583 MiB of memory
and 63 MiB of temporary storage. Test with your own photos and hardware.

## Build and start

1. Follow the [local setup](WEB.md#run-locally). Use a dedicated service
   account. Restrict access to secrets and job files. Use a disk that
   supports SQLite locking and hard links. Keep development and production
   data separate, outside web roots and backups.
2. Set `NEXT_PUBLIC_SITE_URL` to the exact public HTTPS origin. Leave
   `NEXT_PUBLIC_API` unset for same-origin requests. The GitHub link
   defaults to this repository; forks can set `NEXT_PUBLIC_REPO`.
   Set any [music credits](#music) before running
   `npm --prefix frontend run build`. Check the canonical URLs, social
   image and API URLs. None should point to localhost.
3. Set these variables for **both** backend services:
   - `EYES_ENV=production`
   - `EYES_ORIGIN`: the same HTTPS origin, without a path.
   - `EYES_STORAGE`: the private job directory.
   - `EYES_SECRET`: a stable random secret of at least 32 bytes. Generate it
     in a secret manager. Changing it invalidates signed links and changes
     the keys used for rate limits.
4. Start the commands below as supervised services from the project root.
   Finish the static build before restarting the API. Let jobs finish
   before maintenance. Never share this SQLite queue across machines or
   run a second worker.

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1 --no-access-log --limit-concurrency 24
.\.venv\Scripts\python -m backend.app.worker
```

## HTTPS and logging

Set `EYES_HOST` to your DNS name in Caddy's environment and use
[`deploy/Caddyfile`](deploy/Caddyfile). Expose only HTTP and HTTPS.
Redirect HTTP to HTTPS and keep the API port private.

Trust forwarding headers only from the loopback proxy. Make sure the proxy
replaces headers supplied by clients. Disable caching for `/api/` and set
bandwidth and slow-client limits at the proxy. Never log signed URLs,
authorization headers, request bodies or email addresses.

## Limits and operations

`EYES_ENV` controls the quota. `development` and `test` allow unlimited
generations. Old `EYES_COOLDOWN` and `EYES_HOURLY` settings have no effect.

In `production`, each IP gets three accepted jobs in a rolling 900-second
window. The fourth request gets HTTP 429 and a countdown. SQLite records
the job ID, time and a keyed hash of the IP. Changing browser tokens or
the Host header doesn't reset the limit.

- Rejected uploads take no slot. Queued jobs reserve one. Failed jobs free it.
- Cancelling keeps the slot until it expires. Retrying with the same job key
  doesn't use another slot.
- Production also limits each IP to 180 API requests and 20 upload attempts
  per minute. The API reads two uploads at a time. One worker renders one job
  at a time. A full queue returns HTTP 503.

| Setting | Default |
| --- | --- |
| `EYES_CAPACITY` | 4 jobs |
| `EYES_TIMEOUT` | 420 seconds per render |
| `EYES_TTL` | 1800 seconds after completion |
| `EYES_QUOTA_MB` | 1024 |
| `EYES_RAM_MB` | 1200 |

Signed links last up to 300 seconds. Cleanup runs while the services are up.
Monitor the worker, timeouts, queue length, disk and memory. Set OS resource
limits too, since the watchdog checks usage at intervals.

## Test the production limit

Run a separate production API with fresh storage and no worker. Set
`EYES_AUDIO=off` and `EYES_ORIGIN=https://127.0.0.1:8020`. Replace the
production port and proxy options with
`--port 8020 --no-proxy-headers --ssl-keyfile <test-key> --ssl-certfile <test-cert>`.

Set `TEST_LOCAL_COOLDOWN=1` for [Playwright](WEB.md#tests). Only this test
accepts a local self-signed certificate. Stop the test API afterwards.
Leave the development server on port 8000.

## Feedback

Set `EYES_FEEDBACK_TO`, `EYES_SMTP_HOST`, `EYES_SMTP_FROM`, `EYES_SMTP_USER`
and `EYES_SMTP_PASSWORD` **only in the API environment**. The form stays
hidden until all five are set. `EYES_SMTP_PORT` defaults to 465 (implicit TLS).
Use a verified sender and a provider-specific credential.

Messages go to a fixed inbox. The job database doesn't store them.
The visitor's optional email goes in Reply-To. Mailbox and provider retention
policies still apply. Test delivery, replies and errors. The form allows
3,000 characters, three attempts per IP per 15 minutes and 40 total per hour.

## Music

Keep `EYES_AUDIO=off` unless you have permission to use and distribute the
recording. Set `EYES_TRACK` to a private file with at least 15 seconds of stereo
44.1 kHz audio. Set `NEXT_PUBLIC_TRACK` and `NEXT_PUBLIC_CREDITS` before
building. Production additionally requires `EYES_AUDIO=on` and
`EYES_AUDIO_RIGHTS=confirmed` on both processes. Tracks supplied through
`EYES_TRACK` start at zero. Only the private reference audio gets its
72 ms quiet start trimmed.

## Launch checks

From another machine, open a fresh browser session. Test upload, download,
invalid files, cancellation, refresh, expiry and isolation between users.
Check that the fourth job is blocked and the oldest slot reopens on time.
Check `/`, `/about/`, `/guide/`, public `/portrait-v1.jpg` (1200 × 630),
the favicon and preview metadata. When the image changes, version its URL
and refresh cached previews. Test on physical phones and with a
screen reader. Confirm no private directories are served.
