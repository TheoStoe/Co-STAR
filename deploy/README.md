# co-star.tech deployment

The webpage and backend share `https://co-star.tech` on `2.31.149.178`.
`https://www.co-star.tech` also works. No extra DNS record or API subdomain is required.

- `/`: static Vite webpage, including `/images/` and hashed `/assets/`.
- `/v1/`, `/health`, `/static/`, `/docs`, `/redoc`, `/openapi.json`: FastAPI.
- `wss://co-star.tech/v1/sessions/{id}/ws`: the app's live session WebSocket.
- Backend listens on localhost port 8100; only SSH, HTTP and HTTPS are exposed by UFW.

## Server paths and services

- `/opt/costar/current`: symlink to the active release under `/opt/costar/releases/`.
- `/opt/costar/venv`: Python environment. `backend-requirements.lock` records deployed versions.
- `/etc/costar/backend.env`: provider keys, mode 0640, owned by root:costar. No secrets are in Git or frontend assets.
- `/var/lib/costar/costar.db`: persistent SQLite database, independent of releases.
- `/var/lib/costar/audio_cache` and `/var/lib/costar/logs`: writable backend data.
- `costar-backend.service`: unprivileged `costar` user, restart on failure, starts at boot. One worker is intentional: session rooms live in memory.
- `/etc/nginx/sites-available/co-star`: installed configuration, including Certbot's TLS additions.

## Add missing provider keys

```sh
ssh root@2.31.149.178
nano /etc/costar/backend.env
systemctl restart costar-backend
systemctl is-active costar-backend
curl -fsS https://co-star.tech/health
```

All four provider keys are configured in the server-only environment file. Update `DEEPGRAM_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or the optional `CEREBRAS_API_KEY` there when rotating credentials. Keep keys off chat and command arguments.

Logs: `journalctl -u costar-backend -n 100 --no-pager`.

## HTTPS

Let's Encrypt covers `co-star.tech` and `www.co-star.tech`; HTTP redirects to HTTPS.
Certificate: `/etc/letsencrypt/live/co-star.tech/fullchain.pem`.
`certbot.timer` runs automatic renewal. Renewal was successfully tested using:

```sh
certbot renew --dry-run --no-random-sleep-on-renew
```

`co-star.nginx.conf` is the initial HTTP configuration. Certbot adds the live TLS configuration; do not overwrite that configuration on routine releases. Initial issuance used `certbot --nginx --redirect` for both domains. The ACME account has no contact email configured.

## Future releases

From a clean committed checkout with webpage dependencies installed:

```sh
./deploy/deploy.sh
```

This builds the webpage, copies tracked backend source, the Swift test fixture and rubric audit workbook, runs backend tests on the staged release, then switches the release symlink, restarts the service, and rolls back the symlink if backend health fails. Credentials, database, certificates, and data directories are preserved. Existing live sessions end on service restart. The script intentionally does not update dependencies or database schemas. Install changed dependencies separately after reviewing compatibility; the lock file captures the initial installed environment.

For a fresh VM, install nginx, python3-venv, certbot, python3-certbot-nginx and rsync. Create the `costar` service user and server directories, install the service and HTTP config from this folder, create the restricted environment file, install locked dependencies into `/opt/costar/venv`, then issue the certificate. Do not copy a developer database or `.env` into a release archive.

## iOS connection

The app defaults to `https://co-star.tech` and derives secure WebSocket and portrait URLs from that base. An explicit or previously remembered override still takes precedence. Use `-backendURL https://co-star.tech` to update an existing installation, or `-backendURL http://localhost:8100` for local development.

## Verified on 28 November 2026

- All 61 backend tests passed on the Ubuntu VM and all 67 iOS tests passed on the existing iPhone 17 Pro simulator.
- The simulator app loaded overview data and patient portraits from the remote HTTPS backend.
- Live website checks passed at eight widths from 320–1920px, including screenshot tabs/dialog, keyboard navigation, mobile navigation, and image loading. Automated desktop, mobile and dialog accessibility scans found no violations.
- All four provider keys authenticated from the VM. A short live AI session streamed a synthesized doctor's question through STT, the AI patient, and TTS, then completed and returned feedback. This short session exercises the insufficient-conversation feedback path, not a full clinical scoring evaluation.
- Partner session creation and joining worked over HTTPS. Both configured Claude scoring models accepted small real inference requests.
- Certificate renewal dry-run passed; the backend is private on localhost behind nginx, and credentials remain on the VM.

## Shared tester access

`COSTAR_TEST_PASSWORD` is configured only in `/etc/costar/backend.env`. The app requests it on first launch and stores it in device-only Keychain storage, separated by backend URL. Later launches validate saved access automatically. Do not put the actual password in Git, launch arguments, URLs, or the website.

To change the testing password, edit the environment file and restart `costar-backend`. Previously stored passwords will be rejected and testers can enter the replacement. HTTP API and WebSocket access is protected; the landing page, health check, and fictional portrait assets remain public. An empty password blocks API access rather than opening it. Failed authentication is limited to ten attempts per client IP per minute. Configure only one backend worker while the limiter and live rooms are in memory.

For a command-line API request, supply Basic credentials with username `tester` and the shared password, over HTTPS. The non-ASCII password uses UTF-8 before Base64 encoding. `/v1/auth` is the access check. API docs use the same authentication.

Authentication validation: 67 backend tests and 70 iOS unit tests passed. A signed simulator UI check verified the first-launch prompt, incorrect-password message, successful unlock, Keychain persistence, and automatic unlock after terminating and relaunching. Simulator UI builds use normal ad-hoc signing (`CODE_SIGN_IDENTITY=-`); disabling code signing strips the application identifier that simulator Keychain requires.
