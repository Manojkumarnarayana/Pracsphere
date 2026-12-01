# Architecture

PracBrowser has **two parts on one backend** (spec 01 section 2a):

| Part | Status | Talks to |
|---|---|---|
| **Desktop browser**: a lightweight desktop browser for government sites, integrated with PracSphere | Planned; built separately; Tauri 2 on the system WebView2 in `desktop/src-tauri`, no business logic (accepted 2026-10-30). Nothing of it exists in this folder | this API as a signed-in person (sessions with `client_kind = desktop`, playbooks, jobs, audit) |
| **Headless job service** (this build, 2026-10-30): unattended read-only portal jobs, the human-step live view, schedules, webhooks, the console UI | First slice built; verified against the local synthetic mock portal only | PracAuth, PracHub, pracAgentChromeEX (playbooks), pracAI (PII reveal), calling apps (webhooks) |

Both parts share the FastAPI backend, its PostgreSQL database and every rule here (sessions only, no stored passwords,
human steps stay human, audit + outbox). The API owns jobs and sessions by user (`owner_user_id`) so the desktop
client can list and act on the same records later.

## Components (headless job service)
- **Vite SPA** (`frontend/`): React 19, Ant Design 6, TanStack Query. Signs in through PracAuth hosted sign-in and
  calls `/api` with a Bearer token. Pages: Dashboard, Jobs, Job detail (checklist), New job / schedule, Sessions,
  Human step (live view), Schedules, Downloads, Audit log, Settings (`mockscreens/` are the design).
- **FastAPI API** (`backend/app`, 127.0.0.1:8380): routers `jobs` (jobs, checklist, live view), `sessions`, `files`,
  `schedules`, `admin` (settings, integrations, playbooks), `platform`. It never launches a browser.
- **Worker** (`python -m app.worker`, 127.0.0.1:8382): one process, `WORKER_SLOTS` threads (default 2, max 4).
  Each slot: claim a job (`FOR UPDATE SKIP LOCKED` + session row lock on PostgreSQL; process lock + conditional
  UPDATE on SQLite) with at most one running or waiting job per session -> launch Playwright Chromium (stock, no
  stealth, no proxy, no UA change) with the session's decrypted `storage_state` -> run the pinned playbook's steps
  with 1-3 s pauses, saving an encrypted screenshot + HTML snapshot per step -> pause at `waiting_for_human` for a
  `human` step, a `human_triggers` match or the portal's login page -> close, re-encrypt the refreshed storage state,
  write result + audit + outbox + webhook row. The main thread runs due schedules, heartbeat recovery (2 min),
  webhook delivery, the PracHub outbox and hourly retention purge.
- **Playwright Chromium**: a third-party engine driven from Python (suite rule 1). Binary chosen by
  `services/browser_engine.py` (D-15); never downloaded by the app.
- **Storage**: PostgreSQL (rows, MultiFernet-encrypted session states) + `STORAGE_DIR` (downloads, screenshots, HTML
  snapshots, each encrypted with STORAGE_KEYS).

## Live view (D-14)
```
Person's browser ──GET /api/jobs/{id}/live/frame (≈1/s)──► API ──X-Worker-Key──► worker 127.0.0.1:8382 /live/{id}/frame
                 ──POST /api/jobs/{id}/live/click|type|key──► API ──► worker /live/{id}/input ──► queue ──► job thread
                                                                                                   page.mouse / page.keyboard
                 ──POST /api/jobs/{id}/live/continue──► API sets jobs.resume_requested_at ──► job thread resumes
```
Frames and typed text exist only in the worker's memory; nothing is written to the DB, disk, logs, audit or outbox
(a count of inputs is kept in `live_views`). Password and one-time-code inputs are masked in every frame
(`page.screenshot(mask=...)`) and blanked in HTML snapshots. The page belongs to the job's own thread (Playwright pages
are single-threaded), so inputs are queued and executed there in order. A waiting job keeps its browser for
`human_wait_minutes`; after that the browser closes, the job stays waiting, and Continue re-queues it to restart from
the last `open` step before the first unfinished step.

**Session creation** uses the same path: `POST /api/sessions` creates a `needs_login` session and a `session.sign_in`
job (open the playbook's `login.url`, then a `human` sign-in step). The person signs in through the live view; on
Continue the worker checks `login.logged_in_check`, saves the encrypted `storage_state` and marks the session `active`.
An expired session met during a job pauses that job (`session_expired`); signing in inside it re-activates the session
and the job continues.

## Read-only rule
`services/playbook_rules.py` refuses (`write_not_allowed`) any playbook that is not `mode: read`, has a `write`/`upload`
step, a non-`human` step that is sensitive (keyword lists in `services/sensitive-words.json`, `sensitive: true`, or a
captcha/OTP/DSC/submit/payment kind), any step targeting a submit/pay/file control, a `human` step of kind
submit/payment/dsc, or a `fill` of a password field. Checked at intake, at schedule creation, when caching a playbook
and again by the worker before running.

## Request flow: a calling app queues an SRN check
1. PracROC `POST /api/jobs` (service key `jobs`, `X-Prac-Tenant`, `Idempotency-Key`) `{job_type, session_id, params,
   data_class, purpose, party_ids, source_ref}`.
2. API validates params against the playbook's `params_schema`, refuses unsafe playbooks, assigns `BR/<FY>/<seq>`,
   writes job + steps + audit + outbox in one transaction.
3. Worker claims it and runs the steps; at a captcha it waits; a person completes it in the live view.
4. Result saved; `webhook_deliveries` row -> `POST <integrations.base_url>/api/events/pracsi` (`job.done`).

## Data ownership
| Data | Owner |
|---|---|
| Jobs, steps, evidence, downloads, sessions (encrypted), schedules | PracBrowser DB + `STORAGE_DIR` |
| Playbooks | pracAgentChromeEX (cached here by version); DEV seeds in `backend/app/seed/playbooks` |
| PII values | pracAI vault (`pii:` tokens here) |
| Parties | PracHub (ids here) |
| Final documents | PracVault (later) |
| Users, grants | PracAuth |

## Deployment
`docker-compose.yml`: `db` (6381), `migrate` (alembic upgrade head), `api` (8380), `worker` (image
`mcr.microsoft.com/playwright/python`, `shm_size: 1gb`, 8382), `web` (nginx, 127.0.0.1:5380, proxies `/api`).
The API needs `WORKER_URL` pointing at the worker and the same `WORKER_INTERNAL_KEY` on both. Cloudflare route
`browser.db2.in` -> 5380 (Q-02).
