# 02 - Functional Requirements

Status key: B = Built, P = Partial, PL = Planned. Updated 2026-10-30: first slice of the **headless job service** built and
tested against the local synthetic mock portal only (no real-portal playbook yet). The desktop browser's requirements
are in spec 10 (DSK-); its backend endpoints (section 11 here, DBK-) were built 2026-10-31.
Screens for each requirement: `mockscreens/README.md`.

## 1. Jobs and intake (JOB)
| ID | Requirement | Status |
|---|---|---|
| JOB-01 | A job has a `job_type` (spec 05 section 1), `portal`, `session_id`, `params` (validated against the job type schema), `data_class`, `purpose`, `party_ids[]`, `source_app`, `source_ref`, `callback_url` (optional), `priority`, `not_before`. Built without `callback_url`: results go only to the `integrations` target (SSRF rule); no `party_snapshot`. | P |
| JOB-02 | Staff create a job from the UI (New job screen): pick job type, session, parties (PracHub search) and parameters; the form shows the playbook version that will run. Party ids are typed (PracHub party picker not wired, INT-03). | P |
| JOB-03 | Other apps create jobs with `POST /api/jobs` and `X-Prac-Service-Key` (scope `jobs`); `Idempotency-Key` is required, and a repeat returns the existing job. | B |
| JOB-04 | A job without `data_class` is stored as `personal_sensitive`. `purpose` MUST be one of the suite list (`roc_filing`, `kyc`, `gst_filing`, `income_tax`, `accounting`, `audit`, `drafting`, `bank_reconciliation`); unknown purpose is 422 `invalid_purpose`. | B |
| JOB-05 | A job whose type is not read-only, or whose pinned playbook contains a step of kind `write`, is refused with 422 `write_not_allowed` (spec 01 section 3). | B |
| JOB-06 | Job list with tabs Queued / Running / Waiting for human / Done / Failed, filters by portal, job type, party, source app, created by, date; text search on reference and party name. Filters: status tabs, portal, job type, mine, text; no party/date filter yet. | P |
| JOB-07 | Cancel a queued, running or waiting job (`member` own, `manager` any). A running job stops after the current action, closes its browser context and is marked `cancelled`. | B |
| JOB-08 | Retry a failed job as a new attempt on the same job (attempt counter); the earlier attempts' steps and evidence stay readable. | B |
| JOB-09 | Job result is a JSON `result` validated against the job type's result schema (for example `{srn, status, status_date}`), plus file ids. Result = the `read` step values (masked) + file ids; no per-type result schema yet. | P |

## 2. Worker and runner (RUN)
| ID | Requirement | Status |
|---|---|---|
| RUN-01 | A separate worker process (`python -m app.worker`) claims due jobs with `SELECT ... FOR UPDATE SKIP LOCKED`, never two running jobs on the same session (concurrency 1 per session, enforced in the claim query). | B |
| RUN-02 | Worker slots (jobs at once across different sessions) are configurable, default 2, max 4 on the baseline host. | B |
| RUN-03 | Each job runs in a fresh Playwright Chromium browser context loaded with the session's decrypted storage state; the context is closed at the end and the updated storage state is re-encrypted and saved. | B |
| RUN-04 | Pause between actions is a random delay between `action_delay_min_s` and `action_delay_max_s` (default 1-3 s; the minimum cannot be set below 1 s). | B |
| RUN-05 | Transient failures (navigation timeout, 5xx, network) retry with exponential backoff (base 60 s, max 3 attempts, configurable). Selector-not-found and validation errors do not retry; the job fails with the step marked. Navigation errors/timeouts retry with back-off; HTTP 5xx pages are not detected separately. | P |
| RUN-06 | The worker heartbeats each running job every 15 s; a job whose heartbeat is older than 2 minutes is returned to `queued` (or `failed` after max attempts) by the next worker loop. | B |
| RUN-07 | No stealth or evasion: the worker uses Playwright's default Chromium with a stable, honest user agent; no proxy settings, no fingerprint plugins. | B |
| RUN-08 | Session expiry detection: each playbook declares a `logged_in_check`; when it fails, the job moves to `waiting_for_human` with reason `session_expired` and the session to `expired`. | B |

## 3. Job steps (STP)
| ID | Requirement | Status |
|---|---|---|
| STP-01 | A job's steps come from its pinned playbook version and are shown as a checklist "n / total done", completed steps green with a tick. | B |
| STP-02 | Each executed step stores: status, started/finished time, a screenshot (PNG), an HTML snapshot (password and OTP inputs blanked), a log line and any extracted values. | B |
| STP-03 | A failed step can be retried on its own (`member`), or marked done by hand with a note and an optional uploaded file (`manager`); nothing locks a later step except its own evidence (root hard rule 3). | B |
| STP-04 | Steps of kind `human` (captcha, OTP, DSC, final submit, payment) always pause the job (HUM-01). | B |

## 4. Portal sessions (SES)
| ID | Requirement | Status |
|---|---|---|
| SES-01 | A session is one portal login of one person (or one firm user id) on one portal: `portal`, `label`, `login_hint` (masked username for display), `owner_user_id`, `status`, `created_at`, `last_used_at`, `expires_hint_at`. Status `needs_login` (was `pending_login`); `client_kind` `headless` or `desktop` added for the planned desktop browser. | B |
| SES-02 | Create session: the worker opens the portal login page headless and the person signs in through the live view (HUM-02). When the playbook's `logged_in_check` passes, the storage state is captured, encrypted with MultiFernet and saved; status becomes `active`. | B |
| SES-03 | Passwords are never captured: password inputs are typed by the person into the live view, sent straight to the page and never logged or stored; screenshots blank password fields. | B |
| SES-04 | Revoke a session (owner or `admin`): the encrypted state is deleted, status `revoked`, queued jobs on it go to `waiting_for_human` with reason `session_revoked`. Revocation is audited. | B |
| SES-05 | Session list shows portal, label, masked login, owner, status, last used, jobs run, next scheduled job, and "Re-sign in" for expired sessions. No 'next scheduled job' column yet. | P |
| SES-06 | Only the session owner and `admin` may use a session for new jobs; a calling app names the session by `session_id` or asks for "the firm's active session for portal X and party Y" (session mapped to party ids). Calling apps name a `session_id`; party-mapped session lookup not built. | P |
| SES-07 | Key rotation: `SESSION_KEYS` holds several Fernet keys; a re-encrypt command rewrites every state with the newest key. | B |

## 5. Human step and live view (HUM)
| ID | Requirement | Status |
|---|---|---|
| HUM-01 | When a job reaches a `human` step, a captcha/OTP is detected by the playbook's `human_triggers`, or the session has expired, the job moves to `waiting_for_human` with a reason and a prompt, and the requester is notified (in-app badge and PracHub activity event; email later, Q-08). Notified by the job status, the dashboard 'waiting for you' banner and the PracHub event `job.waiting_for_human` (outbox); no nav badge count. | P |
| HUM-02 | The live view shows the headless page as screenshots refreshed about once a second, and forwards the person's clicks and typed text to the page. Password fields are masked in the stream. Endpoints are `/live/frame` + `/live/click`, `/live/type`, `/live/key` (one per input kind); frames come from the worker's 127.0.0.1 endpoint, in memory only (D-14). | B |
| HUM-03 | "I've entered the captcha/OTP, continue" resumes the job from the paused step; "Mark step done" and "Cancel job" are also offered. | B |
| HUM-04 | A waiting job holds its browser context open for at most `human_wait_minutes` (default 10). After that the context is closed, the job stays `waiting_for_human` and resuming restarts from the last completed step. | B |
| HUM-05 | Only the job's requester, the session owner, or a `manager` can drive the live view; every live-view session is audited (who, when, job). | B |

## 6. Playbooks (PBK)
| ID | Requirement | Status |
|---|---|---|
| PBK-01 | Playbooks are fetched from pracAgentChromeEX `GET /api/playbooks?consumer=pracbrowser` and cached locally by `(key, version)`; a job pins the version it was queued with. | B |
| PBK-02 | The worker validates every playbook before use: known step kinds only, `human` kind for every captcha/OTP/DSC/submit/payment step, no `write` step, `logged_in_check` present. Invalid playbooks are not cached. | B |
| PBK-03 | If pracAgentChromeEX is unreachable, the cached latest version is used and `/api/health` reports `playbooks_stale`. The cache is kept when pracAgentChromeEX is down; `playbooks_stale` = newest fetch older than 24 h. | P |

## 7. Schedules (SCH)
| ID | Requirement | Status |
|---|---|---|
| SCH-01 | A schedule creates jobs of one type for one session and a list of party/param sets on a cron-like rule (daily at, weekly on, monthly on day N, "every N hours" with a minimum of 6 h), in Asia/Kolkata. | B |
| SCH-02 | Schedules are run by the worker loop while it runs; nothing is registered with the OS scheduler. A missed run (worker stopped) runs once at next start, not once per missed slot. | B |
| SCH-03 | Pause / resume / delete a schedule; next run time and last result are shown. | B |
| SCH-04 | A schedule spreads its jobs out (at least the action pacing between jobs on the same session; jobs are never run in parallel on one session). | B |

## 8. Files and evidence (FIL)
| ID | Requirement | Status |
|---|---|---|
| FIL-01 | Downloaded files are stored under `STORAGE_DIR` by job, with sha256, size, mime type, original name, `data_class`, party ids and job reference. Files filed by the desktop browser have no job (`source = desktop`, DBK-05). | B |
| FIL-02 | Downloads screen lists files with filters (portal, type, party, date) and a download button (`viewer`); each download is audited. Filters: kind, source (`job`/`desktop`) and text; downloading needs `member` (tightened from viewer: files hold client data). | P |
| FIL-03 | Retention: files, screenshots and HTML snapshots are deleted after the tenant setting (default 90 days after the job closes); the job row keeps sha256 and metadata. | B |
| FIL-04 | When PracVault filing is wired (Q-06), a file can be filed to PracVault for its party (contract 6) and the local copy removed after retention. | PL |

## 9. Integrations (INT)
| ID | Requirement | Status |
|---|---|---|
| INT-01 | On job end (`done`, `failed`, `cancelled`) and on `waiting_for_human`, POST the result to the caller's `callback_url` or `<app>/api/events/pracsi` with PracBrowser's service key; retried from the outbox with backoff. | B |
| INT-02 | PII parameters (PAN, DIN, bank account) arrive as `pii:<uuid>` tokens and are revealed from the pracAI vault just before the step that types them, with purpose and job id; values are never stored. pracAI reveal client built and wired into `fill`; not exercised against pracAI yet (no PII job type in the mock seeds). | P |
| INT-03 | Party picker uses PracHub party search; jobs store `party_ids` and a display snapshot only. | PL |

## 10. Audit, settings, security (AUD, SET, SEC)
| ID | Requirement | Status |
|---|---|---|
| AUD-01 | Audit rows for job create/cancel/retry/step-mark-done, session create/revoke/use, live-view open, file download, settings change; each with an outbox event to PracHub. | B |
| AUD-02 | Audit log screen (`manager`) with filters by action, user, job, session, date. Filters: action and entity id. | P |
| SET-01 | Settings (`admin`): action delay min/max (min >= 1 s), worker slots, max attempts, backoff base, human wait minutes, retention days, allowed portals, bank portals allowed list. Concurrency per session is shown as fixed at 1. Pacing, attempts, back-off, human wait, retention are editable; worker slots are env (`WORKER_SLOTS`); allowed portals fixed in `app/portals.py`; bank hosts not built. | P |
| SEC-01 | Only portals on the allowed list (spec 05 section 1) can be opened; the browser context blocks navigation to other hosts except the portal's own SSO hosts listed in the playbook. | B |
| SEC-02 | Raw PAN, Aadhaar, bank numbers, passwords and OTPs never appear in logs; masking helpers are applied to log lines and extracted values. | B |

## 11. Desktop browser backend (DBK) - built 2026-10-31
Contract: `desktop/BACKEND-NEEDS.md`; desktop requirements: spec 10 (DSK-04x). Router `backend/app/routers/desktop.py`,
tables in revision `0003_desktop`.

| ID | Requirement | Status |
|---|---|---|
| DBK-01 | Device pairing: the desktop asks for a pairing (public, rate limited per IP) and gets a poll id (secret) and an 8-digit code valid 10 min; a signed-in person (viewer+) approves or denies the code on the console page `/desktop/connect?code=`; the first poll after approval returns a device token `pbd_...` once (pickup within 10 min of approval). Approve after expiry: 409 `pairing_expired`. | B |
| DBK-02 | Device tokens: random, only the SHA-256 is stored with device name, platform, `client_kind = desktop`, created, last used, last IP and expiry (30 days, sliding); `me`, `logout`; a device token is refused on every console route and a console token on device routes. | B |
| DBK-03 | Devices: the console lists the person's own paired desktops (an admin: the firm's) under Sessions > Desktop devices and revokes them; a revoked or expired device gets 401 `device_signed_out` and the desktop shows signed out. | B |
| DBK-04 | `GET /api/desktop/parties`: party search in the PracHub party master (service key); answers `{id, name, kind, city}`; only that display snapshot is cached (`party_snapshots`), never identifiers. | B |
| DBK-05 | `POST /api/desktop/files`: multipart file + party_id, sha256 (verified; mismatch 422 `hash_mismatch`, nothing kept), purpose (suite list), data_class (default `personal_sensitive`), portal, source host (host only); 100 MB limit (413), allowed types only (415; executables refused by content too); encrypted at rest like job downloads; listed in Downloads with source `desktop`; retention as for job files. PracVault filing stays open (FIL-04, D-Q3). | B |
| DBK-06 | `POST /api/desktop/activity`: batches of up to 100 events of the listed kinds; stored host only (URLs and query strings are cut to the host, credentials dropped), detail masked and cut to 200 chars, client id validated; one audit row + outbox event per batch. Console list `GET /api/desktop/activity`: own devices, admin all. Retention: open (D-Q4). | B |
| DBK-07 | Permissions: a member's device may file and send activity; a viewer's device may only read (`me`, parties). Every change writes audit + outbox in the same transaction. CORS only for the desktop UI origins (`DESKTOP_ORIGINS`) and only on the device routes. | B |


## 12. PracSIVault credentials (VLT) - built 2026-11-02
- VLT-01 B A job, a new session or a re-sign-in may carry `credential_lease` (a PracSIVault lease, `lease_...`). It is
  stored encrypted with SESSION_KEYS (`jobs.credential_lease_ct`), never returned by any API, log, audit row or webhook,
  and accepted only when the playbook's `login.fields` names `username` and `password` selectors.
- VLT-02 B The worker redeems the lease (`POST <SIVAULT_URL>/api/agent/leases/redeem`, service scope `redeem`) only
  when it reaches the login form, wipes the stored lease first, types the user ID and password into `login.fields`, and
  drops the values. Captcha, OTP and the sign-in click stay with the person in the live view (suite rule 4).
- VLT-03 B An unused lease is wiped when the job closes (`credential_status = discarded`).
- VLT-04 B A sign-in job with a lease has the checklist open login > fill from PracSIVault > captcha and sign in (you).
  A normal job whose session expired fills from its lease (if any) before waiting for the person.
- VLT-05 B A refused or expired lease never fails the job: it is audited (`credential.lease_failed`, code only) and the
  person signs in as before. A used lease is audited as `credential.used` with the vault item and request ids.
- Playbook rule change: `login.fields` may hold only `username` and `password`, never a captcha/OTP/DSC/submit control;
  no playbook step may type a password (unchanged).
- VLT-06 B Credential destination checks (2026-11-05): before redemption and immediately before each main-frame login fill, compare the observed page origin with the pinned playbook origin (canonical scheme, host and effective port). Preserve redeemed portal/login_url metadata; require matching portal and matching login_url origin when present. Missing login_url retains the pinned origin; missing portal fails closed. Reject malformed/user-info/lookalike/downgraded destinations with fixed safe codes, discard the local lease and fall back to human sign-in. Re-check after pacing; iframe login is not supported. Checks detect observed redirects, not all browser navigation races.

- MCP: `queue_job` takes `credential_lease`; new tool `sign_in_session` (a person for their own session, or an agent key with `on_behalf_of` = the PracAuth user id of the member it works for; that person types the captcha).

## 13. Desktop sign-in fill from PracSIVault (DFL) - built 2026-11-05
Decided by Sai 2026-11-05 (spec 10 DSK-066, DSK-063 amended; PracSIVault spec 02 EXE). The person at a paired desktop
presses "Fill sign-in from vault" on a portal login page with a client selected. It is the person's own sign-in, not a
PracAgent action: no lease, no agent request. Router `backend/app/routers/desktop.py`, client `services/agentvault.py`.

| ID | Requirement | Status |
|---|---|---|
| DFL-01 | `GET /api/desktop/vault/items?host=&party_id=` (device, member): PracSIVault `GET /api/executor/items` (scope `fill`) for the device's person (`on_behalf_of` = their PracAuth user id), the tab's host (a URL is cut to its host) and the client -> `[{id, title, portal, username_mask, party_id}]`; masks only, never a value. `party_id` null = a firm or personal login. | B |
| DFL-02 | `POST /api/desktop/vault/fill {item_id, party_id, host}` (device, member): PracSIVault `POST /api/executor/fill` (`executor = pracbrowser-desktop`, `purpose = portal_sign_in`) -> `{username, password, portal, item_id}` once with `Cache-Control: no-store`. PracSIVault checks the person's access, the client and that the host belongs to the credential. | B |
| DFL-03 | Every vault failure is 424 with a "sign in yourself" message: `vault_not_configured`, `vault_unreachable`, `credential_portal_mismatch`, `credential_incomplete` (no user ID or password), or `credential_refused` carrying `vault_status` and `vault_code`. Bad input: 422 `invalid_host`, `invalid_party`; viewer device 403 `insufficient_level`. | B |
| DFL-04 | Values are never stored, logged or audited here. Audit + outbox `desktop.vault_fill` (item id, host, party, device id, portal, field names) or `desktop.vault_fill_failed` (code, vault status). The desktop's own activity kind `vault_fill` is accepted (host only). | B |
| DFL-05 | PracSIVault issues pracBrowser's `SIVAULT_SERVICE_KEY` with scopes `redeem`, `vault` and `fill` (`deploy-pracsi.ps1` adds `fill` to an existing key). CORS for the desktop UI origins covers `/api/desktop/vault/`. | B |
