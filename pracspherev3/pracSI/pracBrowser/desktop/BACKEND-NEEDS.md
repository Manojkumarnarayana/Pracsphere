# Backend needs (pracBrowser desktop -> pracBrowser FastAPI backend)

The desktop calls the pracBrowser backend (`http://127.0.0.1:8380` by default, Settings > PracSphere > Backend).
**Status 2026-10-31: all items below are BUILT** (section 6 added and built 2026-11-05) in `backend/app/routers/desktop.py` (spec 02 section 11, DBK-01..07;
revision `0003_desktop`; 19 tests in `backend/tests/test_desktop.py`; e2e `desktop/tools/drive_backend_e2e.py`).
`desktop/tools/stub_backend.py` (127.0.0.1:1483, in memory) stays for offline UI work only, behind Settings >
PracSphere > "Use the offline stub backend". The UI client is `ui/src/lib/backend.ts`.

Deviations from the first draft of this file:
- Approve/deny are keyed by the **code**, not the pairing id: `POST /api/desktop/pairings/code/{code}/approve|deny`
  (+ `GET /api/desktop/pairings/code/{code}` for the page). The pairing id stays the desktop's poll secret only.
- The web page is `/desktop/connect?code=...` (like pracAgentChromeEX's `/extension/connect`), not `/desktop/pair`.
- Approval needs `viewer`+ (not member): a viewer's device is read only (me, parties); files and activity need member.
- Devices revoke is `DELETE /api/desktop/devices/{id}`; activity also has a console list `GET /api/desktop/activity`.
- `POST /api/desktop/files` answers `{file_id, sha256, size}`; 415 for types outside the allowlist (and `MZ` content).
- `POST /api/desktop/activity` answers `{accepted, dropped}` (unknown kinds are dropped, not refused).

Errors: `HTTPException` with `detail={"code", "message"}` (the UI shows `message`, branches on `code`). Device calls
send `Authorization: Bearer <device_token>`. Every state change writes `audit_logs` + an outbox event (suite rule).

## 1. Device pairing (sign in without a password in the desktop)
| Method | Path | Auth | Body / response |
|---|---|---|---|
| POST | `/api/desktop/pairings` | public, rate-limited (BUILT) | `{device_name, platform}` -> `{pairing_id, user_code ("1234-5678"), verify_url, expires_at, interval_s}`; expires in 10 min |
| GET | `/api/desktop/pairings/{id}` | public (pairing id is the secret) (BUILT) | `{status: pending|approved|denied|expired}`; when approved, `device_token` and `user {name, email}` are returned **once** |
| POST | `/api/desktop/pairings/code/{code}/approve` | PracAuth user, `viewer`+ (BUILT, see deviations) | called from the web UI page at `verify_url` after the person checks the code; 409 `pairing_expired` |
| POST | `/api/desktop/pairings/code/{code}/deny` | PracAuth user (BUILT) | |
| GET | `/api/desktop/me` | device token (BUILT) | `{name, email}`; 401 when revoked/expired |
| POST | `/api/desktop/logout` | device token (BUILT) | revokes this device token (204) |
| GET/DELETE | `/api/desktop/devices`, `/api/desktop/devices/{id}` | PracAuth user (own) / admin (BUILT; console Sessions > Desktop devices) | list and revoke paired devices (DSK-045) |

Web UI: BUILT at `verify_url` (`/desktop/connect?code=...`, `frontend/src/pages/DesktopConnect.tsx`) behind PracAuth
hosted sign-in: shows the code, device name, platform, requesting IP, expiry and Approve / Deny. Device tokens: random, stored hashed, scoped to the user and tenant, revocable,
expiry configurable (suggest 30 days sliding).

## 2. Clients (parties)
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/desktop/parties?q=&limit=20` | device token (BUILT) | `[{id, name, kind, city}]` from PracHub (party search the user may see). `id` must match `[A-Za-z0-9-_:]{1,64}` (the desktop validates it). |

## 3. Filing downloads
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/desktop/files` | device token, member (BUILT) | multipart: `file`, `party_id`, `portal` (`mca|gst|income_tax|traces|epfo|esic|""`), `purpose` (suite list), `data_class` (desktop sends `personal_sensitive`), `sha256` (hex, verify), `source_host`, `source` = `desktop` -> `{file_id}`. 422 `hash_mismatch`, `invalid_purpose`; 413 over the size limit (desktop caps at 100 MB). Stored like job files (encrypted, `files` table with `role = desktop_download`), visible in `GET /api/files`. |

## 4. Activity log
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/desktop/activity` | device token, member (BUILT) | `{events: [{kind, host, detail, at (ISO UTC), client_id}]}` (max 100 per call) -> `{accepted}`. Kinds: `tab_opened, page_loaded, download_started, download_finished, download_failed, client_changed, tab_slept, popup_opened, navigation_blocked, vault_fill`. Host only, never full URLs. Retention is an open question (spec 10 D-Q4). |

## 5. Already present and used
- `GET /api/health` (public): the panel's connection dot.

## 6. Sign-in fill from PracSIVault (BUILT 2026-11-05, spec 02 DFL-01..05; spec 10 DSK-066)
The person presses "Fill sign-in from vault" on a portal login page with a client selected. The backend asks
PracSIVault (service scope `fill`) for the device's person; PracSIVault checks their permission, the client and that the
tab's host belongs to the credential. Values are never stored, logged or audited by the backend.

| Method | Path | Auth | Body / response |
|---|---|---|---|
| GET | `/api/desktop/vault/items?host=<tab host>&party_id=<client>` | device token, member (BUILT) | `host` required (a URL is cut to its host), `party_id` optional -> `[{id, title, portal, username_mask, party_id}]` (`party_id` null = a firm or personal login usable for any client). Masks only. |
| POST | `/api/desktop/vault/fill` | device token, member (BUILT) | `{item_id (uuid), party_id (string or null), host}` -> `{username, password, portal, item_id}` once, header `Cache-Control: no-store`. |

Errors (all vault failures are **424**, show `message`, let the person sign in by hand):
`vault_not_configured`, `vault_unreachable`, `credential_portal_mismatch` (the login is not for this host),
`credential_incomplete` (no user ID or password), `credential_refused` (+ `vault_status`, `vault_code`, e.g. `no_use`,
`not_found`, `party_mismatch`, `human_fill_off`, `rate_limited`, `person_revoked`). Input: 422 `invalid_host`,
`invalid_party` (or `invalid_input` for a malformed `item_id`); 403 `insufficient_level` for a viewer's device; 401
`device_signed_out`. Audit + outbox `desktop.vault_fill` / `desktop.vault_fill_failed` (ids, host, code; never values).
Activity kind `vault_fill` (host only) is accepted by `POST /api/desktop/activity`. CORS for `DESKTOP_ORIGINS` covers
`/api/desktop/vault/`.

## 7. Still open
- PracVault filing of desktop files (spec 10 D-Q3; FIL-04). Files stay encrypted in pracBrowser storage with retention.
- Activity retention and readers (D-Q4): today own devices, admin all; no separate retention for activity rows.
- Device level comes from the owner's last console sign-in (no PracAuth token on the device).
