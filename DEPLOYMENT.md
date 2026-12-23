# Running the hosted studio

Use one always-on host with local persistent storage, one API process and
one worker. The API serves the Next.js static export. A reverse proxy such
as Caddy terminates HTTPS. A static-only host cannot run the renderer.

## Sizing

Start evaluation on a Windows host with two sustained CPU cores, 4 GiB
RAM plus OS headroom (8 GiB preferred), Consolas Bold and at least 1 GiB
of private spool space in addition to the software. Local renders took
roughly 94–235 seconds. The renderer process tree reached about 583 MiB
and temporary job paths about 63 MiB. These figures depend on image
complexity and CPU contention. Repeat the benchmark on the chosen machine.
No provider or price has been selected. Running on existing hardware
adds no hosting subscription; reliable cloud hosting under ₹200/month
has not been established.

## Build and start

1. Follow the [installation steps](README.md#run-locally). Use a dedicated
   service identity. Restrict access to the spool and secrets. Use a disk
   that supports SQLite locking and hard links. Keep development and
   production storage separate and outside web roots and backups.
2. Set `NEXT_PUBLIC_SITE_URL` to the exact public HTTPS origin. Leave
   `NEXT_PUBLIC_API` unset for same-origin requests. The GitHub link
   defaults to this repository; forks can set `NEXT_PUBLIC_REPO`.
   Build with `npm --prefix frontend run build`. Inspect the canonicals,
   social image and API URLs. No production page should point to localhost.
3. For both backend services set `EYES_ENV=production`, `EYES_ORIGIN` to
   the same HTTPS origin without a path, `EYES_STORAGE` to the private
   directory and `EYES_SECRET` to a stable random secret of at least 32
   bytes. Generate it in a secret manager. Rotation invalidates links and
   changes rate-limit buckets. Configure audio separately below.
4. Start the commands below as supervised services from the project root.
   Complete each static build before restarting the API. Drain outstanding
   jobs before maintenance. Do not run a second worker or use multiple
   hosts against this SQLite spool.

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1 --no-access-log --limit-concurrency 24
.\.venv\Scripts\python -m backend.app.worker
```

5. Set `EYES_HOST` to the DNS name in Caddy's environment and use
   [`deploy/Caddyfile`](deploy/Caddyfile). Expose only HTTP/HTTPS, redirect
   HTTP and keep the API port private. Trust forwarding headers only from
   the loopback proxy. Ensure the proxy replaces untrusted forwarding
   headers. Do not log signed URLs, authorization headers, bodies or email.
   Disable caching for `/api/`. Add edge bandwidth and slow-client limits.

## Limits and operations

The server's `EYES_ENV` decides the generation policy. `development` and
`test` have unlimited generations, including when obsolete `EYES_COOLDOWN`
or `EYES_HOURLY` values are present. Only `production` enforces the rolling
three-per-900-second window. SQLite serializes admission and stores the job
ID, timestamp and keyed IP digest. Changing browser tokens or Host headers
doesn't reset it. Request floods have separate production ceilings of 180
API requests and 20 upload attempts per IP per minute. Two body readers
and one active renderer bound resource use. A full queue returns 503.

Defaults: `EYES_CAPACITY=4`, `EYES_TIMEOUT=420` seconds per render,
`EYES_TTL=1800` seconds after completion, `EYES_QUOTA_MB=1024` and
`EYES_RAM_MB=1200`. Signed URLs last at most 300 seconds. Job cleanup runs
while the services are up. Monitor worker health, timeouts, queue length,
disk and RAM. Use OS resource limits as well as the sampled watchdog.

For a local production-policy check run an **isolated** API with a fresh
storage directory, production settings above, `EYES_AUDIO=off`,
`EYES_ORIGIN=https://127.0.0.1:8020`, no worker and Uvicorn options
`--port 8020 --no-proxy-headers --ssl-keyfile <test-key> --ssl-certfile <test-cert>`.
Set `TEST_LOCAL_COOLDOWN=1` for Playwright. The test accepts a local
self-signed certificate only in this dedicated context. Stop the test API
afterward. This does not change the development server on port 8000.

## Optional email and music

For feedback, set only in the API environment: `EYES_FEEDBACK_TO`,
`EYES_SMTP_HOST`, `EYES_SMTP_FROM`, `EYES_SMTP_USER`, `EYES_SMTP_PASSWORD`
and optionally `EYES_SMTP_PORT` (implicit TLS, default 465). Use a verified
sender and a provider-specific credential. The visitor's optional email is
used only as Reply-To. The form accepts 3,000 characters and limits attempts
to three per IP per 15 minutes and 40 total per hour. Test inbox receipt,
reply handling and failure responses before launch. The provider and
destination mailbox apply their own retention policies.

Keep `EYES_AUDIO=off` unless permitted. For an authorised track set
`EYES_TRACK` to a private local file with at least 15 seconds of stereo
44.1 kHz audio. Set `NEXT_PUBLIC_TRACK` and `NEXT_PUBLIC_CREDITS` before
building. Production additionally requires `EYES_AUDIO=on` and
`EYES_AUDIO_RIGHTS=confirmed` on both processes. The private reference
master is fingerprinted and its 72 ms quiet lead is trimmed; replacements
begin at their own timestamp zero.

## Launch checks

From a new browser session outside the host, test upload through download,
invalid files, cancellation, refresh, cross-user isolation and expiry.
Verify the fourth admission is denied and the oldest slot reopens on time.
Check `/`, `/about/`, `/guide/`, public `/portrait-v1.jpg` (1200 × 630),
the favicon and preview metadata. Version the image URL and request a
fresh social scrape after changes. Test on physical phones and with a
screen reader. Confirm no private directories are served.
