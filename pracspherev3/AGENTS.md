# PracSphere v3 monorepo: rules for every agent

These rules apply to every app and folder in this repository. Each app's own CLAUDE.md / AGENT.md adds
app-specific detail but can never relax a rule here.

## HARD RULE 1: Backend language

- **Go is allowed only in `PracAuth` and `Prac2FA`.** They are the platform's credential and MFA services.
- **Every other app's backend is Python (FastAPI).** No Go, Node/Express, Next.js API routes, or any other
  backend language or framework.
- **Every app has its own Python backend and its own database.** Apps do not share a backend process or a
  database; they talk to each other only over HTTP APIs.
- Never add a Go service, Go module, or Go file outside `PracAuth/` and `Prac2FA/`.

## HARD RULE 2: Frontend framework

- **Every app's frontend is Vite (React + TypeScript).** No Next.js, Create React App, Remix, or other
  frameworks for new or existing frontends.
- **Only exceptions: `pracSphere` (marketing site) and `pracIntern` may use a Next.js frontend.** The exception
  covers the frontend only; their backend logic must still be Python (FastAPI), not Next.js API routes or
  server actions that hold business logic.
- `praclegal` and `Prac2FA` are **not** exceptions: their frontends must be Vite. (The Go exception for
  `PracAuth` and `Prac2FA` covers the backend only.)
- New apps start on Vite from day one.
- **Exemptions (decided by Sai, 2026-10-30):**
  - `PracAuth`'s hosted sign-in pages, served as static HTML/JS from the Go binary, are allowed. They are part of
    the credential service, not a separate frontend. Keep them minimal and static; no new framework.
  - Desktop apps are exempt from the Vite rule: the `PracAutoDex` PySide6 GUI and the `PracWebTools` Tauri shell
    (its web UI inside the shell is still the Vite frontend; its backend is still Python).

## HARD RULE 3: Work is a checklist, never a pipeline

Every multi-step process in every Pracsphere app (work orders, incorporation, annual filing, event filings,
onboarding, cases, matters, audits, payroll runs, returns, any "stages" or "steps") is a **checklist**:

- Any step can be opened, worked on and completed in any order. Never lock or hide a step because an earlier
  step is not done, and never make the user click through steps to reach a later one.
- A completed step is shown in green (ticked box). Show progress as "n / total done", not "next action".
- Real ROC/legal work arrives out of order: papers come back late, jobs are picked up halfway, finished work is
  recorded after the fact, several steps run in parallel. The software records what is done; it does not
  impose an order.
- The only locks allowed are checks on the action itself, each shown with its reason:
  - evidence the step itself needs (a step that generates a document needs the document; an upload step needs
    the file; required inputs must be filled);
  - **maker-checker**: steps after a review (filing with the authority, closing) open only once a reviewer
    other than the preparer approves.
- Ordering between steps is guidance text at most ("usually done after ..."), never an enforced dependency.
  `depends_on`-style fields may be kept for display order only.

**Scope of Rule 3 (decided by Sai, 2026-10-30).** The checklist rule applies to *work processes* done by people.
It does not apply to:

- **Sales pipelines**, such as Praclead CRM deal/opportunity stages (a deal moves through stages by nature).
- **Machine automation runs**, such as `pracAuto` / `PracAutoDex` steps (a run executes its steps in order).
- **pracROC incorporation name-gate**: an incorporation stage that needs the approved name stays locked until
  the name is approved. This is an allowed evidence lock (the step needs its own input), shown with its reason.
- **PracLegal matter pipelines (decided by Sai, 2026-11-06)**: a matter can run several pipelines at once (legal notice,
  evidence, litigation...), each a checklist. Links between steps (finish-to-start, start-to-start, finish-to-finish,
  start-to-finish) are advisory warnings by default; a link blocks only when someone marks it **hard** as a legal
  prerequisite or an approval gate, and the blocking reason is shown. Approval gates are maker-checker.

Existing work-process pipelines are violations to convert, not patterns to copy.

## Applying the hard rules

- These are not preferences. Do not deviate because another stack seems faster or better suited.
- If a task cannot be done within these rules, stop and ask Sai before writing code.
- Do not "temporarily" introduce a forbidden stack, even for a prototype, script, or helper service.

## Accepted exceptions

| App | Exception | Scope and limits | Accepted |
|---|---|---|---|
| `PracDevOps` | API runs on the Docker host as a scheduled-task process, not in a container (database and web are in Docker) | Only because it must drive the host's Docker engine and repository. Python FastAPI + Vite as usual; no `docker.sock` mount. | 2026-11-01, build decision |
| `pracSI/pracAgentLite` | Tauri 2 desktop shell (Rust) on the system WebView2 | Only `pracSI/pracAgentLite/desktop/src-tauri`: one window, starting and stopping the local `pracagent gateway run` process (loopback, random per-launch key), reporting its state and log tail. No chat logic, model calls, database or PracSphere API logic in Rust. Chat UI is Vite + React + TypeScript and talks to the agent's local API itself. | 2026-11-05, user decision (a desktop app for PracAgent, like the Claude or ChatGPT desktop apps) |
| `PracBridge` | Tauri 2 desktop shell (Rust) on the system WebView2, plus a bundled Python agent (PyInstaller sidecar) | Only `PracBridge/desktop/src-tauri`: one window, tray icon (close to tray), start at Windows sign-in (user setting), one running copy, starting and stopping the local PracBridge agent (loopback API on 127.0.0.1:1462, random per-launch key), reporting its state and log tail; the agent's Windows service mode (`PracBridgeAgent`: read its status and per-start UI key, install / update / remove it by running the agent elevated through UAC); the Tauri updater (check PracBridge, install a release signed with Sai's key, restart). No Tally, sync, database or PracSphere API logic in Rust: the Python agent (`PracBridge/agent`) and the FastAPI backend hold it. UI is Vite + React + TypeScript and talks to the agent's loopback API itself. | 2026-11-15, Sai (desktop bridge like Suvit's, as a Tauri app) |
| `pracSI/pracBrowser` | Tauri 2 desktop shell (Rust) on the system WebView2 | Only `pracSI/pracBrowser/desktop/src-tauri`: window, tabs, WebView2 settings, downloads, IPC. No business logic, database or PracSphere API logic in Rust; that stays in the pracBrowser FastAPI backend. Browser UI is Vite + React + TypeScript. | 2026-10-30, user decision (lightweight government-site browser) |
| `praclegal` | Hard step links in matter pipelines (Rule 3) | Only links someone marks hard as a legal prerequisite or approval gate, with the reason shown; all other links are advisory. Pipelines run in parallel; closing one never closes the matter. | 2026-11-06, Sai |
| `pracSI/pracAgentLite` | Outside tool: a slimmed open-source agent (MIT) run as-is, including its upstream Node WhatsApp bridge (`scripts/whatsapp-bridge`) | Not a Pracsphere app backend, so hard rule 1 does not apply to its upstream code. Never write new Node (or other non-Python) code in it; Pracsphere additions are Python plugins and skills. Never name the upstream project in product text, docs or the agent's identity. | 2026-11-03, Sai |

## Known violations

Open (RULE 7, addresses):

- `PracDraftDesk`: partner / party rows in deed templates take `address` as one textarea (seen 2026-11-16 on the
  partnership deed); move to the structured address group fed from PracHub.

Resolved 2026-11-20 (RULE 7): `PracFinancials` company profile: registered office is `registered_address` (parts, `AddressFields`),
filled from the PracHub party; pracROC's companies feed sends the parts too.

Resolved 2026-10-30/31 (hard rules 1-2):

- `praclegal`: frontend is Vite + React Router behind nginx (was Next.js).
- `Prac2FA`: frontend is Vite behind nginx; admin session cookie logic moved to the Go API (Go backend stays, as allowed).
- `pracSphere` (marketing site): `/api/leads` handler moved to FastAPI (`pracSphere/backend/`); Next.js only rewrites to it.
- `pracIntern`: audited, no backend logic in Next.js (fully static; the internship form is a mailto: link).

Guard rails stay in force: in `pracSphere` and `pracIntern` (the only Next.js frontends allowed) never add backend logic in Next.js
API routes or server actions; any new violation must be listed here and migrated, not extended.

## Apps and registries

Every app has its own folder, backend, database and ports (`PORTS.md`). Cross-app contracts: `PLATFORM-CONTRACTS.md`;
pracSI suite: `pracSI/SUITE-CONTRACTS.md`. The registries below must list every app that applies to them.

| Group | Apps (folder) |
|---|---|
| Platform | `PracAuth` (Go), `Prac2FA` (Go backend), `PracHub`, `PracDevOps`, `pracSphere` (marketing site), `pracIntern`, `PracWebTools`, `PracOffice` (file workspace and file service), `pracappsdesign` (design system, not an app) |
| Compliance | `pracROC`, `PracGST`, `PracTax`, `PracVault`, `PracAudit`, `PracIPR`, `PracTDS`, `PracFEMA`, `PracLicenses` |
| Work, finance, support | `pracworkos`, `PracFinancials`, `PracCMA`, `PracBills`, `PracSupport`, `PracAcademy` (knowledge base and training), `PracExpenses` (employee expenses), `PracBridge` (+ Tauri desktop: Tally on client/staff PCs) |
| Business | `Praclead`, `praclegal`, `PracHRMS`, `PracPayroll`, `PracClientPortal`, `PracDraftDesk`, `PracFrontDesk`, `PracChat`, `PracTalent` (talent pool for future recruitment) |
| Automation | `pracAuto`, `PracAutoDex` (desktop GUI) |
| pracSI suite (`pracSI/`) | `pracAI`, `pracMDOCR`, `pracBrowser` (+ desktop shell), `pracAgentChromeEX`, `PracSIVault`, `pracAiSync`, `pracMCP`, `pracCrew` (the crew of AI agents), `pracAgentLite` (outside open-source agent build, host network; + Tauri desktop window), `pracMEM` (spec only), `pracskills` (skill library) |
| Not apps | `pracCaptha` (training utilities), `_apptemplate` (scaffold), `legacy/` (retired PracCA; PracSync retired 2026-11-15, its Tally bridge role is PracBridge's; pracfinance retired 2026-11-16, see `legacy/pracfinance/RETIRED.md`), `state/`, `testdata/`, `othermisctools/`, `logs/` (git-ignored run logs), empty placeholder folders, `pracSI/DevOpsScripts` (Sai's offline start/stop scripts) |

| Registry | File | Lists |
|---|---|---|
| Ports | `PORTS.md` | every app that listens on a port; folders without a port are named at the end |
| Docker stacks | `PracDevOps/backend/app/stacks.py` (`CATALOG`) and `master-refresh.ps1` (`$stacks`) | every app with a docker-compose file, in start order; keep the two lists identical |
| Launcher | `PracHub/backend/tools/sync_apps.py` (`ALIASES`, `API_PORTS`, `PUBLIC_FALLBACK`) | every app that serves `GET /api/manifest` |
| Sign-in grants | `PracAuth/scripts/govern.py` (`APPS`) | every app key that takes `app:<key>:<level>` grants |
| AI gateway | `pracSI/pracMCP/docker.env.example` and `backend/.env.example` (`UPSTREAMS`) | every app that serves `POST /api/mcp` (contract 9) |
| Design system | `pracappsdesign/scripts/sync.py` | every app frontend that carries the tokens and shell |
| Internship catalogue | `pracIntern/src/data/apps.ts` | the products shown on the intern site |

`state/pracdeploy.py` is superseded by PracDevOps; do not add apps to it.

## Onboarding a new app

Do all of these (or write down why one does not apply) before calling an app onboarded. Sai adds Cloudflare routes himself;
list the hostname and port for him instead.

1. **Compose**: `docker-compose.yml` publishing only on `127.0.0.1`, API joined to the external `pracsphere` network with
   alias `<appkey>-api` (container port 8000 unless `PORTS.md` says otherwise), `docker.env.example` for the secrets.
2. **`PORTS.md`**: a block entry and a Docker-stacks row (web, dev, API, worker, db).
3. **PracDevOps**: add the stack to `CATALOG` in `PracDevOps/backend/app/stacks.py`. Set its idle shutdown there: `power="always_on"` when other apps
   depend on it being up, otherwise the default (stopped after `idle_min` minutes unused, started again on the next
   visit), and `needs=(...)` for the on-demand apps it calls directly (decided by Sai, 2026-11-04).
4. **`master-refresh.ps1`**: add the same stack to `$stacks`, in the same position.
5. **PracHub**: add the alias to `ALIASES` in `PracHub/backend/tools/sync_apps.py` (plus `API_PORTS` when the API is not on 8000
   and `PUBLIC_FALLBACK` when it is not on the `pracsphere` network).
6. **PracAuth**: register the app key in `PracAuth/scripts/govern.py` (`APPS`) and grant the first admin
   (`app:<key>:admin`); the app checks `app:<key>:<level>` on every request.
7. **pracMCP**: add `<key>|<Name>|http://<key>-api:8000/api/mcp` to `UPSTREAMS` in both `.env.example` files of `pracSI/pracMCP`.
8. **`/api/manifest`**: serve it (contract 3), with `"mcp": {"url": "/api/mcp", "transport": "streamable-http"}` once step 9 exists.
9. **`/api/mcp`**: read-only tools first, through the vendored `prac_mcp` SDK (copy from `pracSI/pracMCP/sdk/prac_mcp`), the
   person's PracAuth token, a data class and `min_level` on every tool, tests, and an entry in
   `pracSI/pracMCP/docs/tools-by-app.md`. Client-facing apps expose staff-side tools only, never client credentials.
10. **Design system**: `python pracappsdesign/scripts/sync.py check`, then `sync <App>`.
11. **Docs set**: the folder layout in `PLATFORM-CONTRACTS.md` ("Folder layout to create for each app"): README, CLAUDE.md,
    AGENT.md, `ai-context/`, `spec/`, `docs/`, ending with the stack hard-rule block.
12. **`pracIntern/src/data/apps.ts`**: add the product to the catalogue (if it is a product).
13. **Cloudflare route** (Sai): `<host>.db2.in` to `127.0.0.1:<web port>`, and add the origin to PracAuth's allowed return origins.
14. Tests for every backend you touched, one commit per step; update `PORTS.md` and `PLATFORM-CONTRACTS.md` if a contract changed.

## RULE 4: One design system (pracappsdesign)

Decided by Sai, 2026-11-03, so the suite's look stays stable when several people and agents work on it.

- The unified PracSphere design system lives in `pracappsdesign/` (tokens, antd theme, primitives, AppShell,
  `DESIGN.md`). Read `pracappsdesign/DESIGN.md` before building or changing any screen.
- **Edit only `pracappsdesign/src/`.** Every app copy is verbatim and is never edited in the app: `tokens.css`,
  `theme.ts`, `components.css`, `shell.css`, `components/shell/*`, and praclegal's `frontend/web/pages/suite-tokens.css`.
- **Never clear drift by deleting or reverting an app's copy.** If an app copy holds something worth keeping, fold it
  into `pracappsdesign/src/`, add a line to `pracappsdesign/CHANGELOG.md`, then sync. Before syncing over a copy,
  check the app's code does not use a class the sync would remove (the 2026-11-03 `.pr-sider` breakage).
- `.pr-sider` (antd `Layout.Sider` on navy) is canonical in `components.css`. Do not remove it while any app's
  `AppLayout` uses `className="pr-sider"`; retire it per app as the app moves to `AppShell`.
- **Before every commit that touches a frontend or `pracappsdesign/`:**
  `cd D:\pracspherev3; python pracappsdesign\scripts\sync.py check` must report `0 file(s) drifted`.
  To fix drift: `cd D:\pracspherev3; python pracappsdesign\scripts\sync.py sync <App>` (or `pracSI/<App>`, or `--all`).
- New apps start from `_apptemplate` (AppShell, tokens, theme, `components.css`) and keep their web UI where
  `sync.py` finds it: `<App>/frontend`, `pracSI/<App>/frontend`, or an entry in `EXTRA` in `sync.py`.
- No raw hex colours or raw Tailwind palette classes in app code; use the `--pr-*` tokens and `StatusTag`.
- **Every data table has S.No, sort and filters** (Sai, 2026-11-12): use `DataTable` from `components/ui` (copied from
  `pracappsdesign/src/ui/DataTable.tsx`) instead of antd `Table`. Exceptions are only those listed in `DESIGN.md`
  section 6, "Every data table", with a comment at the table. A list without them is a bug.
- Apps not yet on the system (`sync.py check` lists them) build every new or changed screen to `DESIGN.md`; moving
  them onto the system is tracked in `pracappsdesign/README.md` open items.

## RULE 5: Every app carries the standard doc set

Decided by Sai, 2026-11-03.

- Every app (top-level and `pracSI/*`) has: `CLAUDE.md`, `AGENT.md` (or `AGENTS.md`), `README.md`;
  `spec/` from `00-SPEC-INDEX` (new apps: `00` to `09`, ending `09-OPEN-QUESTIONS`); `ai-context/00` to `04`
  (summary, architecture map, glossary, status and known gaps, decisions log); `docs/architecture`, `api-reference`,
  `data-model`, `runbook`, `setup`, `testing`, plus `authentication` when it signs in through PracAuth and
  `security-and-privacy` when it holds secrets or personal data; `docs/design-screens/README.md` for a web UI.
- Each app's `CLAUDE.md` and `AGENT.md` has a "Design system" section pointing to `pracappsdesign/DESIGN.md`.
- New apps copy `_apptemplate`, which carries the whole set, and fill its `<AppName>` placeholders before the first
  commit.
- Docs change with the code, in the same commit: routes to `api-reference`, models and migrations to `data-model`,
  screens to `design-screens`, decisions to `ai-context/04`, gaps to `ai-context/03` and the spec's open questions.
- Never delete, empty or rewrite another app's docs to make a check pass.
- **Before every commit:** `cd D:\pracspherev3; python check-app-docs.py` must report `0 app(s) with gaps`.
- The root `CLAUDE.md` and `AGENT.md` carry the same rules (`AGENTS.md` is a copy of `AGENT.md`); change them together.

## RULE 6: One commit per change, not per tweak

Decided by Sai, 2026-11-10.

- A feature or fix and its minor follow-ups (layout tweaks, defaults, colours, wording, small review fixes) go in
  **one** commit. Do not push a separate commit for each small adjustment.
- While the change is still being worked on, fold follow-ups into it before pushing. Once it is pushed, collect any
  further minor tweaks and push them together as one follow-up commit.
- Separate commits only for genuinely separate changes: another feature, another app, or a step that the onboarding
  list asks to be committed on its own.
- Never rewrite history that is already on `main` (no force-push) to combine commits; ask Sai first.

## RULE 7: Addresses are structured, never one text block

Decided by Sai, 2026-11-16 (TravelNext partnership deed: partner addresses came into PracDraftDesk as one textarea).

- An address is never captured, stored or passed between apps as a single free-text block. Every address form and
  every API carries these fields:
  `line1` (house / flat / plot no., floor, building), `line2` (street, colony, area), `locality` (village / town /
  VTC, post office), `city`, `district`, `state` (`state_code` + name, GST state code list), `pincode` (6 digits,
  validated), `country` (default `IN`), plus `kind` (residential, permanent, registered_office, principal_place,
  business, correspondence) and `is_primary`.
- PracHub's party master is the source of truth (`addresses[]` on the party, same field names). Other apps pick the
  party and read its structured address; they do not keep their own copy as text.
- One-line or multi-line text is only ever **produced** from the parts, at render time (deeds, letters, forms,
  exports), in a fixed order: line1, line2, locality, city, District: district, state - pincode. Templates may ask for
  `address` (formatted) or the parts (`address.city`, `address.pincode`, ...), e.g. Form No. 1 and Form 94 need them
  separately.
- Where a document needs a wording the parts cannot give, the user edits the rendered document, not the stored address.
- Existing textarea address fields (PracDraftDesk partner rows and others) are known violations: replace them with the
  structured group when the screen is next touched, and list them in "Known violations" until then.

## RULE 8: JSON export and import on every table and form

Decided by Sai, 2026-11-16 ("wherever there is a table or form, a JSON export and JSON import engine").

- **Every data table** exports JSON and CSV (beside Excel) and imports JSON. **Every form that records data** (a record's
  create / edit form, settings) exports its record as JSON and fills itself from a JSON file. Nothing is saved by a form
  import until the person saves.
- **Reports export only**: JSON or CSV (and Excel), never an import. A report is any read-only view worked out from
  records (statements, summaries, pivots, analysis, registers printed for filing).
- One file shape across the suite, so a file from one screen or app can be read by another:
  `{"format": "pracsphere.json", "version": 1, "kind": "<what>", "exported_at": "<ISO>", "count": n, "rows": [...]}` for a
  table, `"record": {...}` for a form. Import also takes a bare array of objects or one object. A file of another `kind`
  is refused with its kind named.
- Build it with the engine in `pracappsdesign/src/ui` (DESIGN.md section 6, "JSON export and import"): `DataTable` gives
  Excel, CSV and JSON export on its own and "Import JSON" with `jsonImport={{ onImport }}`; `JsonPort` is the form's
  JSON / Import JSON pair; `jsonio.ts` holds the file shape, CSV writer, readers and `mergeKnown` (a form takes only the
  fields it knows). Plain grids that are not `DataTable` (entry sheets) use the same helpers.
- Import rules: rows are checked and added through the app's own API (its permissions and validation apply); ids from
  another firm are not trusted, so records are matched by name or code; a row that is already there (same name or code)
  is left as it is; the message names every row that failed. Bulk paths that are all-or-nothing stay so.
- Action dialogs (approve, refuse, pay, move, delete with a reason) are not record forms and need no JSON.
- Tables that hold secrets (tokens, keys) keep no export; staff lists with personal data may leave it off, with a comment.
- Status (2026-11-17): wired fully in the ten apps on `DataTable` (PracExpenses, PracCMA, PracFinancials, PracAcademy,
  PracOffice, PracFrontDesk, PracBridge, PracTDS, PracPayroll, PracBills). Apps not yet on `DataTable` are open items in
  `pracappsdesign/README.md` (item 9): their tables move to `DataTable` and get the same wiring.
