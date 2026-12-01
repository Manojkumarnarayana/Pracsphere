# 02 - Functional Requirements

Status key: B = Built, P = Partial, PL = Planned. Updated 2026-10-30: first build slice (backend, console, extension,
local mock portal, e2e). Built and tested against the LOCAL SYNTHETIC MOCK PORTAL only; no live-portal playbook exists (Q-16). Screens: `mockscreens/README.md` maps each mockscreen to these IDs.

## 1. Extension shell and pairing (EXT)
| ID | Requirement | Status |
|---|---|---|
| EXT-01 | The extension is Manifest V3 with a service worker, one content script declared for the listed portals, a side panel and an options page. Clicking the toolbar icon opens the side panel. | B |
| EXT-02 | Permissions are exactly `sidePanel`, `storage`, `activeTab`, `scripting`. `host_permissions` are exactly the portal list in spec 06 section 2. No `<all_urls>`, `tabs`, `cookies`, `webRequest`, `debugger`, `identity` or `nativeMessaging`. | B (dev build adds only the local mock host, D-16) |
| EXT-03 | Sign-in ("pairing"): the side panel opens the console page `/extension/connect` in a tab. The signed-in console asks the backend for a short-lived extension session (`POST /api/extension/sessions`) and hands it to the extension with `chrome.runtime.sendMessage(<extension id>, ...)` (`externally_connectable` limited to the console origins). No password is typed into the extension. | B |
| EXT-04 | The extension session is an opaque token (stored hashed on the server) valid for 12 hours, bound to the PracAuth user and tenant, revocable from the console and on sign-out. It lives in `chrome.storage.session` (memory only, cleared when the browser closes). | B |
| EXT-05 | The side panel shows the signed-in user, tenant and level, the backend it talks to, and whether the active tab is a supported portal (content script answers `ping`). | B |
| EXT-06 | Options page: API base URL and pacing (min/max ms, clamped to 1000-3000). Nothing else is configurable in the extension. | B (API URL, console URL, pacing, pairing) |
| EXT-07 | The extension checks `GET /api/extension/compat` at start; if the backend needs a newer extension version the side panel says so and starts no run. | P (compat endpoint built; the panel does not yet block on min version) |

## 2. Choosing client, company and form (SEL)
| ID | Requirement | Status |
|---|---|---|
| SEL-01 | The user searches a client (PracHub party) or, for MCA forms, a company/LLP from PracROC by name, CIN/LLPIN or PAN. Results show the display snapshot only. | P (DevFixtureSource; HTTP adapter to the proposed PracROC/PracGST endpoints, which do not exist yet) |
| SEL-02 | The form list shows the forms that have a published playbook for the active portal and suit the chosen entity (entity type and form applicability from the playbook `applies_to`). Example: DIR-3 KYC needs a director (DIN) rather than a company. | B |
| SEL-03 | A run can also start from a run request created by a calling app (for example PracROC "Fill on portal" on a filing): the side panel lists open requests for the user ("Assigned to me") with the entity and form preselected. | PL (run requests not built) |
| SEL-04 | Before the run starts the panel shows the source record (for example PracROC filing id, financial year 2025-26), the playbook version, the data class and the purpose (fixed list from SUITE-CONTRACTS section 4, for example `roc_filing`, `kyc`, `gst_filing`). | P (playbook version, purpose, data class shown; no source-record line) |

## 3. Playbooks (PBK)
| ID | Requirement | Status |
|---|---|---|
| PBK-01 | A playbook is versioned JSON (spec 05) for one portal and one form or task: steps, selectors, field mappings, verification and results capture. | B |
| PBK-02 | Versions follow `draft` -> `published` -> `retired`. A published version is immutable; edits create a new draft version. Runs record the exact `playbook_version_id`. | B |
| PBK-03 | The backend linter validates a version on save and refuses publish (422 `playbook_invalid`) on: unknown step type, missing selector, mapping to an unknown source path, a captcha/OTP/DSC/submit/pay target not typed `human`, a `fill` on a password input (the only password box a playbook may name is `login.fields.password`, filled only from a PracSIVault lease, D-22), a missing verification on a `fill` or `select` step, a pacing override below 1000 ms. | B |
| PBK-04 | Every step that the linter recognises as a captcha, OTP, DSC or final submit/pay (by `kind`, selector hints or label text, spec 05 section 6) MUST be typed `human`. A test asserts this for every seeded playbook. | B |
| PBK-05 | Playbooks have `status_review` (`pending_professional_review`, `reviewed`) and `reviewed_by`. Seed playbooks start as `pending_professional_review`; the side panel shows a warning on runs with an unreviewed playbook. | B |
| PBK-06 | `GET /api/playbooks` lists published versions (filter by portal, form code, engine `extension` / `browser`). pracBrowser reads it with a service key (scope `playbooks`). | B |
| PBK-07 | Playbook editor in the console: JSON editor with a step outline, lint results inline, a mapping table (source path -> selector), a diff against the previous version, and a test against a saved page snapshot (HTML fixture) without touching the live portal. | P (JSON editor, outline, mapping table, inline lint; no version diff, no HTML-snapshot test) |
| PBK-08 | Selector health: each run step records whether its selectors matched; the playbook list shows a health figure per version (matched / attempted over the last 30 days). | P (selector hits recorded; health over all runs, not 30 days) |
| PBK-09 | Portal change detection: when a `wait` or verification fails on the page signature (spec 05 section 7), the run step fails with `portal_changed`, and the playbook is flagged for review. | P (`portal_changed` recorded and shown; no automatic review flag) |
| PBK-10 | System playbooks (`tenant_id = NULL`) are shipped as seed JSON under `backend/app/seed/playbooks/`; tenants may copy and customise. | P (seeds exist for the local mock portal only, `verified_against: mock`; no live-portal seeds, Q-16) |

## 4. Runs and the step checklist (RUN)
| ID | Requirement | Status |
|---|---|---|
| RUN-01 | A run = one form filled once for one entity: `run_no` (`PA/<FY>/<seq>`, e.g. `PA/2026-27/00017`), playbook version, portal, entity snapshot, source ref, purpose, data class, status, started/ended by and at. | B |
| RUN-02 | Run steps are created from the playbook steps at start: `seq`, `title`, `type`, `status`, `started_at`, `ended_at`, `attempts`, `screenshot_ids`, `error_code`, `error_message`, `done_by_hand_by`, `note`. | B |
| RUN-03 | The side panel and the console show the steps as a checklist: green tick for done (`done`, `done_by_hand`, `skipped`), amber for `waiting_for_human`, red for `failed`; progress "n / total done". There is no "next action" banner. | B |
| RUN-04 | Any step can be opened and run in any order. "Run from here" runs the following steps in playbook order until a `human` step or a failure; the order is display guidance, not a lock. The only locks are the step's own evidence (the page it targets is open, its inputs are present, its upload file is available) and the submit/pay human gate. | B |
| RUN-05 | A failed step can be retried or marked "done by hand" with an optional note. "Done by hand" counts as done; it is recorded with who and when. | B |
| RUN-06 | Resume: the run pointer (run id, current step) is kept in `chrome.storage.session` and on the server. If the page reloads or the side panel closes, reopening shows the run and the steps already done; values are fetched again from the backend (they are not kept in the extension). | B |
| RUN-07 | Run status: `draft`, `in_progress`, `waiting_for_human`, `completed`, `completed_with_manual_steps`, `failed`, `abandoned`. Status is derived from the steps, except `abandoned` (user action). | B |
| RUN-08 | Pacing: before each portal action the executor waits a random delay within the configured range (default 1000-3000 ms). One active run per portal per user; a second run on the same portal is refused with `portal_busy`. | B |
| RUN-09 | Screenshots: after each step the side panel captures the visible tab (`chrome.tabs.captureVisibleTab`, allowed through `activeTab`) and uploads it to the run step, unless the step is marked `no_screenshot` (for example a page that shows the full PAN). Screenshots are masked where the playbook lists `mask_selectors` before capture. | P (upload + masking refusals built; capture only when the portal tab is visible, Q-09; no mask_selectors blur) |
| RUN-10 | Abandon: the user can abandon a run; values in memory are cleared and the run is marked `abandoned`. | B |
| RUN-11 | Runs list filters: portal, form, entity, status, started by, date range; search by run number, SRN, challan or ARN. | P (status, portal, form, mine, search; no date range / started-by filter) |
| RUN-12 | A run started from a calling app's run request links back to it; completing the run marks the request done and fires the webhook (RES-04). | PL |

## 5. Field preview and filling (FIL)
| ID | Requirement | Status |
|---|---|---|
| FIL-01 | Before any `fill`/`select` step the side panel shows a diff table: field label, current value on the page, value to fill, source (for example "PracROC company master"), and a mark for PII fields (masked until reveal). | B |
| FIL-02 | The user can untick fields to leave them as they are; unticked fields are recorded as `skipped_by_user` in the step. | B |
| FIL-03 | A field whose page value already equals the value to fill is shown as "same" and not typed again. | B |
| FIL-04 | Fill uses the playbook's input method per field (`set_value` + `input`/`change` events, or `type_keys` for fields that listen to key events). Dates are formatted per the field mapping (`DD/MM/YYYY` for MCA). | B |
| FIL-05 | After filling, verification reads the field back; a mismatch fails the step with `verify_mismatch` and shows expected vs found. | B |
| FIL-06 | Uploads: an `upload` step downloads the attachment from the source app through the backend and attaches it with a `DataTransfer` file on the input. If the portal blocks programmatic upload, the step becomes a human step ("Attach <file>") and offers the file for download. | PL (upload steps fail `blocked_upload`; done by hand) |
| FIL-07 | A field mapping with no value in the source is shown as "missing" in the preview and the step cannot run until it is filled in the source app or entered by the user in the preview (entered values are recorded as `entered_by_user`, not saved back to the source). | P (missing shown and blocks the step; no `ask` entry in the preview yet) |

## 6. Human steps (HUM)
| ID | Requirement | Status |
|---|---|---|
| HUM-01 | A `human` step sets the run to `waiting_for_human` and shows its prompt, for example "Enter the captcha and click Continue", "Enter the OTP sent to the director's mobile", "Sign with DSC (emSigner) and click Continue", "Check the form and click Submit on the portal", "Pay the fee on the portal". | B |
| HUM-02 | The extension never types into, reads or screenshots a captcha or OTP field; the executor refuses selectors marked `kind: captcha|otp` for any action but `human`. | B |
| HUM-03 | The user confirms with "Continue" in the side panel. The step's `verify` block (spec 05 section 5) then checks the page (for example the OTP field is gone and a success banner is present) before the step is marked done. If the check fails the step stays `waiting_for_human` with the reason. | B |
| HUM-04 | Final submit and payment are always `human` steps with `kind: submit` or `kind: payment`. The executor has no code path that clicks a control the playbook marks as submit or pay. | B |
| HUM-05 | A human step can be marked "done by hand" like any other step (for example the user paid from another tab). | B |

## 7. Results capture and webhook (RES)
| ID | Requirement | Status |
|---|---|---|
| RES-01 | `read` steps capture results from the page by selector and pattern: SRN (MCA, for example `AB1234567`), challan number and amount, ARN (GST, for example `AA360926123456X`), acknowledgement number (ITD), status text. | B |
| RES-02 | Captured results are shown in the side panel for confirmation; the user may correct a value (recorded as `corrected_by_user`). | B |
| RES-03 | Acknowledgement PDFs and challans downloaded by the user can be attached to the run (drag-drop or file picker in the side panel); the extension does not use the `downloads` permission. Files are stored in the app's storage until PracVault filing exists (Q-06). | P (API upload built; no side-panel file picker yet) |
| RES-04 | On confirmation the backend posts a webhook to the calling app `POST <app>/api/events/pracsi` with the run id, source ref, form, results and file ids (spec 04 section 5). Delivery goes through the outbox with retry; repeat deliveries carry the same `event_id`. | B |
| RES-05 | PracROC mapping: SRN, challan number, amount paid and acknowledgement map to PracROC `filing_references` (`srn`, `challan_number`, `amount_paid`, `acknowledgement_number`, `filing_status`). PracROC owns the write; PracAgent only sends the webhook. | P (webhook sent; PracROC receiver not built, spec 06 s3) |

## 8. PII (PII)
| ID | Requirement | Status |
|---|---|---|
| PII-01 | Fill data that contains PAN, Aadhaar, DIN with personal details, passport, bank account, date of birth, mobile or email of an individual is passed as pracAI vault tokens (`pii:<uuid>`), never as values, between the backend and the extension until the fill step. | B |
| PII-02 | Reveal is just in time: when a fill step starts, the extension calls `POST /api/runs/{id}/steps/{step_id}/reveal`; the backend calls pracAI `POST /api/vault/reveal` with purpose, run id and step id and returns the values for that step only. | B |
| PII-03 | Revealed values are held in memory in the content script for the step and cleared after verification; they are never written to `chrome.storage`, logs, screenshots metadata or the run record. | B |
| PII-04 | Every reveal writes a `reveal_records` row (who, token, purpose, run, step) and pracAI writes its own access log. | B |
| PII-05 | Aadhaar is revealed only as stored (masked last 4) unless the playbook field declares `needs_full_aadhaar` and the tenant setting allows it (Q-05). | P (pracAI returns Aadhaar masked; no needs_full_aadhaar path) |
| PII-06 | Logs and screenshots: values are masked with the masking helpers; screenshot capture is skipped or masked on steps marked `no_screenshot` / `mask_selectors`. | P (masking helpers in errors/notes/logs; no screenshot blur) |

## 9. Source data (SRC)
| ID | Requirement | Status |
|---|---|---|
| SRC-01 | The backend assembles a run's fill data from source connectors: PracROC (company master, directors/KMP, share capital, filings, financial statements), PracFinance (financial statement figures), PracGST (registration applications, GSTINs). | P (adapter interface + DevFixtureSource + HTTP adapter to proposed endpoints) |
| SRC-02 | Source paths in field mappings use a namespaced dotted form, for example `roc.entity.cin`, `roc.director.din`, `roc.office.address_line1`, `gst.application.trade_name` (spec 05 section 4). | B |
| SRC-03 | Each connector uses a service credential stored in `.env` / `.env.docker` (PracROC: client-credentials token from its integration API; others: `X-Prac-Service-Key`). Credentials are never sent to the extension. | P (settings and client-credentials code; untested against a real PracROC) |
| SRC-04 | A source that is down or not configured fails only the steps that need it (`source_unavailable`); other steps stay runnable. | B |
| SRC-05 | Fill data is assembled per run and not kept after the run ends except the field names and value hashes needed for verification and audit. | B |

## 10. Admin console (CON)
| ID | Requirement | Status |
|---|---|---|
| CON-01 | Runs list (filters per RUN-11; columns: run no, entity, form, portal, progress "n / total done", status, started by, started at, SRN/ARN). | B |
| CON-02 | Run detail: header (entity, form, playbook version, purpose, data class, source ref), the step checklist with screenshots per step, errors, who did human steps, results and attached files, webhook deliveries and the run's audit trail. Managers can retry delivery and mark steps done by hand. | B |
| CON-03 | Playbooks library: portal, form, current version, review status, selector health, last changed; filters by portal and status. | B |
| CON-04 | Playbook editor (PBK-07). Only `admin` may publish. | P (see PBK-07) |
| CON-05 | Portals & permissions: the portal list (enabled/disabled per tenant), the extension's declared permissions and hosts (read from the build manifest), active extension sessions with revoke, service keys in use (caller, scopes, last used), source connections with a test button. | B |
| CON-06 | Audit log: tenant-scoped, filters by actor, action, run, entity, date; PII reveals listed with purpose. | B |

## 11. Security (SEC)
| ID | Requirement | Status |
|---|---|---|
| SEC-01 | All routes except `/api/health`, `/api/manifest` and `/api/extension/compat` need a PracAuth bearer token or an extension session with an `app:pracagent:<level>` grant, or a service key with the route's scope. | B |
| SEC-02 | CORS answers only the console origin and the pinned extension origin `chrome-extension://<id>` (manifest `key`). | B |
| SEC-03 | The content script talks only to the service worker; it never calls the backend directly and never receives service credentials. | B |
| SEC-04 | A tenant admin can disable a portal; the backend then refuses runs on it (`portal_disabled`). | B |
| SEC-05 | The extension refuses to run a step when the active tab's origin is not the playbook's portal origin. | B |
| SEC-06 | **PracSIVault executor (D-22).** A run MAY carry a single-use `credential_lease` (`POST /runs` field, or `POST /runs/{id}/credential-lease`) only when its playbook declares `login.fields` {username, password}; the lease is held in backend memory only (never DB, logs, audit metadata, results, screenshots or webhooks), bound to the run and its person, wiped on redeem, refusal, abandon, completion or after `SIVAULT_LEASE_HOLD_SECONDS`. | B |
| SEC-07 | When the person presses "Fill sign-in from vault" on the login page, the backend redeems the lease once at PracSIVault (`redeem` scope) and returns username + password with the playbook's `login.fields` to the paired extension session only (`Cache-Control: no-store`; console tokens get 403 `extension_only`). The executor types them only into those two boxes (password target must be `input[type=password]`, username a plain text box, neither looking like captcha/OTP), never clicks sign-in, and wipes the values. A credential whose vault `portal`/`login_url` is not this run's portal is not used (424 `credential_portal_mismatch`). | B (backend + executor unit tests; not yet tried on the mock portal end to end) |
| SEC-08 | A vault refusal (403 access changed, 404 unknown/used, 409 closed, 410 expired) returns 424 `credential_lease_refused` with the vault status/code and a "sign in yourself" message; the lease is wiped and the run is unchanged, so the person signs in by hand as without a lease. Vault unreachable returns 424 `agentvault_unavailable` and keeps the unused lease for a retry. | B |

## 12. Audit and events (AUD)
| ID | Requirement | Status |
|---|---|---|
| AUD-01 | Audit actions: `run.start`, `run.step.complete`, `run.step.fail`, `run.step.mark_done_by_hand`, `run.step.retry`, `run.human.confirm`, `run.results.confirm`, `run.abandon`, `pii.reveal`, `playbook.save`, `playbook.publish`, `playbook.retire`, `portal.update`, `extension_session.create`, `extension_session.revoke`, `webhook.retry`, `credential.lease_attached`, `credential.lease_redeemed`, `credential.lease_failed` (D-22: vault request/item ids and codes only, never the lease or a value). | B |
| AUD-02 | Activity events to PracHub use past tense (`run.started`, `run.completed`, `playbook.published`, ...) with `party_id` when the run concerns a party. | B |
| AUD-03 | Audit rows never contain revealed values or full identifiers; tokens and masked values only. | B |

## 13. Integrations (INT)
| ID | Requirement | Status |
|---|---|---|
| INT-01 | `GET /api/manifest` and `GET /api/health` per platform contract 3. | B |
| INT-02 | Party webhooks `POST /api/events/party` (scope `events`): `party.merged` re-points run entity snapshots. | PL |
| INT-03 | Run requests from calling apps: `POST /api/service/run-requests` (scope `runs`). | PL |
| INT-04 | Playbooks for pracBrowser: `GET /api/playbooks`, `GET /api/playbooks/{key}/versions/{version}` (scope `playbooks`). | B |
| INT-05 | Outbox sender (activity events to PracHub and results webhooks to calling apps) runs as `python -m app.events --loop` (a `worker` container when added). | B (`python -m app.worker`: webhooks + PracHub outbox) |
