# 04 - API Surface

All routes are under `/api`. Auth: PracAuth bearer token with grant `app:pracbrowser:<level>` unless marked public or
service. Levels: V = viewer, M = member, Mg = manager, A = admin (higher includes lower). `service:jobs` =
`X-Prac-Service-Key` with scope `jobs` plus `X-Prac-Tenant`. Errors use `detail={"code", "message"}`. Lists take
`page`, `page_size` (max 100), `sort`, `q`.

Built 2026-10-30 (first slice): everything below except `/live/close` and `/api/events/party` (PL). Exact auth per
route: `docs/api-reference.md` (generated). As built: live input is `POST /live/click|type|key` (one route per input
kind) instead of one `/live/input`; there is no separate session live view: a session's sign-in is a `session.sign_in`
job and its live view is used (`sessions[].sign_in_job_id`); downloading a file needs `member`; `callback_url` is not
accepted (results go to the `integrations` target only).

## Platform
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/health` | public | B; planned additions: `worker_alive`, `queue_depth`, `waiting_for_human`, `playbooks_stale`, `outbox_backlog` |
| GET | `/api/manifest` | public | B; nav for the mocked screens |
| POST | `/api/auth/exchange`, `/api/auth/refresh` | public | B; PracAuth ticket exchange / refresh |
| POST | `/api/auth/logout`; GET `/api/auth/me` | user | B |
| GET | `/api/audit` | Mg | B; caller's tenant only |
| GET | `/api/meta` | V | job types with param/result schemas, portals, purposes, data classes, statuses |

## Jobs
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/jobs` | V | filters: status, portal, job_type, party_id, source_app, created_by, from, to, q |
| GET | `/api/jobs/summary` | V | counts per status for the dashboard |
| POST | `/api/jobs` | M or service:jobs | body `{job_type, session_id?, portal?, params, data_class?, purpose, party_ids, source_app?, source_ref?, callback_url?, priority?, not_before?}`; `Idempotency-Key` required for service callers. Errors: 422 `invalid_params`, `invalid_purpose`, `write_not_allowed`; 409 `no_active_session`; 403 `session_not_yours` |
| GET | `/api/jobs/{id}` | V or service:jobs (own jobs) | job, steps checklist (`done_count`, `total`), files, result |
| POST | `/api/jobs/{id}/cancel` | M (own) / Mg | 409 `job_closed` |
| POST | `/api/jobs/{id}/retry` | M (own) / Mg | new attempt; 409 `job_not_failed` |
| POST | `/api/jobs/{id}/steps/{sid}/retry` | M | re-run one step |
| POST | `/api/jobs/{id}/steps/{sid}/mark-done` | Mg | body `{note}` (+ optional multipart file); 422 `note_required` |
| GET | `/api/jobs/{id}/log` | V | step log lines (masked) |

## Human step and live view
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/jobs/{id}/live/frame` | M (requester, session owner) / Mg | latest PNG of the page; `ETag` so the UI polls cheaply (about 1/s) |
| POST | `/api/jobs/{id}/live/input` | same | `{type: click, x, y}` or `{type: text, text}` or `{type: key, key}`; text is passed to the page and never logged |
| POST | `/api/jobs/{id}/live/continue` | same | "I've entered the captcha/OTP, continue"; 409 `not_waiting` |
| POST | `/api/jobs/{id}/live/close` | same | close the live view (job stays waiting) |

## Sessions
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/sessions` | M (own) / A (all) | never returns state ciphertext |
| POST | `/api/sessions` | M | `{portal, label, party_ids?}` -> session `pending_login` + a sign-in job; open its live view |
| POST | `/api/sessions/{id}/resign` | M (owner) / A | expired -> new sign-in job |
| POST | `/api/sessions/{id}/revoke` | M (owner) / A | deletes state; audited |
| GET | `/api/sessions/{id}/live/frame`, POST `/live/input`, POST `/live/continue` | owner | the sign-in live view (same contract as jobs) |

## Schedules
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/schedules` | V | |
| POST | `/api/schedules` | M | 422 `rule_too_frequent` (< 6 h) |
| PATCH | `/api/schedules/{id}` | M (owner) / A | pause, resume, edit |
| DELETE | `/api/schedules/{id}` | M (owner) / A | |
| POST | `/api/schedules/{id}/run-now` | M | queues the jobs once |

## Files
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/files` | V | filters: role, source (`job`/`desktop`), portal, party_id, job_id, q |
| GET | `/api/files/{id}/content` | V or service:jobs (own jobs) | audited download |

## Playbooks and settings
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/playbooks` | V | cached playbooks with validity and problems |
| POST | `/api/playbooks/refresh` | A | fetch from pracAgentChromeEX now |
| GET/PUT | `/api/settings` | A | tenant settings; 422 `delay_below_minimum` if min < 1 s |

## Incoming events
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/events/party` | service:events | PracHub party webhooks: refresh snapshots; `party.merged` re-points ids |

## Desktop browser (spec 02 s11, built 2026-10-31)
`device V/M` = `Authorization: Bearer pbd_...` (a paired desktop acting with its owner's level). Full list:
`docs/api-reference.md`.
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/desktop/pairings` | public, rate limited | `{device_name, platform}` -> `{pairing_id, user_code, verify_url, expires_at, interval_s}` |
| GET | `/api/desktop/pairings/{pairing_id}` | public (id is the secret) | `{status}`; token + user once after approval |
| GET | `/api/desktop/pairings/code/{code}` | V | console approval page: device name, platform, IP, expiry |
| POST | `/api/desktop/pairings/code/{code}/approve`, `/deny` | V | 409 `pairing_expired`, `pairing_decided` |
| GET | `/api/desktop/me` | device V | 401 `device_signed_out` when revoked/expired |
| POST | `/api/desktop/logout` | device V | 204 |
| GET | `/api/desktop/devices` | V | own; admin all |
| DELETE | `/api/desktop/devices/{id}` | V | own; admin any |
| GET | `/api/desktop/parties?q=&limit=` | device V | PracHub search -> `[{id, name, kind, city}]` |
| POST | `/api/desktop/files` | device M | multipart; 422 `hash_mismatch`/`invalid_purpose`/`unknown_party`, 413, 415 |
| POST | `/api/desktop/activity` | device M | `{events: [...]}` max 100 -> `{accepted, dropped}` |
| GET | `/api/desktop/activity` | V | own devices; admin all |
| GET | `/api/desktop/vault/items?host=&party_id=` | device M | PracSIVault logins for this person, host and client -> `[{id, title, portal, username_mask, party_id}]` (DFL-01) |
| POST | `/api/desktop/vault/fill` | device M | `{item_id, party_id, host}` -> `{username, password, portal, item_id}`, `no-store`; 424 `vault_not_configured`/`vault_unreachable`/`credential_portal_mismatch`/`credential_refused`/`credential_incomplete` (DFL-02/03) |
