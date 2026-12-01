# Decisions Log

Newest last. Format: ID, decision, reason, consequence. Licences are listed for every dependency added.

- **D-01 Separate pracSI app** (Sai, 2026-10-30, SUITE-CONTRACTS): PracAgent for Chrome is its own app with its own
  FastAPI backend and PostgreSQL. app_key `pracagent`; ports web 5390, Vite dev 5391, API 8390, DB 6391.
- **D-02 Stack by hard rule**: backend FastAPI + SQLAlchemy 2 + Pydantic v2 + Alembic + PostgreSQL 16 (all MIT/BSD/
  PostgreSQL licence); console Vite + React 19 + TypeScript + Ant Design 6 + TanStack Query (MIT), copied from
  `_apptemplate`. No Node backend: the extension talks only to the FastAPI backend.
- **D-03 Human steps are a step type.** `human` with `kind` captcha/otp/dsc/submit/payment/other. Reason:
  SUITE-CONTRACTS section 5. Consequence: the linter and a test enforce it for every playbook; no override flag.
- **D-04 Checklist runs.** Run steps are a checklist with retry and "done by hand"; order is guidance. Reason: repo
  hard rule 3. Consequence: no `depends_on`/`next` in the playbook format.
- **D-05 Values never at rest in the extension.** Settings in `storage.local`; session + run pointer in
  `storage.session`; values in memory for one step. Reason: DPDP, shared office machines.
- **D-06 Pairing through the console** (`externally_connectable`) instead of `chrome.identity.launchWebAuthFlow`.
  Reason: keeps the permission list to four and reuses the console's PracAuth sign-in. Consequence: the console
  needs an `/extension/connect` page; the extension id must be pinned for production (Q-01).
- **D-07 Plain multi-entry Vite build for the extension, no MV3 plugin.** `vite.config.ts` builds the side panel and
  options pages and the module service worker and copies `manifest.json`; `vite.content.config.ts` builds the
  content script as one IIFE. Reason: three entries do not justify a plugin; `@crxjs/vite-plugin` (MIT) was
  considered and is the fallback if HMR in the side panel becomes important. Licences: vite (MIT),
  @vitejs/plugin-react (MIT), typescript (Apache-2.0), vitest (MIT), @types/chrome (MIT).
- **D-08 Ant Design 6 in the side panel too.** Reason: one look across console and extension, matches the suite.
  Licences: antd (MIT), @ant-design/icons (MIT), react / react-dom (MIT). Consequence: the side-panel bundle is about
  0.6 MB minified; acceptable for an extension (loaded from disk). MV3 CSP allows antd's injected styles.
- **D-09 Portal host list in one place.** `backend/app/portals.py` is the source; `extension/manifest.json` must
  equal it (tests on both sides). Payment-gateway hosts and localhost (emSigner) are excluded on purpose.
- **D-10 Playbooks served by this backend to pracBrowser** (`GET /api/playbooks`, scope `playbooks`).
  Reason: SUITE-CONTRACTS section 5. pracBrowser stops at every `human` step.
- **D-11 Results by webhook only.** PracAgent never writes to source apps; calling apps receive
  `POST /api/events/pracsi` and own the write (PracROC `filing_references`).
- **D-12 PII by vault token, revealed per step** through pracAI with purpose and run id; `reveal_records` audit.
- **D-13 Pacing floor 1000 ms**, default 1000-3000 ms, clamped in the extension, the backend settings and the
  playbook linter.
- **D-14 Placeholder model only in the scaffold** (`portals`), so `0001_initial_schema` has an app table. Domain
  tables arrive with the build as new revisions; `0001` is not edited after it ships.
- **D-15 First build slice (2026-10-30).** Domain tables in Alembic `0002_agent_domain`; `integrations` table holds the
  calling apps' base URLs (spec 03 called it `source_connections`; renamed because it is also the only source of
  webhook targets). Published versions are immutable in the service layer (no PostgreSQL trigger yet); `verified_*`
  metadata may still be recorded on a published version.
- **D-16 Dev build with the local mock portal.** `npm run build:dev` writes `extension/dist-dev` from `manifest.json` +
  `manifest.dev.json`: it adds only `http://127.0.0.1:8393/*` (host_permissions + content script matches) and a public
  `key` that pins the dev extension id `pkbcpabdondncefckalgcmibaccccehd` (no private key kept; none needed for
  unpacked loading). `npm run build` / `dist/` is exactly `manifest.json` (tests on both). The backend knows the `mock`
  portal only with `DEV_MOCK_PORTAL=true`. No extra extension permission was added. Reason: an e2e must never touch a
  real government portal (AGENT.md) yet must load the real extension.
- **D-17 Side panel drives the run; the service worker only pairs.** MV3 workers stop when idle, so the runner lives in
  the side panel (`lib/runner.ts`), state on the server, pointer in `chrome.storage.session`. The panel finds the
  portal tab by the active tab or, failing that, the most recent tab on a listed host (no `tabs` permission needed).
- **D-18 Field outcomes carry no value hashes.** Spec 03 suggested `value_sha256`; a SHA-256 of a PAN or mobile is
  brute-forceable, so step outcomes record the outcome only.
- **D-19 Interim extension session auth.** `Bearer pae_<token>` (SHA-256 stored) acts as the paired person at the level
  their user row had; minting needs a console (PracAuth) token. Human steps and "done by hand" accept a person only.
- **D-20 Dev stack ports** (all 127.0.0.1, dev only, SUITE-CONTRACTS block 83x9x): mock portal 8393, fake PracAuth
  8394, fake PracHub 8395, fake pracAI vault 8396, fake PracROC receiver 8397. No new dependency: Playwright (Apache-2.0)
  is used from the system Python only for `frontend/e2e/smoke.py`, as in pracMDOCR/pracAI.
- **D-21 AI agent mode (MCP bridge) inside this extension** (Sai, 2026-11-02: "it should be in pracAgentChromeEX";
  design inspired by noemica-io/open-claude-in-chrome, MIT). Agents (Claude Code, Codex, pracAI) drive the user's own
  Chrome through MCP tools with the Claude-in-Chrome names. Parts: `agent-host/` (Python stdlib only: native host
  `in.db2.pracagent` + stdio MCP server `pracagent-mcp`, joined by a per-user named pipe with an HMAC key; no port, no
  DB; masked JSONL audit in `%LOCALAPPDATA%\PracAgent\audit`) and `extension/src/agent/` (service-worker bridge, CDP
  tools, on-demand `agent-content.js`, side-panel card). Consequences: (1) required permissions grow by `tabs`,
  `tabGroups`, `debugger`, `nativeMessaging`, `alarms`, `notifications` (the permission prompt changes; tests updated);
  (2) sites beyond `PORTALS` only through `optional_host_permissions` `http(s)://*/*`, granted by the user's click;
  host_permissions and content_scripts stay = `portals.py`; (3) off by default, the side-panel switch is the kill switch,
  only tabs in the "PracAgent" tab group are driven; (4) the human-step guard (`src/agent/guard.ts`, lists in
  `guard-lists.json`) refuses captcha / OTP / password entry everywhere, payments everywhere (bank and gateway pages
  entirely), and DSC / final submit / Enter-that-submits on protected hosts (`*.gov.in`, `*.nic.in`, ...) with
  `WAITING_FOR_HUMAN`; no override; `javascript_tool` off by default and never on protected hosts; (5) not taken from the
  reference: humanised input / stealth, recording, code-mode sandbox. No Node backend: the reference's Node host is
  rewritten in Python (repo hard rule 1). Licences added: none at runtime; jsdom (MIT) dev-only for tests.
- **D-22 Executor for PracSIVault leases, 2026-11-02** (Sai: `pracSI/CLAUDE.md` rule 5 amended the same day).
  This app becomes the second executor (with pracBrowser) for PracAgent's single-use credential lease. Shape: a run
  carries `credential_lease` (on `POST /api/runs` or `POST /api/runs/{id}/credential-lease`) only when its playbook
  declares `login.fields` {username, password} (the shared `pracagent.playbook/1` `login` block). The backend holds the
  lease in process memory only (no DB column, no crypto helper exists in this app, and a 10-minute capability does not
  need to survive a restart), bound to the run and its person. On the portal's login page the person presses "Fill
  sign-in from vault"; the side panel calls `POST /api/runs/{id}/login/credential` (extension session only), the
  backend redeems once with its `redeem` key (`SIVAULT_URL`, `SIVAULT_SERVICE_KEY`) and returns username +
  password + the playbook's `login.fields` with `no-store`; the content script (`exec.login` -> `fillLogin`) types them
  into those two boxes only (password target must be `input[type=password]`) and wipes them. It never clicks sign-in:
  captcha/OTP and sign-in stay with the person. Every other password fill stays refused (linter + executor). A
  credential whose vault `portal`/`login_url` is not the run's portal is discarded. Refusals (403/404/409/410) give
  424 `credential_lease_refused`; the run is unchanged and the person signs in. Audit `credential.lease_attached`,
  `credential.lease_redeemed`, `credential.lease_failed` with ids/codes only. Chosen over redeeming in the extension
  (the `redeem` key must never ship in a Chrome extension) and over storing the lease encrypted (no need, and less to
  leak). Trigger is a person's click, not automatic, so the person sees the login page before anything is typed.

- 2026-11-20 (Sai): Account menu from pracappsdesign (My profile, Account settings, Theme, Sign out last) and dark mode, as in every
  AppShell app. Profile and password stay in PracAuth: `/api/auth/account`, `/api/auth/password`, `/api/auth/sessions`,
  `/api/auth/logout-all` pass the person's own token through, so PracAuth's password policy and rate limits apply.

- 2026-11-20 (prod1 PR-01): tenant pin required. Outside `APP_ENV=local|test` the API refuses to start when
  `PRACAUTH_TENANT_ID` is empty, because the tenant check is skipped when it is empty (E2E1 D-J10-01). Per-request
  introspection was not turned on: it needs the PracAuth admin key in every app, which is a larger risk than the 10-minute token lifetime.
