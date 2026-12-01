# Status and Known Gaps

As of 2026-10-30: **first build slice done** (uncommitted). Requirement statuses with the gap of every partial item:
`spec/02-FUNCTIONAL-REQUIREMENTS.md` (48 B, 25 P, 5 PL after 2026-10-31).

## Built
- **Models + migration `0002_ocr_domain`**: jobs (`OCR/<FY>/<6-digit seq>`, data_class default personal_sensitive,
  purpose, party_ids, retention), job_steps (9-step checklist), pages, job_outputs (versioned Markdown),
  extracted_fields (vault token / plain non-PII value / Fernet-encrypted names and addresses, masked display,
  confidence, page + bbox, rule id, review status), field_corrections, doc_types (versioned, 8 system types seeded
  on first use), numbering_sequences, local_vault_entries (DEV ONLY).
- **Storage**: every source file, page image, page word list and Markdown version is MultiFernet-encrypted under
  `STORAGE_DIR` (`services/storage.py`).
- **Processing** (`services/`): `textlayer.py` (pypdfium2 text layer + quality test, rendering, image frames,
  encrypted-PDF detection), `engines/` (OcrEngine/LayoutEngine protocols, Tesseract subprocess via stdin/TSV with OSD
  rotation; docling/docTR slots raise NotImplementedError), `imageprep.py` (ruling-line removal, D-21),
  `pagetext.py` (engine-neutral words, visual rows), `markdown.py`, `classify.py`, `fields/` (patterns + look-alike
  repair, validators incl. GSTIN check digit and Verhoeff, masking, extraction with label anchors), `checklist.py`
  (status derivation, evidence rules), `runner.py` (step handlers), `vault.py` (HttpVault + LocalDevVault).
- **Worker** `python -m app.worker` (`--once` too): claims jobs (`FOR UPDATE SKIP LOCKED` on PostgreSQL, conditional
  UPDATE on SQLite), lease 10 min, 3 automatic attempts with backoff, daily purge in the loop, health JSON on
  127.0.0.1:8372. `WORKER_INLINE=true` runs the checklist inside the request (tests).
- **API**: jobs, summary, detail, result, page image (member+), Markdown get/edit, retry / mark done, complete
  review, cancel, export md/json (unmasked: manager + reason, audited), fields confirm / correct / reject / add /
  not in document / reveal (manager + reason, audited), doc types CRUD (admin). Audit + outbox on every change.
- **Frontend**: Dashboard (+ empty state), New job (batch upload with defaults, duplicate and encrypted-PDF
  messages), Jobs list (views + filters + "n / 9 done"), Job checklist page, Job review (page image with boxes |
  masked Markdown with edit | fields with confirm/correct/reveal | checklist), Doc types (list, copy, edit, versions).
  Review queue, Field rules, Retention & privacy, Audit log and Integrations were built 2026-10-31 (below).
- **Dev run without PracAuth**: `backend/tools/dev_stack.py` (fake PracAuth 8990 + fake PracHub 8991, copied from
  PracDraftDesk), `frontend/e2e/smoke.py` (Playwright, synthetic documents, screenshots).
- **Verification 2026-10-30**: `pytest -q` 102 passed (incl. real-Tesseract integration on a synthetic DIR-3 KYC
  scan); `alembic check` clean; `npm run build` ok; `npm test` 5 passed; e2e smoke OK (upload PDF + PNG, confirm,
  correct, retry a step, complete review, export md/json, manager reveal, viewer has no page image).

- **Cross-app check with pracAI (2026-10-30)**: pracAI 8360 + this API 8370 with `VAULT_MODE=pracai` and a
  pracAI-issued service key, tenant `dev-tenant` on both. The synthetic DIR-3 KYC image went through real Tesseract;
  the vault step stored 6 tokens in pracAI (din, pan, date_of_birth, aadhaar last 4, phone, email), all resolving in
  pracAI's vault; a manager reveal of the PAN returned the value and pracAI logged it (`vault_access_log` + audit
  `vault.reveal`, purpose kyc, reason, job id). No code change here; `pytest -q` still 102 passed. Details in
  `pracAI/ai-context/03-status-and-known-gaps.md`.

## Acceptance pass 2026-10-31 (Playwright, all roles, 1440 + 375 wide)
Fixed: labelled dates of birth now masked in the Markdown view / masked exports (`mask_text`); cancelled jobs get
`closed_at` + `retention_until` (were never purged); an unsure doc type can be set by a person after automatic
classification ("Change doc type..." on the classify step, CLS-03; blocked once the review is done) and a re-run of
extract re-opens the vault step for new identifiers; dashboard "today" and the per-day chart use the Asia/Kolkata
day; phone layout (hidden drawer menu, wrapping headers, scrolling tables, checklist rows); prompts (correct, reveal,
unmasked export, add value) are a controlled `PromptModal` (no unhandled promise rejections, no `window.prompt`);
doc-type expected-field key input kept losing focus; duplicate doc-type codes in pickers once a firm copy exists;
cancel job asks first; 404 page. `pytest -q` 106 passed, `npm test` 7 passed.
Open questions: deliver can still be marked done by hand while a require_review template's review is open (a test
documents it as intended). The INV-0042-as-LLPIN and rest-of-line text issues stay as built-in behaviour; a firm
fixes them with field rules (exclude / label_required / stop, 2026-10-31).

## Five console screens built 2026-10-31 (migration `0003`)
- **Review queue** `/review` (member): `GET /api/review/queue`, "Needs my review" (submitted by someone else) / "All
  waiting", oldest first, reason chips with counts, doc type and search filters.
- **Field rules** `/field-rules` (admin): `routers/rules.py`, `services/fields/rules.py` (RuleSet, safety: 500-char
  cap, 50 ms per page, 2,000-char match cap, 20-page corpus check at save), `services/field_rules.py` (system rules
  seeded read-only, descriptive). Firm kinds `regex`, `label_anchor`, `exclude`, `label_required`, `stop`,
  `substitution` are applied by the extract step (`find_identifiers(..., rules)`, `extract(..., rules)`). This fixes
  the two open extraction issues per firm: `llpin` + exclude `^INV-` (or label `Invoice No`, or `label_required`)
  stops INV-0042 being an LLPIN; a `stop` rule ends a label-anchored text value at the next label / after N words.
  Tester (masked), versions on change, copy system rule, suggestions from `field_corrections` with promote / dismiss.
- **Retention & privacy** `/settings/privacy` (manager read-only, admin edits): `routers/settings.py`,
  `services/tenant_settings.py` (`effective()`: row or env defaults). Settings now drive new jobs' retention and
  maximum, the extract threshold, OCR languages (installed ones only), maker-checker (REV-05, 409 `same_user_review`)
  and `keep_markdown` at purge. Forecast, legal holds (hold / remove; a hold blocks the daily purge, delete now and
  party purge), data-principal listing + purge (admin, skips holds), CSV export of the list. The job page has
  "Legal hold..." (manager) and "Delete now..." (admin).
- **Audit log** `/audit` (manager): filters action / user / job number / party / IST date range / sensitive only;
  reveal rows yellow, unmasked exports red; `GET /api/audit/facets`, CSV `GET /api/audit/export` (formula-guarded).
- **Integrations** `/integrations` (admin): `routers/integrations.py`, `services/webhooks.py` (pattern copied from
  pracBrowser). Callers from `SERVICE_KEYS` (hash fingerprint only), webhook targets (https only; loopback http only
  with `WEBHOOK_ALLOW_INSECURE_DEV`), outgoing health, deliveries + re-send (same `event_id`). Webhook rows are written
  in `derive_status` in the same transaction as the status change; the worker loop sends them (backoff 1 min doubling
  to 2 h, 24 h window, URL re-checked before each send, no redirects).
- **Verification 2026-10-31**: `pytest -q` 138 passed (32 new: rules incl. the INV-0042 and stop cases, privacy and
  legal hold, webhooks incl. retry, give-up, SSRF at save and at send, re-send; review queue; audit filters + CSV);
  `alembic check` clean, single head `0003`; `npm run build` ok; `npm test` 11 passed; Playwright: 5 pages x 4 levels
  x 1440 / 375 (no sideways scroll, 403 states, 0 console errors) plus flows (target and rule through the UI, a caller
  job with callback delivered to a throwaway receiver with the key header and a masked body, legal hold set and
  removed, re-send, settings save, audit CSV); `e2e/smoke.py` OK. Screens: `D:/tmp/pracsi-test/pracmdocr/planned/`.
- Dev stack: `data/dev/env.sh` (git-ignored) now also has `WEBHOOK_ALLOW_INSECURE_DEV=true`, a DEV-ONLY `pracroc`
  service key (raw key in `data/dev/pracroc-dev-service-key.txt`) and a dev `WEBHOOK_KEYS` entry.

## Interim measures (gaps to close)
- **Local dev vault** (Q-17): pracAI's vault now exists and works with `VAULT_MODE=pracai`; the local dev vault stays
  only for running this app alone. `VAULT_MODE=local_dev` stores identifier values MultiFernet-
  encrypted in `local_vault_entries` in this app's DB. DEV ONLY; production must use `VAULT_MODE=pracai` (default),
  where the vault step fails and retries until pracAI answers. Tokens from the local vault are not portable.
- `ai_extract_enabled` is stored but the pracAI extraction call (FLD-07) is not built.
- Doc-type codes differ from spec 05 s5 (D-19, Q-18).

## Not built
- Batches, rerun, PATCH job (changing retention after upload), PracHub party search for the data-principal request.
- `table_column` field rules; switching off built-in (system) rules (Q-20).
- pracAI extraction (FLD-07), conflict grouping across pages (FLD-08), box drawing, MOA/AOA/DIN letter/share
  certificate templates, ZIP export, `POST /api/events/party`.
- `ocr-worker` service in docker-compose; Dockerfile does not install `tesseract-ocr` yet.
- NFR performance targets are not measured (single synthetic page OCR: about 1-2 s on this host).

## Known gaps and gotchas
- Markdown edits are made on the masked text: a reviewer who saves an edit stores masked identifiers in that version
  (the engine version keeps the full text; exports of the new version stay masked where the engine had values).
- Field corrections do not rewrite the Markdown.
- On Windows, stopping the `npm run dev` shell leaves the Vite `node` process on 5371; stop it by PID
  (`Get-NetTCPConnection -LocalPort 5371`).
- Vite binds `127.0.0.1` explicitly (`vite.config.ts`), otherwise `localhost` may resolve to IPv6 only.
- PracAuth does not know the `pracmdocr` app key yet (Q-10); calling apps have no `/api/events/pracsi` receiver.
- Webhook targets must be https (Q-19): Docker-internal `http://<app>-api:8000` names are refused until decided.
- `docs/api-reference.md` / `docs/data-model.md`: `tools/gen_docs.py` rewrites only the generated sections between
  `<!-- generated:... -->` markers; the body shapes are hand-written.
- Only `eng` + `osd` traineddata on the host (Q-01). Optional engines not evaluated (Q-03).

## 2026-11-02: vault moved to PracSIVault
- pracAI is removed. `HttpVault` now calls PracSIVault (`SIVAULT_URL`, default 127.0.0.1:8340; `SIVAULT_SERVICE_KEY`
  issued with `python -m app.service_auth new pracmdocr vault` in PracSIVault). `VAULT_MODE=sivault` is the default;
  `pracai` is still accepted as the same mode. `PRACAI_URL` / `PRACAI_SERVICE_KEY` are used only when `PRACAI_URL` is set.
- AI extraction (FLD-07) has no AI service now; the Integrations screen shows "AI extract: not used".
- 136 tests pass (2 skipped), including a new check of the legacy fallback.

- 2026-11-20: Account menu, My profile, Account settings and dark mode added (pracappsdesign v1.17). Names and e-mail are changed
  by an administrator in PracAuth; dark mode follows only the `--pr-*` tokens, so any raw colour left in this app's own CSS
  shows light in dark mode.

- 2026-11-20 (prod1 PR-01, E2E1 D-J10-01): `PRACAUTH_TENANT_ID` is required outside `APP_ENV=local|test`; the API refuses to start
  without it (unset `APP_ENV` counts as production). Still open: a removed PracAuth grant keeps working until the access token
  expires (PracAuth `ACCESS_TTL`, 10 minutes by default); a live re-check needs a scoped PracAuth introspection credential
  (PracAuth spec 09, prod1 PR-01), not the PracAuth admin key.
