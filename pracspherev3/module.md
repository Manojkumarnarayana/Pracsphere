# PracSphere v3: modules and apps

Last updated 2026-11-05 by gap1 P0-01 to P0-09, P1-01, P1-02, P1-03, P1-04, P1-05, P1-06, P1-07, P1-08, P1-09, P2-01, P2-02, P2-03, P2-04, P2-05, P2-06, P2-07, P2-08, P2-09, P2-10, P2-11, P2-12, P2-13, P3-01, P3-02, P3-03, P3-04 and P3-05: PracWebTools; pracfinance; pracworkos; PracSupport; pracAuto, PracAutoDex; pracROC, pracfinance, PracSync, pracAI, pracAgentLite (every AI call through pracAI); PracTax, PracGST; PracVault, PracSync, PracDevOps; pracSphere, PracAuth, pracROC, Praclead, pracAgentLite, PracIPR, PracTDS, PracFEMA, PracLicenses; PracHub (engagement master and service catalogue, P1-01); P2-13 (docs drift): Prac2FA, pracSphere, pracIntern, PracLicenses, pracROC; pracROC (transaction flows, P2-03); PracDraftDesk, pracROC, PracLicenses (P2-07); praclegal (P2-10); P1-03 (client portal feeds, document requests): PracClientPortal, PracTDS, PracFEMA, PracIPR, PracLicenses, PracVault; P1-04 (notice register, notifications): PracHub, PracGST, PracTax, PracAudit; P1-06 (communications): PracHub, PracClientPortal, pracworkos, pracROC, pracfinance, PracGST; P1-09 (data governance): PracHub, PracIPR, PracTDS, PracFEMA, PracLicenses, PracAudit, Praclead, pracSphere, PracSupport, PracVault; P1-07 (compliance engine): PracHub, PracGST, PracTax, PracTDS, PracFEMA, pracROC, pracworkos; P1-02 (lead → engagement → job → invoice lifecycle): Praclead, PracHub, pracworkos, pracfinance, pracROC; P1-08 (federated search): PracHub, pracROC, PracGST, PracTax, PracVault, pracworkos, PracAudit, praclegal; pracfinance (acceptance of the 20 sub-apps, P2-09); PracSupport (generated registers hidden, P2-11); P3-03 (new app PracTrade): PracTrade, PracHub (compliance engine TRADE-* rules), registries; PracGST (compliance depth, P2-01); P2-02 (income-tax depth): PracTax; P2-08 (bulk imports, client 360, practice dashboard): PracHub, PracVault, pracworkos, pracfinance; P2-05 (practice templates, timesheets, capacity, work-to-billing): pracworkos, PracHub, pracfinance, PracHRMS (read only); P3-03 (new app PracTrade): PracTrade, PracHub (compliance engine TRADE-* rules), registries; PracGST (compliance depth, P2-01); P2-02 (income-tax depth): PracTax; PracNGO (new app, P3-01); gap1 P1-05 (ownership overlaps, Rule 3): pracROC, PracAudit, PracIPR, pracfinance, PracSupport, pracworkos, PracHub, PracSync; PracGST (compliance depth, P2-01); P2-02 (income-tax depth): PracTax; P2-12 (fresher end-to-end acceptance): PracHub, pracROC, PracGST, PracTax; P2-04 (audit programmes, sampling, evidence, quality review): PracAudit; P3-03 (new app PracTrade): PracTrade, PracHub (compliance engine TRADE-* rules), registries; PracGST (compliance depth, P2-01); P2-02 (income-tax depth): PracTax; P2-08 (bulk imports, client 360, practice dashboard): PracHub, PracVault, pracworkos, pracfinance; P2-05 (practice templates, timesheets, capacity, work-to-billing): pracworkos, PracHub, pracfinance, PracHRMS (read only); P3-03 (new app PracTrade): PracTrade, PracHub (compliance engine TRADE-* rules), registries; PracGST (compliance depth, P2-01); P2-02 (income-tax depth): PracTax; PracNGO (new app, P3-01); P2-06 (training, performance, timesheets link, capacity, labour hooks, availability feed): PracHRMS, pracworkos (read-only feed); P3-02 (new app PracLabour, EPF / ESIC / labour law): PracLabour, PracHub (compliance engine LAB-* rules), registries; P3-05 (new app PracSEBI, SEBI-regulated entities): PracSEBI, PracHub (compliance engine SEBI-* rules), registries; P3-04 (new app PracIBC, insolvency): PracIBC, PracHub (compliance engine IBC-* rules), registries

What every app in `D:\pracspherev3` does, what each sidebar item opens, how each app governs its data, and which services it runs and calls.

Compiled on 2026-11-04 from each app's code (sidebar and nav files, routers, models) and its docs (`README`, `ai-context/`, `docs/`, `spec/`), plus `PLATFORM-CONTRACTS.md`, `PORTS.md` and `pracSI/SUITE-CONTRACTS.md`. Where something wasn't found in code or docs, it says so. **Code changes faster than this file, so treat it as a snapshot.**

---

## 1. App index

| Group | App | Host | One-line purpose |
|---|---|---|---|
| Platform | **PracAuth** (Go) | auth.db2.in | Sign-in, passwords, sessions, app grants `app:<key>:<level>` |
| Platform | **Prac2FA** (Go API) | 2fa.db2.in | MFA factors, OIDC provider, SSO, SCIM, federation |
| Platform | **PracHub** | app.pracsphere.com / hub.db2.in | Signed-in home, party master, app catalogue, entitlements, activity feed |
| Platform | **PracDevOps** | — | Deploy, back up and restore every Docker stack; git |
| Platform | **pracSphere** (Next.js) | pracsphere.com | Public marketing site + lead intake |
| Platform | **pracIntern** (Next.js) | intern.pracsphere.com | Internship and product-catalogue site (static) |
| Platform | **PracWebTools** | tools.db2.in | 125 CA/CS utility tools (PDF, OCR, GST, bank, tax…); web + desktop |
| Platform | pracappsdesign / _apptemplate | — | Design system / new-app scaffold (not apps) |
| Compliance | **pracROC** | pracroc.db2.in | MCA/ROC compliance: entities, filings, incorporations, registers, meetings, XBRL, DSC |
| Compliance | **PracGST** | gst.db2.in | GST registers, GSTR-1/3B workings, 2B reconciliation, returns tracker |
| Compliance | **PracTax** | tax.db2.in | Income-tax computation, advance tax, ITR tracker, notices, calendar |
| Compliance | **PracVault** | vault.db2.in | Client document store + government-portal logins and job queue |
| Compliance | **PracAudit** | audit.db2.in | Audit engagements, client risk, regulatory notices, DSC, knowledge base |
| Compliance | **PracIPR** | ipr.db2.in | Trademarks, patents, designs, copyright; deadlines and journal watch |
| Compliance | **PracTDS** | tds.db2.in | TDS/TCS deductors, challans, deductions, quarterly statements |
| Compliance | **PracFEMA** | fema.db2.in | FEMA/RBI transactions and filings (FC-GPR, FC-TRS, ODI, ECB, FLA, APR) |
| Compliance | **PracLicenses** | licenses.db2.in | Business licence register, obligations, renewals, playbooks |
| Compliance | **PracNGO** | ngo.db2.in (route pending, gap1 P3-01) | Trusts, societies, Section 8 companies: 12AB/80G/FCRA/CSR-1 registrations, donors and 10BD, FCRA separation, grants and UCs, annual checklist |
| Compliance | **PracTrade** | trade.db2.in (route pending, Sai) | Import / export: IEC and annual update, shipments and documents, RoDTEP / drawback claims, AA / EPCG export obligation (gap1 P3-03) |
| Compliance | **PracLabour** | labour.db2.in (route pending, Sai) | EPF, ESIC and labour law for client establishments and the firm's own: wage imports or the PracHRMS feed, ECR / ESIC files, minimum wages, bonus, gratuity, CLRA, registers, inspections (gap1 P3-02) |
| Compliance | **PracIBC** | ibc.db2.in (route pending, Sai) | Insolvency engagements under the IBC 2016: CIRP, liquidation and voluntary liquidation timelines, claims by creditor class, CoC voting shares and meetings, resolution plans, estate and the s.53 distribution, filing checklists (gap1 P3-04) |
| Compliance | **PracSEBI** | sebi.db2.in (route pending, Sai) | SEBI-regulated entities: LODR calendar and filing checklists, RPT approvals, insider list and append-only SDD, trading windows, PIT and SAST disclosures, investor grievances, composition checks (gap1 P3-05) |
| Work / finance / support | **pracworkos** | workos.db2.in | Office and personal work OS: jobs, tasks, projects, tickets, workspaces |
| Work / finance / support | **pracfinance** (20 apps; retired to legacy/ 2026-11-16) | fin.db2.in | Accounting suite: ledger, bank, billing, payables, assets, close, financials, AutoMate… |
| Work / finance / support | **PracSupport** | support.db2.in | ITSM, client/employee portals, delivery/agile, DevOps, observability |
| Business | **Praclead** | lead.db2.in | CRM, sales pipeline, marketing integrations, revenue governance |
| Business | ~~PracSync~~ (retired 2026-11-15, `legacy/PracSync`) | - | Replaced by **PracBridge** (bridge.db2.in): desktop bridge to Tally with approved write-back |
| Business | **praclegal** | legal.db2.in | Legal practice: clients, matters, hearings, court diary, drafting |
| Business | **PracHRMS** | hr.db2.in | Staff master, attendance, leave, payroll, claims, grievances, visitors |
| Business | **PracClientPortal** | portal.db2.in | Client-facing portal over the other apps' feeds |
| Business | **PracDraftDesk** | draft.db2.in | Non-litigation drafting: templates, drafts, review, register |
| Automation | **pracAuto** | — | Chrome extension: portal logins from the PracVault job queue |
| Automation | **PracAutoDex** | — | Desktop "Automation Studio" (PySide6 + Playwright) |
| pracSI | **pracAI** | ai.db2.in | Shared AI engine; the only app that calls a model |
| pracSI | **pracMDOCR** | ocr.db2.in | Local OCR and field extraction with human review |
| pracSI | **pracBrowser** | browser.db2.in | Headless portal jobs + Windows government-portal browser |
| pracSI | **pracAgentChromeEX** | agent.db2.in | Chrome extension that fills portal forms from PracSphere data |
| pracSI | **PracSIVault** | sivault.db2.in | pracSI vault: credentials, PII tokens, single-use leases |
| pracSI | **pracAiSync** | aisync.db2.in | Syncs skills, memory and vault directory to AI agents |
| pracSI | **pracMCP** | mcp.db2.in | The single MCP gateway between AI agents and the apps |
| pracSI | **pracAgentLite** | — | Slim open-source agent (CLI/Telegram/Email) |
| pracSI | pracMEM / pracskills | — | Shared memory (spec only) / skill library |

Hosts marked "proposed" in the app docs aren't confirmed yet. Ports are listed in each section and in `PORTS.md`.

---

## 2. Platform-wide data governance and shared services

These rules apply to every app. They come from the root `CLAUDE.md` and `PLATFORM-CONTRACTS.md`.

### 2.1 Stack and isolation
- **Each app has its own Python FastAPI backend and its own database.** The exceptions are the Go backends of PracAuth and Prac2FA, and the shared pracfinance backend that serves its 20 sub-apps.
- **Apps never share a database.** They talk to each other only over HTTP.
- Frontends are Vite + React + TypeScript. pracSphere and pracIntern may use Next.js, but with no backend logic in Next.js.
- Everything listens on `127.0.0.1` and is published only through Cloudflare routes.
- Conventions: UUID keys; `timestamptz` in UTC; money as `NUMERIC(18,2)` INR; financial year April–March.
- Indian identifiers (PAN, GSTIN, TAN, CIN, LLPIN, DIN) are validated on the server. **Aadhaar is stored masked (last 4 digits) unless a spec says otherwise.**

### 2.2 Identity and access
- **PracAuth is the only sign-in.** Its hosted page is at `auth.db2.in`, with MFA through Prac2FA.
- **Access is the grant `app:<app_key>:<admin|manager|member|viewer>`.** No grant means `403 app_access_denied`. `platform:admin` is break-glass.
- PracHub stores subscriptions and **writes** the grants; each app trusts only the grant.
- **Disabling a user in PracAuth revokes every session.** pracSI credentials minted from a sign-in (extension sessions, desktop devices, MCP connections) end with it.
- Client users of PracClientPortal sit in a **separate PracAuth tenant** (`pracsphere-clients`).
- **App-to-app calls** use `X-Prac-Service-Key`, stored as SHA-256 hashes in each app's `SERVICE_KEYS` and scoped:
  - `events`, `portal`, `staff`, `documents`, `finance`, `hrms`, `signals`;
  - for PracHub: `parties:read|write`, `events:write`, `search:read`, `engagements:read|write` (contract 10), `notices:read|write` (contract 12, gap1 P1-04).

  Keys live only in the git-ignored `.env.docker`.

### 2.3 Cross-app contracts (owned by PracHub)
| # | Contract | What it means |
|---|---|---|
| 1 | **Party master** | One record per legal person, held in PracHub. Apps store a `party_id` plus a cached snapshot and create parties only through the Hub API. Hub webhooks `party.created`, `party.updated` and `party.merged`; on a merge, apps re-point their records and never merge business data automatically |
| 2 | **Activity events** | Every app writes its own audit row **and** an outbox row in the same transaction as the change. A sender posts them to `PracHub /api/events/ingest`. **PracAuth's hash-chained log remains the security audit source of truth** |
| 3 | **App manifest** | Every app serves a public `GET /api/manifest` (nav, levels, portal feeds, MCP). PracHub registers apps from it and polls `/api/health` |
| 4 | **Entitlements** | Subscriptions live in PracHub, which writes the PracAuth grants |
| 5 | **Client portal feeds** | `GET <app>/api/portal/parties/{party_id}/{feed}` with a `portal` service key, the tenant, and on-behalf-of headers. Only records a staff member marked client-visible are sent, never staff notes. Off unless `PORTAL_ENABLED` |
| 6 | **Documents** | Final client documents go to **PracVault** (`POST /api/service/parties/{party_id}/documents`, Idempotency-Key). There is no second document store. Payslips stay in PracHRMS |
| 7 | **Staff master** | PracHRMS owns employees, and other apps reference `employee_id` |
| 8 | **Portal logins and job queue** | Owned by PracVault. pracAuto and PracAutoDex use per-person agent tokens, which re-check the person's PracAuth grant on every call (gap1 P0-08). **PracVault (PracSphere vault) and PracSIVault (pracSI vault) never read or sync each other** |
| 9 | **MCP tools** | Apps serve `POST /api/mcp` with the person's own PracAuth token. Each tool declares a data class and a min level. Human steps (CAPTCHA, OTP, DSC, submit, payment) are never tools. Agents reach the tools only through **pracMCP** |
| 10 | **Engagement master and service catalogue** (gap1 P1-01) | One engagement per agreed piece of client work, held in PracHub next to the party master: party, services from the firm's catalogue, scope, fees, billing mode, owner, reviewer, dates, client authorisation (a PracVault document id). Stable ids `party_id`, `engagement_id` (PracHub) and `job_id` (pracworkos `office_jobs.id`): apps reference them and never copy scope or fees. Apps register their jobs, filings, documents and invoices with `POST /api/engagement-links` (service key `engagements:write`, idempotent, one engagement per record). Setup is a Rule 3 checklist with maker-checker reviewer approval. **Lifecycle (gap1 P1-02):** Praclead deal won → PracHub draft engagement (`POST /api/lifecycle/deal-won`); PracHub Start work → pracworkos job (`job_id`) per service and pracROC work order per ROC service (`/api/int/...`, idempotent on engagement + service); pracworkos billing item / job completion or pracROC close → one pracfinance billing request per engagement + service → draft invoice with the engagement's fee, linked back; PracHub reads the chain live. Data flow, not an enforced order |
| 11 | **Communications** (gap1 P1-06) | Outbound client e-mail, SMS and WhatsApp go through PracHub `POST /api/comms/messages` (people with a PracHub grant, apps with a service key `messages:send`). Only approved templates (maker-checker: a manager other than the author), consent checked per party and channel (WhatsApp needs an opt-in), test mode with an allow-list, queue with retries, delivery status and a correspondence timeline per party and engagement. Providers sit behind an adapter; none is configured yet. Apps hold no SMTP or provider code |
| 12 | **Notice register and staff notifications** (gap1 P1-04) | One register in PracHub of every authority notice (GST, income tax, TDS, ROC/MCA, RBI/FEMA, labour, court): dates, hearings, demand, appeal, stage (recorded status, not a lock) and a link to the owning app. Apps own and work the notice and push it (`PUT /api/notices/sources/{app}/{type}/{id}`, key scope `notices:write`, idempotent, hourly re-sync); PracHub never edits it. PracHub turns register and engagement due dates into in-app notifications and a daily staff digest (sent only when SMTP is configured; never to clients) |
| 13 | **Data governance** (gap1 P1-09) | Every app holding client or personal data serves `GET /api/governance/retention` (classes, cited periods marked unverified, counts) and `POST /api/governance/purge` (**dry run by default**; deletion needs `GOVERNANCE_PURGE_ENABLED=true` in that app, `confirm`, and PracHub's legal holds read in the same run, else refused). PracHub owns legal holds (party, engagement, record, app; apps read `GET /api/governance/holds/active`), the consent register (`/api/governance/consents/check` for P1-06), data-subject deletion requests (checklist with maker-checker), PracAuth access reviews (decisions only) and the contract monitor. Scopes `governance` (PracHub to apps) and `governance:read` (apps to PracHub) |
| 14 | **Compliance engine: statutory rules and due dates** (gap1 P1-07) | PracHub holds versioned statutory rules (due-date formula, applicability, citation, effective dates, `unverified`/`verified` with who and when) and notified extensions; platform admins only change them. Apps read dates from `GET /api/compliance/due-dates` and keep their local tables as fallback with a warning. A rule change or an applied extension shows an impact report, re-dates linked app records and emits `compliance.due_date_changed`; pracworkos re-dates the linked job with a note. Unverified dates are never shown as final |
| 15 | **Federated search** (gap1 P1-08) | Each app answers `GET /api/search?q=&types=&limit=` with the person's own PracAuth token, using the same access rule as its screens, and declares `search` in its manifest. PracHub (`/search` page and the top-bar box) asks every app the person holds a grant for, in parallel, with a per-app timeout; a slow or failing app shows "Not answered" and never blocks the rest. **No central index: nothing is copied into PracHub.** Snippets carry no notes, fees or confidentiality flags and mask PAN, GSTIN and DIN. PracHub audits each query (masked), never the results |
| 16-19 | **Ownership (gap1 P1-05)** | **DSC register** is pracROC's (`/api/int/dsc-register`, scope `dsc`); PracAudit shows it read-only. **Invoices** are pracfinance's only: pracROC's invoice writes answer 410 and it raises billing requests any time. **Support ticket <-> job link**: PracSupport and pracworkos store the link and show each other's status; neither copies the other's lifecycle. **GST**: PracGST owns statutory returns; books apps supply data (pracfinance AutoMate GST and PracSync GSTR routes marked for removal with a plan). **Books of record**: PracHub `books_system` per party (`pracfinance` / `tally`); pracfinance refuses posting for a Tally company, PracSync refuses Tally write-back for a pracfinance company, each with the reason |
| 17 | **Staff availability feed and time billing** (gap1 P2-05) | Timesheets, effort budgets and capacity live in pracworkos; PracHRMS keeps staff, leave and holidays and serves `GET /api/int/availability` (scope `staff`; built in gap1 P2-06; until the key is set pracworkos shows that leave is not loaded). Hourly rates are engagement fee terms in PracHub (`GET/PUT /api/engagements/{id}/rates`); pracfinance prices approved time with them. Timesheets are approved by an administrator other than the person (maker-checker); approved time is locked |

### 2.4 Data classes (used by MCP tools and the pracSI suite)
| Class | Meaning | External AI? |
|---|---|---|
| `public` | Publishable | Yes |
| `internal` | Firm-internal, no client secrets | Only an enterprise provider with a no-training agreement |
| `client_confidential` | Client records | Only with the tenant flag plus a DPA |
| `personal_sensitive` | PII, identifiers, health and pay data | **Never; local models only** |

A missing class is treated as `personal_sensitive`. The classes are enforced by the pracAI router, the pracMCP gate and pracAiSync's per-system ceilings.

**Model calls (gap1 P0-06, 2026-11-04):** pracAI is the only service that calls a model. Apps call it with their own service key (scope `tasks`) and `X-Prac-Tenant`, a data class and a purpose on every request: `POST /api/tasks/{key}/run` (pracROC uses `answer_with_context`; PracFinance and PracSync use `structured_json`, whose answer schema comes from the caller) or `POST /api/extract`. When pracAI is not configured or down, each feature says "AI unavailable" and its manual path keeps working. `python check-ai-routing.py` (repo root, also run by pracAI's tests) fails on any model SDK import or dependency, model API host or vendor API-key setting outside pracAI; allowlisted: pracAgentLite (upstream agent framework, Q-04) and the open PracWebTools item (section 9).

### 2.5 Work rules (Rule 3) and maker-checker
- Every people-run process is a **checklist**: any step can be done in any order, done steps show green, and progress reads "n / total done".
- The only locks allowed are **evidence locks** (a step needs its own document, file or reference number) and **maker-checker** (filing or closing opens only after a reviewer other than the preparer approves).
- Outside Rule 3: Praclead sales stages, machine automation runs, and the pracROC incorporation name gate.
- PracAudit's audit programme is a checklist too (gap1 P2-04): procedures in any order, done only with their own evidence, reviewed by a second person; review points cleared by someone other than the responder; the report waits for the quality review.
- PracAudit's engagement is a checklist since gap1 P1-05: steps in any order, sign-off from any working status (its evidence and the partner's role kept), issue and close only after the sign-off (maker-checker), close needs the issued report as evidence. No known open violation.

### 2.6 MCP tools at a glance
- Read-only tools are served by nearly every business app. **The only write tools are pracROC's `act` and `act_people` (member+).**
- No tools, by design: PracAuth, Prac2FA, PracWebTools, pracAuto, PracAutoDex.
- PracSIVault has bridge-only tools, which are never shown to the model.
- The full list is in `pracSI/pracMCP/docs/tools-by-app.md`.

### 2.7 Shared building blocks every new app gets (`_apptemplate`)
- PracAuth hosted sign-in and the grant check.
- An audit log plus an outbox, sent to PracHub.
- PracHub party client and party webhook.
- Service-key auth.
- `/api/health`, `/api/manifest`, `/api/audit`, `/api/launcher`.
- The vendored `prac_mcp` SDK.
- The pracappsdesign AppShell and tokens.
- The standard doc set (Rule 5).

---

## 3. Platform apps

### PracAuth
**What it does:** The central credential and session service, written in Go (allowed here). **It is the only place passwords exist.** It:
- authenticates logins;
- issues 10-minute EdDSA access JWTs and rotating refresh tokens;
- hands the second factor to Prac2FA (PracAuth is Prac2FA's OIDC relying party);
- holds every app grant `app:<key>:<level>`.

Hosted sign-in has been live since 2026-10-17.

**Ports / host:** `auth.db2.in` · API 8001 · PostgreSQL 6001 · Redis 6002 (rate-limit counters only). It shares the Docker network `pracsphere` with Prac2FA.

**Screens** (no sidebar; static HTML/JS served from the Go binary, an allowed exemption)
| Page | Route | What it does |
|---|---|---|
| Sign-in | `/login`, `/login/finish` | Email and password, "Forgot password?", the MFA finish step, then a redirect to the app with a one-time ticket |
| Reset password | `/reset-password` | Choose a new password from a reset link |
| Logout | `/logout` | Ends the SSO session (`pa_sso`) and redirects to an allowed `return_to` |

**Data & governance**
- Database: PostgreSQL 17. Tables: tenants (MFA policy for each tenant), users (`roles text[]` holds the app grants), password_history, sessions, refresh_tokens, action_tokens, mfa_logins, signing_keys, audit_events.
- **Passwords:** argon2id over HMAC-SHA256(pepper, password).
  - NIST-style policy: 12–128 characters, a common-password list, no name or email parts.
  - The last 5 passwords can't be reused, and a hash is upgraded on login when the parameters change.
  - Hashes never appear in logs, responses or audit.
- **Tokens and keys:**
  - Refresh, reset, invitation and ticket tokens are single use and stored only as SHA-256 hashes.
  - Signing keys and PKCE verifiers are encrypted with AES-256-GCM (`KEY_ENCRYPTION_KEY`), so a DB backup is useless without that key and `PASSWORD_PEPPER`.
- **Brute-force defence:** per-IP and per-account limits, progressive lockout, the same timing for unknown users, and one generic 401 for every failure.
- **Access model:**
  - Grants `app:<key>:<admin|manager|member|viewer>`, plus break-glass `platform:admin`. The highest grant for an app wins.
  - Grants are managed with `scripts/govern.py` (`APPS`) and the admin API.
  - **Disabling a user is the single leaver switch**: it revokes every session at once.
  - Admin API: per-operator **named admin tokens** (`ADMIN_TOKENS`, hashes only; token `pa.<name>.<secret>` in `X-PracAuth-Admin-Key`; `go run ./cmd/admintoken -name <name>`), every admin action audited as `admin-token:<name>`. The old shared key still works while `ADMIN_SHARED_KEY_ENABLED=true` (audited `admin-key:shared`); switch-off steps in `docs/runbook.md` (gap1 P0-09).
- **Audit:** `audit_events` is **hash-chained and append-only** (a trigger blocks UPDATE and DELETE), and `GET /v1/admin/audit/verify` checks the chain. This is the platform's security audit source of truth. It records every login, lockout, MFA step, password event, admin action, key rotation and refresh-token reuse.
- **Retention:** an hourly purge removes sessions more than 7 days after expiry, and action and MFA tokens more than 1 day after. Audit events are kept forever.
- **MFA fails closed:** if Prac2FA is down, users who need MFA get a 503.
- No MCP tools, by design.

**Services**
- `/v1/auth/*`: login, exchange, refresh, forgot and reset password, MFA callback.
- `/v1/hosted/*`, JWKS, OIDC discovery, health, Prometheus metrics.
- `/v1/me*`: password, sessions, MFA enrolment, recovery codes.
- `/v1/admin/*`: tenants, users, bulk import of up to 500 users (with dry run), grant and revoke, unlock, revoke sessions, key rotation, audit, token introspection.
- Hourly purge job. SMTP for reset and invitation mail.
- Ships the Python SDK `pracauth_client` that every other app uses.

### Prac2FA
**What it does:** A multi-tenant MFA and identity platform. The API and worker are Go; the admin portal is Vite and the authenticator is Expo/React Native.
- Factors: TOTP, email OTP, SMS OTP (MSG91), passkeys/WebAuthn, push with number matching, and recovery codes.
- Also an OAuth 2.1 / OIDC provider: hosted login, SSO and global logout, consent governance, SCIM 2.0, enterprise OIDC/SAML federation, conditional access, transaction (step-up) signing, adaptive risk, and a security operations workspace.
- It holds **no passwords**; PracAuth does primary sign-in.

**Ports / host:** web 5601 · API 8601 · db 6601 · Redis 6602 (in Docker the API is `prac2fa-api:8082`). Public hostname: `2fa.db2.in` (live tunnel to web 5601).

**Sidebar** (`web/src/components/portal-shell.tsx`; every page needs an admin session)
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/dashboard` | API health, tenants, security events |
| Tenants | `/tenants` | Manage tenants |
| Applications | `/applications` | Relying apps and their API keys |
| OAuth / OIDC | `/oidc` | OIDC clients, redirect URIs, keys |
| Hosted Login | `/hosted-auth` | Branding for each tenant's hosted login page, with preview |
| Sessions & SSO | `/sessions` | SSO sessions and SSO policies |
| Authorization Governance | `/governance` | Consent, scopes and claims for each client |
| Identities & Factors | `/identities` | End users and their enrolled factors |
| Challenges | `/challenges` | Create, verify and inspect MFA challenges |
| Security Events | `/security` | Security events and their reviews |
| Risk & Abuse | `/risk` | Adaptive risk policies and network rules |
| Security Operations | `/security-operations` | Detection rules, findings, cases |
| Conditional Access | `/conditional-access` | Policies and simulation |
| Transaction Assurance | `/transactions` | Step-up and transaction-signing policies |
| Audit | `/audit` | Audit log |
| Platform Operations | `/operations` | Portal BFF and runtime health |
| Webhooks | `/webhooks` | Signed, at-least-once webhooks and delivery history |
| Authenticator | `/authenticator` | Pair the mobile authenticator |
| Developer Console | `/developer` | Try app endpoints with a session-only API key |
| Settings | `/settings` | Session key, telemetry retention |
| Team & RBAC | `/team` | Delegated admins, roles, invitations |
| Directory / SCIM | `/directory` | SCIM connectors and sync |
| Enterprise Federation | `/federation` | OIDC/SAML identity providers |

Full-page screens: `/auth` (hosted end-user sign-in), `/consent`, `/admin-access`, `/delegated-admin`, `/federate`.

**Data & governance**
- Database: PostgreSQL 17 (35 migrations), the authoritative store. Redis is ephemeral (rate limits, replay, challenge cache).
- **Stored only as SHA-256 hashes:** API keys, refresh tokens, authorization codes, hosted tokens, device and SCIM tokens, client secrets, admin session tokens.
- **Envelope-encrypted** (local key or AWS KMS): TOTP secrets, push tokens, federation secrets, private signing keys.
- Email and SMS OTPs are stored only as HMAC values bound to their factor and challenge. Addresses and phone numbers are shown masked, and secrets are scrubbed from telemetry.
- Access: three separate credential types:
  - app API keys with scopes;
  - a break-glass root admin key;
  - delegated admin sessions with RBAC and tenant/app limits.

  It does not use PracAuth `app:` grants.
- **Maker-checker:** a sensitive admin change needs a privileged-action ticket bound to the exact request (method, path, body hash), with a reason and a 15-minute expiry. **A second admin must approve it**, and then the change is replayed with `X-Prac2FA-Approval-ID`.
- Audit: `audit_logs` and `security_events`, with reviews. Hash-chaining: not found.
- Retention: the worker purges expired tokens, codes, PAR requests, revoked sessions and runtime evidence after a configurable number of days. Telemetry retention is set per app.
- No MCP tools, by design.

**Services**
- OIDC provider (`/oauth2/*`), hosted auth and consent, mobile authenticator API, federation callbacks, SCIM 2.0, app API (key + scope), admin API.
- Worker: webhooks, push (FCM/APNs), SecOps detection, lifecycle and retention.
- Calls: PracAuth (OIDC), SMTP, MSG91, FCM/APNs, AWS KMS, external identity providers.
- Docs match the code (gap1 P2-13): the web UI is Vite (React + TypeScript), served by nginx in Docker.

### PracHub
**What it does:** The **signed-in home** of the suite: after sign-in, people land here and see tiles for the apps they may use. It also **owns what all apps share**:
- the **party master** (one record per legal person; "client" is a role, not a type);
- the app catalogue and health, built from each app's `/api/manifest`;
- **entitlements** (subscriptions; PracHub writes the matching PracAuth grants);
- the **unified activity feed** (`POST /api/events/ingest`);
- the **engagement master and service catalogue** (contract 10, gap1 P1-01): engagements join a party, services, scope,
  fees, owner, reviewer and the records other apps register against them;
- the **compliance engine** (gap1 P1-07): versioned, cited statutory rules (all unverified until a professional signs
  off), notified extensions with an impact report, each client's compliance calendar, and the due-date feed the
  compliance apps read;
- the **shared notice register** (contract 12, gap1 P1-04): every authority notice of the firm, pushed by the app that
  keeps it, plus **staff notifications** (bell, notification centre, daily digest) for register and engagement due dates;
- **communications** (gap1 P1-06): every outbound client e-mail, SMS and WhatsApp of the suite, with templates
  (maker-checker), consent, test mode, a queue with retries, the delivery log and correspondence timelines;
- **data governance** (contract 13, gap1 P1-09): legal holds, consent register, data-subject deletion requests, access reviews of PracAuth grants, retention overview across apps, lineage registry and a contract monitor;
- tenant admin.

Not built yet: tile pinning, system notifications (subscription expiry, grant failures, app down).
Not built yet: a real e-mail / SMS / WhatsApp provider (Sai).
- **federated search** (contract 15, gap1 P1-08): the top-bar box and `/search` ask every app the person may use, live, with their own token; nothing is copied into PracHub.

- **bulk imports, client 360 and practice dashboard** (gap1 P2-08): parties, contacts, services and engagements from CSV/XLSX (template, mapping, dry run with explained checks and duplicate detection, commit, undo of a batch, formula-safe report); a client 360 page that reads PracVault, pracworkos and pracfinance live with the person's own token (party 360 feed); a practice dashboard. Every export is formula-safe.

**Ports / host:** `app.pracsphere.com` (alias `hub.db2.in`; to be confirmed) · web 5930 · dev 5931 · API 8930 · db 6931

**Sidebar** (`frontend/src/App.tsx`)
| Nav item | Route | What it does |
|---|---|---|
| Home | `/` | Launcher tiles for the apps you may use |
| Parties | `/parties`, `/parties/:id` | Party master list and search by name, PAN, GSTIN and so on. The detail page shows identifiers, addresses, contacts, roles, relationships, engagements (PracHub grant), history and a timeline |
| Engagements (PracHub viewer+) | `/engagements`, `/engagements/:id` | Engagements list (status counts, filters, setup `n / total done`); the workspace has the setup checklist (scope agreed, fee agreed, client authorisation, owner assigned, reviewer approval; any order, maker-checker on approval) and tabs Scope, Fees, Linked work, Documents, Invoices, Activity (gap1 P1-01); Work chain card with live status of the deal, job, work order and invoice, failed hand-offs and Start work (gap1 P1-02); New engagement from a client's page sends the page's party (gap1 P2-12 fix) |
| Practice dashboard (PracHub viewer+) | `/dashboard` | Engagements by status, overdue engagements, unbilled work (work linked, no invoice), notices due, by owner; Mine filter; CSV export (gap1 P2-08) |
| Client 360 (any app grant; PracHub panels need a PracHub grant) | `/parties/:id/360` | One client across the suite: profile, masked identifiers, related parties, engagements, due dates, notices, correspondence, plus live panels from PracVault (documents), pracworkos (open jobs) and pracfinance (invoices, outstanding) read with the person's own token; "Not answered" / "No access" per app (gap1 P2-08) |
| Imports (PracHub member+; services and undo: manager) | `/imports`, `/imports/:id` | Bulk import of parties, contacts, services, engagements: templates, upload, column mapping, dry run report, duplicates, commit, undo, report export (gap1 P2-08) |
| Compliance (PracHub viewer+; platform admin edits rules and extensions) | `/compliance` | Client calendar (party + FY: due dates with Unverified / Extended tags, facts, linked work, "Link a job"), Rules (versions, citation, compare, publish, record a professional's verification), Extensions (impact report, apply, withdraw) (gap1 P1-07) |
| Services (PracHub viewer+, manager edits) | `/services` | The firm's service catalogue: code, owning app, checklist template reference, recurrence, default fee, active (gap1 P1-01) |
| Communications (PracHub viewer+) | `/comms` | Tabs Messages (delivery log with status and refusal reasons), Timeline (per party, inbound and outbound), Templates (versions, submit, approve by another manager), Consent (opt-in / opt-out per party or address and channel), Channels (provider status, test mode). "New message" for members (gap1 P1-06) |
| Groups | `/groups` | Party groups (family or business groups) |
| Duplicates (manager+) | `/duplicates` | Possible duplicate parties; merge with a preview (only an admin can merge) |
| Activity | `/activity` | Activity feed across all apps, filterable |
| Notices (PracHub viewer+) | `/notices`, `/notices/:id` | Notice register across authorities: open / overdue / due in 7 and 30 days, filters (authority, kind, stage, assignee), soonest action date first; detail with dates, hearings, amounts, appeal, engagement link and "Open in <app>"; members record notices by hand for authorities whose app keeps none (gap1 P1-04) |
| (Notices) Notifications | `/notices/notifications`, bell in the top bar | Your due dates (reply due, hearings, appeal limitation, engagement end), unread count, mark read; settings (in-app, daily digest, lead days, scope); digest preview (gap1 P1-04) |
| Search (top-bar box, any app grant) | `/search` | Search across apps (gap1 P1-08): one card per app with "n results", "Not answered" (timeout or error) or "No access"; hits open the record in its own app; record-type filter |
| Status (viewer+) | `/status` | Health of every app in the catalogue |
| Governance (manager+) | `/governance` | Tabs Retention (each app's classes, cited periods tagged Unverified, counts, dry runs), Legal holds, Deletion requests (`n / 5 done` checklist, maker-checker approval), Access reviews (admin), Consents, Lineage and contracts (contract monitor: manifest, health, search, retention), App keys (admin) (gap1 P1-09) |
| Admin (admin) | `/admin` | People and access (invite people, set levels per app), Subscriptions, Apps, Branding. Platform admins also see Service keys and Webhooks |

**Data & governance**
- Database: PostgreSQL 16. Table groups:
  - parties: parties, identifiers, addresses, contacts, relationships, roles, groups, external refs, versions, merge log, duplicate candidates, client profiles;
  - platform: apps, health checks, subscriptions, user_app_access, users, service_clients, webhooks, branding;
  - events: activity_events (with a `sensitive` flag), audit_logs, outbox_events;
  - engagements (migration 0003, gap1 P1-01): services, engagements, engagement_services, engagement_checklist_items, engagement_links;
  - lifecycle (migration 0004_p102_lifecycle, gap1 P1-02): engagement_handoffs (outcome, last error and attempts of each Start work call).
  - engagements (migration 0003, gap1 P1-01): services, engagements, engagement_services, engagement_checklist_items, engagement_links;
  - compliance (migration 0004_p107_compliance, gap1 P1-07): compliance_rules (platform-wide, 31 seeded rules, all unverified), compliance_extensions, compliance_party_profiles, compliance_obligation_links.
  - engagements (migration 0003, gap1 P1-01): services, engagements, engagement_services, engagement_checklist_items, engagement_links;
  - notices and notifications (migration 0004_p104, gap1 P1-04): notices, notifications, notification_prefs, notification_digests.
  - communications (migration `0004_p106_comms`, gap1 P1-06): message_templates, message_template_versions, messages, message_attempts, communication_consents. Addresses are masked in lists, feeds and audit summaries; sensitive messages (one-time links) keep their text only until sent.
  - governance (migration `0004_p109`, gap1 P1-09): legal_holds, consents, deletion_requests, governance_runs, access_reviews, access_review_items, governance_app_keys (Fernet-encrypted app keys), contract_checks (kept 7 days).
- Personal data: PAN, GSTIN, CIN, DIN, addresses, contacts, date of birth, KYC.
  - **Aadhaar is kept masked (last 4 digits) only, and no card or bank account numbers are stored** (decision D-11).
  - Search results mask identifiers to the last 4 characters.
- Secrets: service keys are stored hashed. Webhook secrets are encrypted. The PracAuth admin key stays on the server.
- Access (`app:prachub:<level>`):
  - any app grant: tiles, parties, and activity for your own apps;
  - viewer: adds Status;
  - member: create and edit parties;
  - manager: duplicates, archive/restore, history, the whole feed;
  - admin: merge, delete, people and access, branding, feed export;
  - `platform:admin`: apps, subscriptions, service keys, webhooks.
  - engagements and services need a real PracHub grant (another app's grant is not enough): viewer reads, member creates, edits and ticks, manager edits the catalogue; service keys `engagements:read` / `engagements:write` act as member at most and never tick the checklist.
  - the notice register also needs a real PracHub grant: viewer reads, member records manual notices; app-owned notices are read-only in PracHub except the engagement link; service keys `notices:read` / `notices:write` write only their own app's notices (gap1 P1-04). Notifications are personal (viewer+).

  - compliance (gap1 P1-07): viewer reads rules, extensions and calendars; member edits a party's compliance facts and links records; only `platform:admin` drafts or publishes rule versions, applies or withdraws extensions and records a professional's verification; service keys `compliance:read` / `compliance:write`.

  App-to-app calls use scoped service keys and act as member at most. When an app acts for a person, it forwards that person's token.
- Maker-checker (gap1 P1-06): a message template version is sent only after a PracHub manager other than its author approves it.
- **Erasure:** archive the party and clear its personal fields, keeping the id and a tombstone. Legal retention can override this (check with Sai). Data-subject deletion requests (gap1 P1-09): logged in PracHub, dry run in every app, approved by an admin who is not the requester, executed through each app's purge endpoint (each app refuses until its deletion switch is on); the PracHub party itself is still archived by hand (spec/09 Q18).
- Audit: `audit_logs`, plus party version history and a merge log. Every federated search writes a `search.query` row (who, when, masked query, apps asked and their status; never the results; gap1 P1-08).
- Maker-checker: engagement setup has a reviewer approval that only the named reviewer (not the owner or creator) can tick; a change to scope, fee, billing mode or services re-opens it (gap1 P1-01).
- Retention and holds (gap1 P1-09): legal holds per party, engagement, record or app, served to apps; consents per party, purpose and channel with evidence; access reviews record keep or remove per PracAuth grant (PracHub revokes nothing).
- MCP tools: `find_parties`, `list_apps`, `find_engagements`, `list_services` (internal); `get_engagement` (client_confidential); `get_party`, `party_relationships`, `party_activity` (client_confidential); **`get_party_full` (personal_sensitive: unmasked identifiers, date of birth, KYC)**.

**Services**
- APIs: auth, parties (search, lookup, resolve, merge), relationships, groups, duplicates, events (ingest, export), catalogue, apps, status, subscriptions, users and invite, admin, audit, manifest, mcp, services, engagements (checklist, activity, by party), engagement-links (register, look up by app record, remove); lifecycle (gap1 P1-02): `POST /lifecycle/deal-won` (Praclead key), `POST /engagements/{id}/start-work` (member), `GET /engagements/{id}/chain` (viewer).
- Books of record (gap1 P1-05): `GET|PUT /api/parties/{party_id}/books-system` (`pracfinance` | `tally` | not set; read by viewers and service keys with `parties:read`, changed by managers, audited, event `party.books_system_changed`; table `party_books_settings`, migration `0008_p105_books_system`); Party > Overview shows a "Books of record" card. pracfinance and PracSync read it to refuse posting / Tally write-back for the other system's companies.
- Engagement hourly rates (gap1 P2-05, migration 0008_p205_engagement_rates): `GET/PUT /api/engagements/{id}/rates` (`engagement_rates`: whole engagement or per service, INR); "Time billing rates" card on the engagement page; pracfinance reads the effective rate with `engagements:read`; only people (member+) change it.
- Calls (gap1 P1-02): pracworkos `/api/int/engagement-jobs`, pracROC `/api/int/engagement-work-orders`, pracfinance `/api/int/billing-requests` (keys `PRACWORKOS_*`, `PRACROC_*`, `PRACFINANCE_*`; not configured = a visible failure on the engagement).
- APIs: auth, parties (search, lookup, resolve, merge), relationships, groups, duplicates, events (ingest, export), catalogue, apps, status, subscriptions, users and invite, admin, audit, manifest, mcp, services, engagements (checklist, activity, by party), engagement-links (register, look up by app record, remove)., compliance (rules, versions, extensions, impact, party calendar and facts, due-date feed, obligation links; gap1 P1-07)
- APIs: auth, parties (search, lookup, resolve, merge), relationships, groups, duplicates, events (ingest, export), catalogue, apps, status, subscriptions, users and invite, admin, audit, manifest, mcp, services, engagements (checklist, activity, by party), engagement-links (register, look up by app record, remove), notices (upsert and remove by source, list, summary, manual entries, activity), notifications (list, count, read, prefs, digest preview).
- APIs: auth, parties (search, lookup, resolve, merge), relationships, groups, duplicates, events (ingest, export), catalogue, apps, status, subscriptions, users and invite, admin, audit, manifest, mcp, services, engagements (checklist, activity, by party), engagement-links (register, look up by app record, remove), comms (templates, messages, consents, channels, provider callbacks; timelines `/api/parties/{pid}/messages`, `/api/engagements/{eid}/messages`).
- APIs: auth, parties (search, lookup, resolve, merge), relationships, groups, duplicates, events (ingest, export), catalogue, apps, status, subscriptions, users and invite, admin, audit, manifest, mcp, services, engagements (checklist, activity, by party), engagement-links (register, look up by app record, remove), search (`/api/search` own parties, `/api/federated-search` across apps, contract 15; per-app timeout `SEARCH_APP_TIMEOUT_S`).
- Worker (10 s loop):
  - sends webhooks (`party.created`, `party.updated`, `party.merged` to every app; `compliance.due_date_changed` to subscribed apps, gap1 P1-07);
  - retries PracAuth grant writes;
  - expires subscriptions;
  - health-checks every app every 60 s;
  - every 5 minutes creates due notifications and sends the daily staff digests that are due (only with `NOTIFY_SMTP_*` set; gap1 P1-04).
  - sends queued messages through the channel's provider adapter with retries (gap1 P1-06; `none` = not configured, `outbox` = dev sink; test mode on).
  - runs the contract monitor every 15 minutes (manifest, health, search, retention; gap1 P1-09).
- `tools/sync_apps.py` registers apps from their manifests (`ALIASES`).

### PracDevOps
**What it does:** One console to deploy, back up and restore every PracSphere Docker stack, replacing hand-run `docker compose` in about 20 folders.
- Live stack state and logs.
- **Deploy:** back up first, then `docker compose up -d --build`, then wait until healthy.
- **Refresh all:** git pull, then redeploy every running stack.
- `pg_dump` backups (verified, last 8 kept) and admin-only restore. Since gap1 P0-08 a stack can also declare files and volumes (SQLite file, upload folders) that are copied out of the running container, verified and listed under "Backup coverage"; those are restored by hand.
- A weekly schedule and git operations on the repo.

The API runs on the host as a scheduled-task process, not in a container (an accepted exception).

**Ports / host:** web 5940 · dev 5941 · API 8940 (host process; never publish it) · db 6941. Hostname: not found.

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Stacks | `/` | State of each catalogue stack (healthy, degraded, starting, stopped), its containers and logs. Deploy, restart, start, stop, back up, or refresh all |
| Backups | `/backups` | Backup index: verify, scan for existing dumps, download, restore (databases only), delete; "Backup coverage" card per stack |
| Git | `/git` | Repo status, branches, log and diff; stage, commit, pull, push, merge |
| Jobs | `/jobs`, `/jobs/:id` | Every action, with who asked, timing and the full log |
| Schedule (admin) | `/schedule` | Weekly backup and refresh day and time (IST) |

**Data & governance**
- Database: PostgreSQL 16. Tables: jobs (with full logs), backups (checksums, verification), schedule_settings, audit_logs, outbox_events, users. Dumps are stored at `<BACKUP_ROOT>\<Stack>\`.
- Access (`app:pracdevops:<level>`):
  - viewer: look only;
  - member: read logs;
  - manager: back up and verify; git stage and commit;
  - admin: deploy, restart, stop, restore, delete, download, schedule, and git push, pull, merge and branch switches.
- **Safety rules:**
  - only catalogue stacks can be acted on, and there is no free-form command or shell;
  - one action at a time per stack;
  - `stop` never removes volumes, and nothing runs `down -v`;
  - restore needs typed confirmation and a checksum match, and takes a safety copy first that is never pruned;
  - PracDevOps can't stop itself.
- Audit: every action goes to `audit_logs` and to the PracHub activity feed.
- Retention: the last 8 backups per database; safety copies are kept.
- MCP tools (internal, **manager+**, read-only; they never deploy, restore or delete): `list_stacks`, `stack_status`, `list_backups`, `list_jobs`.

**Services**
- `/api/ops/stacks/*`, `/api/ops/refresh-all`, `/api/ops/backups/*`, `/api/ops/git/*`, `/api/ops/jobs`, `/api/ops/schedule`, audit, manifest, mcp.
- In-process scheduler and job runner.
- Works with the host Docker engine and the git repo. The stack catalogue is `backend/app/stacks.py` `CATALOG`, mirrored in `master-refresh.ps1`.

### pracSphere (marketing site)
**What it does:** The public marketing and pricing site `pracsphere.com`, built with Next.js 16 (one of the two allowed Next.js frontends). Its only server feature is a FastAPI lead-intake backend that stores demo, contact and trial form submissions and forwards them to a webhook. Next.js only rewrites `/api/leads` to that backend.

**Ports / host:** `pracsphere.com` · web 5900 · API 8901 · PostgreSQL database `pracsphere_leads`

**Navigation** (top header and footer; no sidebar)
| Nav item | Route | What it does |
|---|---|---|
| Product | `/product`, `/product/[slug]` | Platform and operations modules (CRM, Clients, Leads, Tasks, Workflows, Portal, Employees, Documents, Finance, Reports, Automation, AI) |
| Solutions | `/solutions`, `/solutions/[slug]` | Pages by use case and by industry (accounting, CA, CS, legal, consulting) |
| Pricing | `/pricing` | Plans (placeholder prices for now), comparison table, FAQ |
| Resources | `/blog`, `/resources`, `/integrations`, `/security` | Blog, guides, integration catalogue, security page |
| Company | `/about`, `/contact`, `/careers`, `/partners` | Company pages, plus a link to the intern site |
| Other | `/demo`, `/start`, `/login`, `/privacy`, `/terms` | Lead forms; `/login` redirects to `${NEXT_PUBLIC_APP_URL}/login` (default `app.pracsphere.com`, which has no live route yet); privacy and terms are drafts |

**Data & governance**
- One table, `leads`: name, email, phone, company, size, industry, message, plan, UTM, user agent, and webhook status. Name, email, phone, company and message are **Fernet-encrypted** (`LEADS_PII_KEYS`; the API refuses to start without it) with an HMAC `email_hash` for erasure (gap1 P0-09; rows stored before the upgrade stay clear until Sai runs `python -m app.encrypt_existing --apply`).
- A honeypot drops bots. `/api/leads` is rate limited: 429 after 5 per client IP or 60 in total per 10 minutes (in memory). No auth or CORS.
- Leads can only be read with psql. Retention: `python -m app.purge_leads --apply` deletes leads older than 365 days and `--email` erases one person (manual, not scheduled). The draft privacy page describes storage, encryption, the 12-month period and the limit (wording awaits Sai). Contract 13 (gap1 P1-09): `GET /api/governance/retention` and `POST /api/governance/purge` (class `site_leads`, 365 days, erasable on request by e-mail hash; service key from `GOVERNANCE_SERVICE_KEYS`; record holds and app freeze from PracHub; deletion needs `GOVERNANCE_PURGE_ENABLED=true`).

**Services**
- `POST /api/leads` saves the lead, then forwards it to `LEADS_WEBHOOK_URL`.
- `python -m app.retry_webhooks` resends failed webhooks; it is run by hand.
- Not in the hub or MCP.
- Docs (gap1 P2-13): the README no longer points at retired PracCA; it names PracHub (`hub.db2.in`, proposed `app.pracsphere.com`) and PracAuth. Open for Sai: the `/login` target (`spec/07` question 8).

### pracIntern
**What it does:** The internship and product-catalogue site `intern.pracsphere.com`. It describes every product in the monorepo: what it does, its stack and deployment, and how the products fit together. Fully static Next.js 16 (an allowed exception) with **no backend, database, auth or API routes**. Content comes from `src/data/apps.ts` (30 products in 6 categories, checked against the monorepo 2026-11-04: PracHub and PracClientPortal added, the retired PracCA entries removed), `stack.ts`, `site.ts` and `internship.ts`.

**Ports / host:** `intern.pracsphere.com` · web 5901

**Navigation** (top header)
| Nav item | Route | What it does |
|---|---|---|
| Home | `/` | Hero, suite stats, flagship products, categories, stack summary |
| Apps | `/apps`, `/apps/[slug]` | Catalogue by category, with one page per app |
| Platform | `/platform` | Architecture diagram (PracHub at the centre, PracAuth and Prac2FA sign-in, own backend per app), principles, cross-product journeys, deployment matrix |
| Stack | `/stack` | Technologies by layer and the apps that use each |
| About | `/about` | Audience, maturity status of each product |
| Apply | `/Internship` | Internship tracks and steps; the form only builds a `mailto:` link, so nothing is posted |

**Data & governance:** none. No personal data is stored. **Services:** none (static sitemap, robots and OG image only).
Docs (gap1 P2-13): every doc gave 30 products and port 5901; 36 products since 2026-11-05.

### PracWebTools
**What it does:** "PracSphere Tools", a toolbox of **125 tools** for a CA/CS practice (41 of them use the backend):
- PDF and OCR;
- GST (GSTR-1 JSON, 2B reconciliation);
- bank statement extraction;
- income tax calculators and Form 16 / 26AS / AIS parsers;
- TDS, Tally XML, MCA packs, PF ECR and ESI, registrations, legal drafting;
- Word and Excel helpers.

It runs as a Vite web app with a FastAPI backend, and as a Tauri desktop app with a PyInstaller sidecar. It also has client workspaces for Phoenix and Nivah GSTR-1.

**Ports / host:** `tools.db2.in`, `tools.pracsphere.com` · web 5920 · dev 5921 · dev API 8100 · SQLite

**Sign-in:** PracAuth hosted sign-in (gap1 P0-01, 2026-11-04): `/login` redirects to PracAuth; the top-bar user menu shows the person and level and has **Sign out**. Grant `app:pracwebtools:<level>`: viewer runs tools; member also stores SBI extractions; admin sees and deletes the firm's. Desktop app: local-only, per-run token, no sign-in.

**Sidebar** (`toolsFrontend/src/data/navigation.ts`)
| Group → Nav item | Route | What it does |
|---|---|---|
| Home → Dashboard / All Tools / Favourites / Recent Jobs | `/`, `/tools`, `/tools/favourites`, `/jobs` | Tools home, full catalogue, favourites, recent processing jobs |
| Documents → PDF Tools | `/pdf-tools` | Merge, split, compress, convert, protect, redact, compare and organise PDFs |
| Documents → OCR / Word / Spreadsheet / Utilities | `/ocr-tools`, `/word-tools`, `/spreadsheet-tools`, `/utility-tools` | Scans to text; Word generation and clean-up; Excel/CSV clean-up and reconciliation; general converters |
| Finance & Tax → GST | `/gst-tools` | GST returns, JSON, reconciliations |
| Finance & Tax → Income Tax / TDS | `/income-tax-tools`, `/tds-tools` | Computations and validations; TDS calculations and returns |
| Finance & Tax → Banking / Accounting | `/banking-tools`, `/accounting-tools` | Bank statement extraction and analysis; ledgers and vouchers |
| Business → MCA & Compliance / Payroll / Registrations | `/compliance-tools`, `/payroll-tools`, `/registration-tools` | ROC and secretarial helpers; salary, PF and ESI; new registrations |
| Legal → Legal Drafting / Court Documents / RTI | `/legal-tools`, `/legal-tools/court-documents`, `/legal-tools/rti-applications` | Drafting, court formatting and running index, RTI drafts |
| System → Processing History / Saved Exports / Settings | `/history`, `/saved-exports`, `/settings` | History, exports, settings |

**Data & governance**
- SQLite holds SBI statement extractions, **including the whole original PDF as a BLOB (bank PII)**. Everything else is in browser localStorage, or in memory and temp files.
- **Sign-in (gap1 P0-01):** every API route except health, manifest and the sign-in exchange/refresh needs a PracAuth token with `app:pracwebtools:<level>` (401 / 403 `app_access_denied` / 503 when PracAuth is down; fails closed). The manifest lists the four levels.
- **Ownership:** each stored extraction records the PracAuth user and tenant; list, read, PDF download, remarks and delete are scoped to the owner (admin: the whole tenant); anything else is 404. OCR jobs are private to the person who started them. Rows stored before sign-in are admin-only (pinned tenant).
- **Retention:** stored extractions are purged after `SBI_RETENTION_DAYS` (default 30); pre-sign-in rows only when `SBI_PURGE_LEGACY=true` (Sai decides).
- No database file is tracked in git (`fec0f570b`, `PracWebTools/.gitignore`); one old copy is still in history (purge steps in `docs/gap-implementation-1/P0-01/HISTORY-PURGE.md`).
- The desktop sidecar binds to 127.0.0.1 and uses a per-run token.
- Alembic migrations (`0001_baseline`, `0002_extraction_owner`). No audit log or outbox yet. No encryption.
- Deleting an extraction cascades to its transactions.
- No MCP tools (by design).

**Services**
- Routers: conversions, document_pack, gstr1, income_tax, invoice_extractor, pdf tools, sbi_statement_extractor, health, platform (`/api/manifest`), auth (`/api/auth/exchange|refresh|logout|me`).
- Calls PracAuth (JWKS, ticket exchange, refresh, logout, `/v1/me`); in Docker on the `pracsphere` network as `pracauth-api:8001`.
- Not in PracHub `ALIASES`, so it is registered by URL. No events and no PracVault filing.
- Needs Tesseract and Poppler.

### pracappsdesign (design system, not an app)
The single source of the PracSphere look (Rule 4).
- `src/` holds:
  - `tokens.css` (`--pr-*`), the antd `theme.ts`, `tailwind-bridge.css`;
  - `shell.css` and `components.css` (including the canonical `.pr-sider`);
  - the AppShell components and primitives.
- `DESIGN.md` covers the rules and page archetypes.
- `scripts/sync.py check | sync <App> | --all` copies these files verbatim into each app; app copies are never edited.
- No backend, data or governance.

### _apptemplate (scaffold, not an app)
The starting point for every new app (D-18; reference implementation: PracDraftDesk).
- **Backend:** FastAPI with its own PostgreSQL database and Alembic.
  - PracAuth hosted sign-in (ticket exchange, refresh, JWKS, grant check, just-in-time users).
  - Audit plus outbox written in one transaction, with the sender to PracHub.
  - PracHub party client and service-key auth.
  - `/api/health`, `/api/manifest`, `/api/audit`, `/api/launcher`.
  - The vendored `prac_mcp` SDK (not wired by default).
  - 15 tests.
- **Frontend:** Vite + React 19 + antd 6 with the AppShell and level-based navigation. The sidebar has a single item, Home, plus a Login page.
- Carries the full standard doc set with `<AppName>` placeholders.

---

## 4. Compliance apps

### pracROC
**What it does:** Multi-tenant MCA/ROC compliance for CA/CS practices: clients, companies and LLPs, statutory masters, directors and KMP, share capital, meetings and resolutions, statutory registers, annual and event filings, SPICe+ incorporations, XBRL, DSC, documents and compliance calendars. It prepares, tracks and keeps evidence of statutory work, but **it does not file on the MCA portal**: a person files, and PracROC records the SRN, challan or acknowledgement as write-once evidence.
Intended flow: entity master → rules → checklist → documents → form prep → validation → maker-checker review → filing by a person → evidence → register update → audit trail.

Due dates (gap1 P1-07): the compliance evaluator takes FY-based dates and extensions from the PracHub compliance engine; the rule files are the fallback.

**Ports / host:** `pracroc.db2.in` · web 5110 · dev 5101 · local API 8101 · MCP/OAuth connector 8011 (in container) · PostgreSQL 6101 · Redis 6102 · MinIO 6103/6104

**Sidebar** (`frontend/src/app/navigation.ts`, grouped)
| Group → Nav item | Route | What it does |
|---|---|---|
| Dashboard | `#dashboard` | Practice overview |
| **Clients** → All Clients / Add Client | `#clients`, `#clients/new` | Client list and create |
| Clients → Client Groups | `#client-groups` | Group related clients |
| Clients → Contacts | `#contacts` | Client contact people |
| Clients → Engagements | `#engagements` | Client engagements and assigned team |
| **Entities** → All Entities / Add Entity | `#entities`, `#entities/new` | Company/LLP master; a duplicate guard rejects repeats (409) |
| Entities → New Incorporations | `#incorporations` | SPICe+ cases: name trail, parallel stages, the name gate (allowed evidence lock), subscribers/directors, conversion to an active entity |
| **MCA / ROC** → MCA / ROC Dashboard | `#mca` | MCA/ROC overview, validation runs, filing references |
| MCA / ROC → Annual Filing | `#annual-filings` | Annual filing workspaces with checklists (AOC-4, MGT-7 and so on) |
| MCA / ROC → Event Based Filing | `#event-filings` | Event filing workspaces with checklists and documents |
| Company workspace → Corporate Actions → Transactions | `#company/<id>/corporate-actions/transactions`, `#transactions/<id>` | Corporate transactions (gap1 P2-03): capital increase, allotment, transfer/transmission, director appointment/resignation/designation, charge create/modify/satisfy, office shift, objects change. Each raises one checklist job (notices, resolutions, minutes extract, form data, register entries, certificates, stamp duty and fees note, forms), runs cross-record checks (dates, capital, 100 % shareholding, DIN/KYC, quorum, resolution type per section; cited, unverified) that hold back generation and filing, and updates the registers once after review. The event filing list is the section's second tab. Allotment jobs name the rights offer (letter of offer, 15-30 days, renunciation), consideration before allotment and the two-month certificate limit (gap1 P2-12, guidance) |
| MCA / ROC → Form Library | `#mca/forms` | Versioned MCA form definitions |
| MCA / ROC → Filed Forms Register | `#filings` | Filing register with write-once SRN, challan and acknowledgement |
| MCA / ROC → Resubmissions | `#filings/resubmissions` | Forms sent back by MCA for resubmission |
| **Directors & KMP** → Directors | `#directors` | Director/KMP master |
| Directors → Appointment Workflow | `#directors/appointments` | Appointments; each becomes active once its resolution is PASSED |
| Directors → Bulk DIR-3 KYC Checker | `#directors/dir3-kyc` | Bulk DIR-3 KYC status check |
| Directors → Auditors & Professionals | `#professionals` | Auditors and professionals master |
| **Share Capital** → Capital Overview | `#share-capital` | Capital dashboard |
| Share Capital → Shareholders / Members | `#shareholders` | Shareholder master |
| Share Capital → Share Certificates | `#share-certificates` | Gap-free numbering; issue, cancel and duplicate certificates; printable SH-1 |
| Share Capital → Share Transfers | `#share-transfers` | Share transfers |
| Share Capital → PAS-3 Workspace | `#share-capital/pas-3` | Return of allotment (PAS-3) |
| **Meetings** → Dashboard / Board Meetings / AGM | `#meetings`, `#meetings/board`, `#meetings/agm` | Meetings overview, board meetings, AGMs |
| Meetings → Resolution Master | `#resolutions` | Resolutions and minutes |
| **Statutory Registers** → Dashboard | `#registers` | Registers overview |
| Registers → MGT-1 / MBP-1 / CHG-7 | `#registers/mgt-1`, `/mbp-1`, `/chg-7` | Register of members, directors' interests, and charges (fed by the CHG-1/CHG-4 checklists) |
| **LLP** → Dashboard / Annual Filing / LLP Master | `#llp-compliance`, `…/annual-filing`, `#llp-master` | LLP compliance, LLP annual filing, LLP records |
| **XBRL** → Dashboard / Mapping / Validation | `#xbrl`, `#xbrl/mapping`, `#xbrl/validation` | Map financials to the taxonomy and validate the instances |
| **Compliance** → Dashboard | `#compliance` | Compliance overview |
| Compliance → Calendar | `#compliance/calendar` | Due dates generated from versioned rules |
| Compliance → Checklist | `#compliance/checklist` | Compliance items checklist |
| Compliance → Rules | `#compliance/rules` | Versioned compliance rules |
| Compliance → Reminder Rules | `#compliance/reminder-rules` | Reminders run by the scheduler |
| **Work** → My Work | `#work/my-work` | The user's own tasks |
| Work → Approvals | `#work/approvals` | Maker-checker approvals queue |
| Work → Workflow Runs | `#work/workflow-runs` | Workflow run history |
| **Documents** → Dashboard / All Documents | `#documents/dashboard`, `#documents` | Versioned documents stored in MinIO |
| Documents → Document Requests | `#document-requests` | Requests to clients for documents |
| Documents → Template Library / Editor | `#templates`, `#templates/editor` | Templates with merge fields; generate documents |
| **DSC** → Dashboard / Register / Usage History | `#dsc`, `#dsc/register`, `#dsc/usage-history` | The firm's one DSC register (gap1 P1-05; PracAudit shows it read-only): expiry alerts, metadata and custody (no private keys), usage log |
| **Financials** → Dashboard / Import | `#financial-statements`, `…/import` | Financial statements and their import |
| Financials → Fixed Assets / Asset Register | `#fixed-assets`, `#fixed-assets/register` | Fixed asset register |
| Financials → Depreciation | `#fixed-assets/depreciation` | Schedule II SLM/WDV runs with maker-checker approval; CSV export |
| **MCA Intelligence** → Dashboard | `#mca-intelligence` | MCA data overview |
| MCA Intelligence → Company Master Lookup | `#mca-intelligence/company-lookup` | MCA master lookup through pracBrowser jobs; each field is reviewed before use |
| MCA Intelligence → Public Documents / Report | `#public-documents`, `#mca-intelligence/public-documents` | MCA public documents and a report on them |
| **Regulatory Updates** → Dashboard / Impact Analysis / MCA Schemes | `#regulatory-updates`, `…/impact-analysis`, `#schemes` | Regulatory updates, which clients each update affects, MCA schemes |
| **Communications** → Dashboard / Bulk Email | `#communications`, `…/bulk-email` | Client communications and bulk email |
| **Billing** → Dashboard / Billing Requests / Invoices | `#billing`, `#billing/requests`, `#billing/invoices` | gap1 P1-05: invoices are raised in pracfinance. Billing Requests lists engagement work orders and raises a billing request at any time; the old invoices are read-only history (no create, issue, payment or cancel) |
| **Reports** → Dashboard / Company-wise MIS / Report Builder | `#reports`, `…/company-mis`, `…/builder` | MIS for each company and custom reports |
| **Automation** → Dashboard / Builder | `#automation`, `#automation/builder` | Due-date, cron or event rules (actions inside the app only) |
| **AI Assistant** → Home | `#ai` | AI hub |
| AI → Document Extraction / Drafting Assistant / Form Checker | `#ai-extraction`, `#ai-drafting`, `#ai-form-checker` | AI jobs; every result needs human review |
| AI → Compliance Review | `#ai-compliance` | Compliance Q&A through pracAI (`answer_with_context`, client_confidential), falling back to an evidence pack when AI is unavailable |
| **Integrations** → Dashboard | `#integrations` | Integration connections |
| Integrations → Assistant Connections | `#plugin-connect` | MCP/OAuth connector for external AI assistants |
| Integrations → MCA Integration | `#mca-integration` | MCA connection, snapshots and syncs |
| Integrations → Tally Integration | `#integrations/tally` | Tally adapter (not built yet) |
| **Users & Access** → Users / Invite / Teams | `#users-access`, `…/invite`, `…/teams` | Users, invitations, teams |
| Users & Access → Roles / Permissions Matrix | `#rbac`, `#rbac/permissions` | Roles and per-module grants |
| Users & Access → Login History | `#security/login-history` | Sign-in history |
| Users & Access → Client Portal Users | `#client-portal` | Portal visibility for each company (sign-in itself is in PracClientPortal) |
| **Settings** | `#settings/...` | Overview, organisation, users and access, workspaces, modules (turning a module off only hides it from the sidebar), automation, integrations, notifications, security, billing, system health |

**Data & governance**
- Database: PostgreSQL 16 with Alembic (85+ revisions, about 232 model files). Redis carries the event stream; MinIO (S3) holds document versions.
- Table families:
  - tenancy and identity;
  - roles, permissions and audit;
  - clients and entities, company master history, LLP;
  - directors/KMP, shareholders, share certificates;
  - compliance rules, items and calendar;
  - work tasks and approvals;
  - annual/event filing workspaces, corporate transactions (`corporate_transactions`, `corporate_transaction_events`, migration 0094);
  - incorporation cases;
  - filings, filing references, SRNs;
  - documents, meetings, resolutions, registers;
  - AI jobs;
  - the integration outbox;
  - billing, XBRL, fixed assets.
- Tenancy: every tenant table carries `tenant_id`, and queries are filtered by the `X-Tenant-ID` context.
- PII:
  - PAN, Aadhaar and ID/address-proof numbers are encrypted with MultiFernet (`PII_ENCRYPTION_KEY`), keeping only the last 4 in clear. Lists, logs and exports show masked values; a full reveal is audited (`core/pii.py`).
  - Director master PAN is encrypted too (`pan_encrypted` + `pan_last4` + HMAC `pan_hash`, migration 0093) and masked in every API response; Aadhaar is kept as the last 4 digits only unless `AADHAAR_FULL_NUMBER_STORAGE=true` (gap1 P0-09). `docs/security/encryption.md` matches the code.
  - **Gaps:** PAN in clients, entities, DSC, LLP partners, professionals and shareholders is still clear; the Aadhaar legal reading and the live data steps (migration 0093 data step, `scripts/purge_full_aadhaar.py`) await Sai.
  - DSC: metadata only, no keys or PINs.
  - Third-party credentials are stored only as references and masked in responses.
- Secrets: passwords use bcrypt; refresh, reset and invite tokens use SHA-256. Logs redact secret-like keys.
- Access:
  - `AUTH_MODE=pracauth` with grants `app:pracroc:<admin|manager|member|viewer>`. A local JWT mode also exists.
  - Inside the app, RBAC uses `<module>.write` grants over 50+ modules. Access, RBAC, security, settings and integration clients are admin-only.
- Audit: `*_history` tables for each module, plus `security_audit_events` and `audit_log`.
- Maker-checker: `workflows/` transition table (`evaluate_transition`) for filing review, depreciation runs and the charges checklists. Work → Approvals is the queue. Event work orders and corporate transactions: filing items and the register update open only after a reviewer other than the submitter approves.
- Evidence: filing evidence is write-once (any change → 409). AI-derived data needs human review before it becomes statutory data.
- Retention: no deletion policy. The archive policy is a stored setting only.
- MCP tools:
  - `find_companies`, `get_company`, `list_due_compliances`, `list_filings`, `capabilities`, `operation_schema`: internal / viewer;
  - `read`, `action_results`: client_confidential / viewer;
  - `read_people`: personal_sensitive / viewer;
  - `act`: client_confidential / **member**;
  - `act_people`: personal_sensitive / **member**.

**Services**
- API: 79 router modules under `/api/v1`, one per module (`corporate_transactions` added by gap1 P2-03).
- Federated search (contract 15, gap1 P1-08): `GET /api/search` for companies/LLPs, filings, documents and clients of the person's firm (CIN, LLPIN, PAN masked).
- Integration API: read-only (scope `integration.read`). Its fill-data endpoints for pracSI return PII as vault tokens or withhold it.
- Webhook: `POST /api/events/pracsi` from pracAgent, pracBrowser and pracMDOCR. It writes filing-reference evidence only.
- Background processes:
  - `migrate`;
  - `connector` (MCP + OAuth for assistants, port 8011);
  - `relay` (outbox → Redis stream `pracsphere:events:v1` → PracWorkOS);
  - `scheduler` (automation rules, daily DSC expiry and compliance reminders);
  - `platform-sender` (PracHub outbox).
- Platform endpoints: manifest served. Portal feeds `filings` and `calendar`. `/api/mcp` serves the tools above.
- Engagement lifecycle (gap1 P1-02): `POST/GET /api/int/engagement-work-orders` (PracHub key, scope `engagements`) creates the event-filing work order for an engagement's ROC service (playbook = the service's `checklist_template_ref`; entity found by `party_id`; idempotent on engagement + service; table `engagement_work_orders`, migration `0094_p102_engagement_work_orders`). Closing such a work order sends a billing request to PracFinance (after commit, retried by `platform-sender`). Only the three event playbooks can be started; annual filing has no playbook yet.
- Ownership (gap1 P1-05): `GET /api/int/dsc-register[/{id}]` (scope `dsc`, caller `pracaudit`; no PAN, DIN or full serials; migration `0096_p105_dsc_owner` adds `holder_party_id`, `source_ref`; `scripts/import_dsc_from_pracaudit.py` copies PracAudit's rows, dry run by default). Staff `GET/POST /api/v1/billing/requests`; every invoice write route answers 410 `billing_moved` (`docs/integration/dsc-register-and-billing-requests.md`).
- Calls: PracAuth, PracHub, PracFinance (billing requests, gap1 P1-02), PracWorkOS (Redis stream), pracBrowser (MCA master and SRN lookups) and pracAI (Compliance Review answers; no model key in PracROC since gap1 P0-06); email via SMTP or console. No direct calls to the MCA portal.
- Calls: PracAuth, PracHub, PracWorkOS (Redis stream), pracBrowser (MCA master and SRN lookups) and pracAI (Compliance Review answers; no model key in PracROC since gap1 P0-06); email via PracHub communications (`MAIL_PROVIDER=prachub`, gap1 P1-06) or console. No direct calls to the MCA portal.

### PracGST
**What it does:** GST compliance for firms with many client taxpayers:
- sales and purchase invoice registers;
- GSTR-1 and GSTR-3B working figures (Rule 88A set-off);
- ITC reconciliation against GSTR-2B/2A;
- a returns tracker with late fee and interest;
- e-invoice and e-way bill records;
- workings for GSTR-4/5/6/7/8/9C/10/11 and refunds;
- registration services and appeals as checklists (REG-01, REG-14, REG-16, REG-18, REG-21, RFD-11, APL-01), notice
  hearings and reply drafts, a GSTR-9 working with differences explained, books vs GSTR-1 / 3B / 2B checks and data
  checks with fresher explanations (gap1 P2-01).

Due dates (gap1 P1-07): return-tracker generation reads statutory due dates from the PracHub compliance engine; the local table is the fallback and the response warns when it is used.

It **never files and makes no GSP, portal or IRP calls**. Its portal JSON is an approximation. Every statutory number lives in one cited rate set (`app/gst/rates.py`, version `GST-2026-11/2`), **unverified** until a professional's sign-off is recorded on the Rate sets screen.

**Ports / host:** `gst.db2.in` · web 5702 · dev API 8120 · dev web 5320 (DB not published)

**Sidebar** (`frontend/src/App.tsx`; the top bar has a Client (GSTIN) selector and a Period selector)
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/` | Overdue and due-soon returns, reconciliation status, 6-period tax liability trend, upcoming returns |
| Taxpayers | `/taxpayers` | Taxpayer master (GSTIN mod-36 check, PAN, state, registration type, frequency), PracHub party link; "Message client" (approved PracHub templates, sent through PracHub communications, gap1 P1-06) |
| Sales invoices | `/sales` | Outward invoice register, CSV import |
| Purchases | `/purchases` | Inward invoice register, CSV import |
| GSTR-1 | `/gstr1` | GSTR-1 builder with tables and amendments; JSON output |
| GSTR-3B | `/gstr3b` | GSTR-3B builder (3.1, 3.2, 4, 5, 6) with s.49 / Rule 88A ITC set-off and the cash balance |
| 2B reconciliation | `/recon` | Purchase register matched against GSTR-2B/2A; each category explained with what to do; actions follow up with supplier, resolved, accept, ignore (gap1 P2-01); what-to-do names the s.16(4) ITC time limit, s.17(5) blocked credits and the Rule 37 180-day reversal (gap1 P2-12) |
| Books vs returns | `/returns-recon` | Month checks books vs GSTR-1, books vs GSTR-3B, GSTR-1 vs 3B, 3B ITC vs 2B, books ITC vs 3B with category and what to do; filed figures typed in (copy from books) (gap1 P2-01) |
| Returns tracker | `/returns` | Returns as a checklist with maker-checker; late fee and interest calculator |
| GSTR-9 annual | `/annual` | GSTR-9 working: tables 4, 6, 8 (8A / 8B / 8D) and 9 with books / filed / difference, month checks, differences explained (gap1 P2-01) |
| Notices | `/notices` | GST notices of the selected client (ASMT-10, ADT-01/02, DRC-01A, DRC-01, DRC-07, DRC-13, REG-03/17, RFD-08, CMP-05, APL-04): reference, reply due (as printed, no default period), hearing, order, demand / paid / stayed, appeal level and limitation, status recorded in any order, assignee; copied to the PracHub notice register (gap1 P1-04); gap1 P2-01: hearings history (every date to the register), reply draft sent to PracDraftDesk, next steps (start REG-18 / REG-21 / appeal job), reply-window hint for REG-17 / ASMT-10, new forms REG-19, REG-23, REG-31, DRC-01B, DRC-01C |
| Registrations & appeals | `/services` | Checklist jobs REG-01, REG-14 core / non-core, REG-16, REG-18, REG-21, RFD-11, APL-01 / APL-05: guidance, documents (copy to PracVault), cited time limit (unverified; PracHub engine first), pending returns, pre-deposit and limitation, generated draft sent to PracDraftDesk, steps in any order with evidence and maker-checker locks (gap1 P2-01) |
| Data checks | `/validation` | GSTIN, state code, HSN digits and rate checked with an explanation and a fix; scan of the month's invoices (gap1 P2-01) |
| E-invoice / E-way | `/einvoice` | E-invoice and e-way records; editable applicability thresholds |
| GSTR-8 (TCS) | `/gstr8` | E-commerce operator TCS entries, CSV import, amendments, JSON |
| GSTR-7 (TDS) | `/gstr7` | Workings for TDS deductors |
| Annual and tools | `/tools` | GSTR-9C, GSTR-5/6/10/11, RFD-01 refunds, HSN summary, Rule 42 reversal, place-of-supply helper, due-date extensions, settings |
| Rate sets | `/rate-sets` | The GST rate set with every value's citation, status and verification history; admins record a professional's verification |
| Client access (admin) | `/access` | Assign staff to each taxpayer; local-mode levels |

**Data & governance**
- Database: PostgreSQL 16 + Alembic in Docker (SQLite in dev and tests). UUID keys.
- Tables: users, settings, taxpayers, invoices, invoice_lines, period_inputs, gstr2b_entries, recon_results, return_filings, einvoice_records, eway_records, ecom_tcs_entries, return_workings, refund_claims, taxpayer_assignments, rate_set_verifications, gst_notices, gst_notice_hearings, gst_service_jobs (gap1 P2-01, Alembic `0009_p201`), audit_logs, outbox_events.
- Data held: GSTIN, PAN, counterparties and transaction values. No bank or portal credentials. **No encryption at rest.** Local-mode passwords use PBKDF2-SHA256 (200k iterations).
- Access: grant `app:pracgst:<level>` or `platform:admin` (local mode: `users.access_level`). **Viewer is read-only** (writes return 403 `read_only`). **Per-client access**: admins see every taxpayer; everyone else only taxpayers assigned to them (`taxpayer_assignments`, managed on Client access); others answer 404, lists and MCP tools are filtered.
- Statutory guard: unverified rate set = banner on every screen, `_UNVERIFIED-RATES` on downloaded JSON (`X-Rates-Verified` header), and the `reviewed` approval step is locked with the reason.
- Audit: each change writes an audit log row plus an outbox event in the same transaction.
- Maker-checker:
  - registration and appeal jobs: approval by someone other than the drafter; an appeal's approval also needs the verified rate set (gap1 P2-01);
  - approving a return needs prepared figures and a reviewer other than the preparer; self-approval is audited;
  - `MAKER_CHECKER=off` lets a one-person practice approve its own work;
  - filing needs the approval plus an ARN; refunds work the same way.
- Retention: not found. Cancelled invoices are kept for the documents-issued count.
- MCP tools: `find_taxpayers` and `list_returns` are internal; `get_return`, `recon_summary` and `list_refunds` are client_confidential. All min_level viewer.

**Services**
- Routers: auth, taxpayers, invoices, gstr (1/3B), gstr8 (7/8), recon, returns, einvoice, refunds, annual, dashboard, rate_sets, access_admin, platform (manifest + party webhook), portal (feeds `returns`, `calendar`).
- Worker: `python -m app.events --loop` sends the outbox to PracHub and re-pushes every GST notice to the PracHub register hourly (gap1 P1-04).
- Calls: PracAuth; PracHub (party link by GSTIN, then PAN; notice register `PUT /api/notices/sources/pracgst/gst_notice/{id}` after each save, key scope `notices:write`); PracVault (files the ARN acknowledgement of each filed return). No GST portal or IRP calls.
- Calls: PracAuth; PracHub (party link by GSTIN, then PAN; client messages through PracHub communications, gap1 P1-06); PracVault (files the ARN acknowledgement of each filed return). No GST portal or IRP calls.
- Calls (gap1 P2-01): PracDraftDesk `POST /api/service/drafts` (notice replies and job drafts; key scope `drafts`, template `DRAFTDESK_GST_TEMPLATE`); PracVault (document copies of a job, contract 6); PracHub `GET /api/compliance/resolve` for event time limits (none published yet, local cited table used).
- Federated search (contract 15, gap1 P1-08): `GET /api/search` for taxpayers and returns, limited to the taxpayers assigned to the person (admins all), GSTIN masked.

### PracTax
**What it does:** Income-tax practice management:
- old and new regime computation for individuals/HUFs, firms and companies (115BAA);
- presumptive income (44AD/44ADA/44AE);
- rate sets for FY 2025-26 (1961 Act) and tax year 2026-27 (2025 Act), every value cited, **unverified** until a professional's sign-off is recorded in the rate-set register;
- advance tax with 234B/234C interest;
- an ITR tracker (form suggestion, due dates, 234F fee, 234A interest);
- ITR preparation for ITR-1 to ITR-4 (gap1 P2-02): schedules, validation rules by category (A blocks upload, B defect risk, D adjustment risk, R reminder), JSON export marked NOT FOR UPLOAD (PracTax schema, never uploaded), AIS/TIS/26AS import and reconciliation, lot-wise capital gains (grandfathering, indexation option, set-off, carry-forward), foreign schedules FA/FSI/TR with foreign tax credit and Form 67 reminder, belated/revised eligibility, tax-audit link to PracAudit (Form 3CD progress);
- Form 15CA/15CB files as a checklist with evidence locks, maker-checker and UDIN (remittance data read from PracFEMA);
- appeals (CIT(A) Form 35, ITAT Form 36) with limitation dates, copied to the PracHub notice register;
- a notices log;
- a compliance calendar.

Due dates (gap1 P1-07): the compliance calendar reads due dates from the PracHub compliance engine (`due_source`, `due_warning` per event); the local table is the fallback.

TDS moved to PracTDS on 2026-11-02; PracTax keeps its old TDS tables for history.

**Ports / host:** `tax.db2.in` · web 5712 · dev API 8110 · dev web 5310

**Sidebar** (`frontend/src/components/Layout.tsx`)
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/` | Counts, overdue and upcoming items, ITR status counts, regime snapshot |
| Clients | `/clients` | Assessee master (PAN/TAN checks; the PAN's 4th letter must match the assessee type), compliance profile, PracHub link |
| Tax computation | `/compute` | Old vs new regime by FY, presumptive calculator, saved computations |
| Advance tax | `/advance-tax` | Plan from estimated income, instalments, payments, 234B/234C |
| ITR tracker | `/itr` | ITR checklist in any order (marking filed needs a date and ack, and a second person's approval: maker-checker), due dates, 234F/234A; "E-verify by" (30 days after filing, cited, unverified) on filed returns (gap1 P2-12); "Prepare" opens the preparation |
| (from ITR tracker) | `/itr/:id/prepare` | ITR-1 to ITR-4 preparation: schedules, capital-gains lots, foreign, AIS reconciliation, validation by category, JSON export (not for upload), tax-audit card, belated/revised options (gap1 P2-02) |
| Notices | `/notices` | Income-tax notices, with default response days for each section and a hearing date; `?focus=<id>` opens one from the PracHub register; each save is copied to the PracHub notice register (gap1 P1-04) |
| Appeals | `/appeals` | CIT(A)/ITAT appeals with limitation date, condonation flag; `?focus=<id>` from the PracHub register (gap1 P2-02) |
| Remittances (15CA/15CB) | `/remittances` | One checklist per foreign remittance: details, taxability, documents, 15CB draft, second-person review, UDIN, 15CA record (gap1 P2-02) |
| Compliance calendar | `/calendar` | Calendar generated from each client's profile; completion comes from the trackers |
| Rate sets | `/rate-sets` | Each rate set with every value's citation, status and verification history; admins record a professional's verification |
| Activity log (admin/manager) | `/activity` | Audit log of all writes |
| Users (admin, local mode) | `/users` | Local user management |
| Change password (local mode) | `/account` | Change your own password |
| (not in nav) | `/tds` | Notice that TDS has moved to PracTDS |

**Data & governance**
- Database: SQLite by default (Docker volume). PostgreSQL 16 is optional via `docker-compose.postgres.yml`. Alembic runs at startup.
- Tables (notices gained `hearing_date`, migration 0005_p104, gap1 P1-04): users, clients, tax_computations, the old TDS tables (history only), advance_tax_plans/payments, itr_filings, notices, calendar_completions, rate_set_verifications, audit_logs, outbox_events; gap1 P2-02 (migration 0006_p202): itr_preparations, ais_imports, remittance_jobs, tax_appeals. Services called (P2-02): PracAudit and PracFEMA read with the person's own PracAuth token (`PRACAUDIT_URL`, `PRACFEMA_URL`); appeals pushed to the PracHub notice register as record type `appeal`.
- PII: PAN, TAN, date of birth, income estimates, IP addresses in the audit log. **No encryption at rest.**
- Authentication: PBKDF2-SHA256. In local mode, a password change revokes older tokens, and logins are throttled.
- Access: grant `app:practax:<level>`. **Viewer is read-only** (writes return 403 `read_only`). The activity log is admin/manager only.
- Audit: every write is audited in the same transaction, and a test enforces it (`test_every_write_is_audited`).
- **Maker-checker** on ITR filing: "Prepared for review" and "Approved by a second person"; filing statuses open only after a reviewer other than the preparer approves (`MAKER_CHECKER=off` allows self-approval, audited).
- Statutory guard: unverified rate set = banner on dependent screens, watermark row on the CSV export, and "Mark final" on a saved computation is locked with the reason.
- Deletion: deleting a client cascades to all of its records. No retention policy.
- CSV exports escape formula cells (`= + - @ TAB CR`). Other known weakness: tokens sit in `localStorage`.
- MCP tools: `find_clients`, `compliance_calendar`, `list_itr_filings` and `list_tds_returns` are internal; `list_notices` is client_confidential. All min_level viewer.

**Services**
- Routers: auth, clients, tax, rate_sets, tds (history), advance_tax, itr, notices, calendar, dashboard, activity, users, platform, portal, search (`GET /api/search`: clients, ITR filings, notices; PAN masked; contract 15, gap1 P1-08).
- Worker: sends the outbox to PracHub and re-pushes every notice to the PracHub notice register hourly (gap1 P1-04).
- Portal feeds: `itr`, `advance_tax`, `calendar`.
- Calls: PracAuth, PracHub (parties, events, notice register `PUT /api/notices/sources/practax/notice/{id}`), PracClientPortal. Old TDS data is copied over by PracTDS's `import_from_practax.py`. No income-tax portal calls.

### PracVault
**What it does:** Document management for the firm:
- a folder tree and documents for each client, with an upload allowlist, magic-byte checks, SHA-256 duplicate detection, preview, soft delete and purge;
- versions with restore, and search;
- document-request checklists;
- secure share links (expiry, password, download cap, revoke);
- retention policies with legal hold, and an audit log.

It is the **platform store for final documents filed by other apps** (contract 6). It also holds clients' **government-portal logins** and the **portal job queue** used by pracAuto and PracAutoDex (contract 8, decision D-25).

**Ports / host:** `vault.db2.in` · web 5722 · dev API 8130 · dev web 5330

**Sidebar** (`frontend/src/components/Layout.tsx`)
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/` | Storage usage and activity summary |
| Clients | `/clients`, `/clients/:clientId` | Client list. The detail page opens the folder and document explorer: upload, versions, metadata, show or hide to the client |
| Search | `/search` | Document search |
| Requests | `/requests` | Every app's document requests to clients (filter by requesting app): "n / total done", confirmations with time and client user (gap1 P1-03) |
| Portal logins | `/portal-jobs` | Government-portal logins (GST, income tax, TRACES, MCA), the job queue, agent tokens (state revoked/expired, "PracSphere access ended" when PracAuth removed the grant) |
| Share links | `/shares` | Create and revoke share links; see downloads |
| Trash | `/trash` | Soft-deleted documents: restore, or purge (admin only) |
| Retention | `/retention` | Retention policies for each document type, documents past retention, legal hold |
| Audit log (admin) | `/audit` | Audit log viewer with the chain sequence; **Verify chain** shows Intact or Broken at entry #n |
| (public) | `/s/:token` | Public share download page |

**Data & governance**
- Storage: SQLite in a Docker volume (live). Since gap1 P0-08 PostgreSQL 16 + Alembic are ready (compose service `db`, profile `postgres`) with a tested move tool; **Sai runs the live move** (IDG-1-007). Files sit on local disk behind `StorageBackend` (opaque keys); S3 is an interface only.
- Tables: users, clients, folders, documents, document_versions, request_lists/items (requester app, engagement, confirmations; gap1 P1-03), request_notices, share_links, retention_policies, audit_logs (hash-chained), audit_chain_head, portal_idempotency, outbox_events, portal_credentials, portal_jobs, agent_tokens.
- Secrets:
  - **Portal logins:** passwords are Fernet-encrypted (`CREDENTIALS_KEY`) and usernames are shown masked. An admin-only reveal needs a reason and is audited (`credential.revealed`). A job claim decrypts the login once for the agent, and that is audited too.
  - **Agent tokens** (`pva_…`): stored as SHA-256, shown once, valid up to 30 days, revocable. In pracauth mode every agent call re-checks the person's live `app:pracvault` grant at PracAuth (cached at most 60 s; PracAuth unreachable = refused); a removed grant revokes all their tokens.
  - **Share tokens:** 256-bit, stored as a digest, with an optional scrypt password. Per-IP rate limit and password lockout.
  - **User passwords:** scrypt. Logins are throttled to 10 per IP per 5 minutes.
  - **Documents:** not encrypted at rest by the app; encrypted-disk runbook ready (gap1 P0-08, Sai's step).
- Access:
  - `app:pracvault:admin` (or `platform:admin`) maps to admin; manager, member and viewer all map to staff. There is no read-only role.
  - Admin-only actions: audit view, users, purge, legal hold, retention changes, client delete, and adding, editing, revealing or removing portal credentials.
- Audit: covers every state change and every file access. **Tamper-evident since gap1 P0-08:** SHA-256 hash chain with a head row; `GET /api/audit/verify`, `python -m app.audit_chain verify`.
- Retention:
  - `retention_policies(doc_type, years)`; legal hold blocks disposal.
  - Contract 13 (gap1 P1-09): `GET /api/governance/retention` (one class per document type, plus finished portal jobs after 1 year) and `POST /api/governance/purge` (PracHub key or admin; dry run by default; the document's own legal hold and PracHub holds both apply; deletion needs `GOVERNANCE_PURGE_ENABLED=true`). Nothing is erasable on request: client documents keep their statutory period.
  - **No automatic purge, by design.** Soft delete, then purge by an admin.
  - A client can't be deleted while it has documents.
  - Removing a portal login erases its username and password but keeps the row, so job history stays readable.
- Maker-checker: none.
- MCP tools (**metadata only**): `find_clients`, `list_document_requests` and `list_portal_jobs` are internal; `search_documents` is client_confidential.

**Services**
- Staff APIs: clients, documents, requests, shares, retention, audit, dashboard; `GET /api/search` (contract 15, gap1 P1-08): clients and live document metadata, never notes, files, storage keys or share links.
- Public APIs: auth, share page.
- `portal_jobs.staff`, plus `/api/agent/*` for agents (`X-Prac-Agent-Token`, PracAuth grant re-check per call).
- `portal`: PracClientPortal feeds for documents, folders, requests, uploads and client confirmations (gap1 P1-03).
- `service_requests` (gap1 P1-03): **central document requests** for every app (scope `requests`): an app raises a request (items `document` or `confirmation`, `engagement_id`, due date), sees only its own, and reads a notice inbox when the client uploads or confirms; events `request.item_received|item_confirmed`; requests with an engagement are registered as PracHub engagement links (contract 10).
- `service_documents`: other apps file documents here (scope `documents`; `POST /parties/{party_id}/documents`, `/versions`).
- PracHub party webhook.
- Worker: sends the outbox to PracHub (`document.shared`, `request.created`, `request.item_due`).
- Backups: PracDevOps copies the SQLite file and the document folder (gap1 P0-08).
- Used by: PracGST (acknowledgements), PracDraftDesk and PracAudit (final documents), PracClientPortal, pracAuto and PracAutoDex. The agents stop at CAPTCHA, OTP and DSC, and nothing is filed automatically. Email and WhatsApp reminders are not built.

### PracAudit
**What it does:** Assurance and registers app for CA/CS firms. It covers:
- audit engagements: auditor appointments with ADT-1 data, programs, team, work papers, review notes, findings, CARO 2020 and 3CD clauses, deliverables, sign-off with UDIN;
- specialised audit programmes (gap1 P2-04): built-in, versioned programmes for statutory (CARO links), tax (3CD links), internal, secretarial, stock, bank branch and concurrent audits; sampling; procedure evidence in PracVault; review points and quality review; report drafts through PracDraftDesk;
- an explainable risk score for each client;
- a register of regulatory notices from ROC/MCA, NCLT, RBI, SEBI, labour and similar authorities (GST and income-tax notices live in PracGST and PracTax);
- a firm knowledge base, and a read-only view of PracROC's DSC register (gap1 P1-05).

IP moved out to PracIPR on 2026-11-02 (no IP route, screen or feed left, tested in gap1 P1-05). Core v1 was built on 2026-10-27.

**Ports / host:** web 5732, dev 5731, API 8730, db 6731. The host `audit.db2.in` is still only proposed.

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Tiles for open, completed and overdue audits; overdue deliverables; high-risk findings; hours against budget; appointments ending within 90 days; notices due; client risk; DSCs expiring within 30 days |
| Audits | `/audits`, `/audits/:id`, `/audits/findings` | The engagement is a checklist on its Overview tab (gap1 P1-05; nine steps since gap1 P2-04 with programme and quality review; any order, green when done, n / total, each row with its action; locks only for evidence or maker-checker, with the reason). Engagements: team, independence, Programme (procedures as a checklist: any order, done with its own evidence, second-person review), Sampling (CSV population, MUS / random / systematic / judgemental, size calculator, recorded seed, re-draw check), work papers, review notes, findings, CARO, Quality review (review points log, readiness, EQCR), Report drafts (from completed items, sent to PracDraftDesk), deliverables (UDIN + PracVault document), status history (gap1 P2-04). Also a findings list across all engagements |
| Appointments | `/appointments` | Section 139/140 auditor appointments, ADT-1 deadlines, rotation-limit warnings, the auditor master and audit programs (built-in or firm, versioned; required evidence, reporting items, sampling; unverified-content notice) |
| Risk | `/risk`, `/risk/:partyId` | Client risk dashboard with distribution, common risk factors and a breakdown per client. Scored nightly from other apps' signals |
| Notices | `/notices` | Regulatory notices register: hearings, replies, PracVault documents, status history, Excel export; every create, change, hearing and reply is copied to the PracHub notice register (gap1 P1-04) |
| DSC | `/dsc` | PracROC's DSC register, read-only (gap1 P1-05): expiry, custody, status, "Open in PracROC". Adding, renewals and custody changes are done in PracROC; the write API answers 410 |
| Knowledge base | `/kb`, `/kb/:slug` | Firm procedures and checklists, with categories, versions and draft/published states. Client-visible articles also appear in the portal |
| Calendar | `/calendar` | Report due dates, ADT-1 deadlines, notice hearings and DSC expiries, with a personal iCal feed |
| Audit log (admin) | `/admin/audit-log` | Every change, newest first (also sent to PracHub) |

**Data & governance**
- Own PostgreSQL 16 database `pracaudit`, about 51 tables. Main tables:
  - auditors and appointments;
  - program templates (built-in key and revision since gap1 P2-04);
  - procedure_evidence, sample_populations, samples, review_points and report_drafts (gap1 P2-04, migration `0002_p204_programmes`; populations keep parsed rows and the file's SHA-256, never the file);
  - engagements, plus work_papers, review_notes, caro_responses, tax_audit_clauses, findings and deliverables;
  - risk rule sets, runs and scores;
  - notices; dsc_certificates, dsc_custody and dsc_renewals are legacy since gap1 P1-05 (read only by the export tool, to be dropped after the copy to PracROC);
  - KB articles and their versions;
  - the standard platform tables: party_snapshots, users, audit_logs, outbox_events, alert_marks, job_runs.
- No local master data. Parties come from the PracHub `party_id`, staff from the PracHRMS `employee_id`, and files are PracVault ids. The app stores no file bytes itself.
- PAN is encrypted at rest with Fernet (`FIELD_ENCRYPTION_KEY`) and masked by default. Only manager and above can reveal it (`?reveal_pan=1`), and every reveal is audited. DSC PINs are never stored. Portal feeds drop internal notes and mask PAN.
- Access is controlled by the `app:pracaudit:<viewer|member|manager|admin>` grant. Inside an engagement there is a second layer: team access (view/edit/review), a partner role for sign-off and an EQCR role. Every table carries `tenant_id`.
- Approvals:
  - sign-off is by the partner only and needs a UDIN;
  - fieldwork needs independence declarations from the team;
  - signed-off engagements are locked, and reopening needs a manager plus a reason.
- **Programme checklist and quality review (gap1 P2-04):** a procedure is done only with its own evidence (conclusion, PracVault document, sample when required) and reviewed by a second person; review points are cleared by someone other than the responder; sign-off and every deliverable issue need the review cleared (no open point, done procedures reviewed, EQCR); the engagement partner cannot clear EQCR. Standards and sampling factors are cited and unverified.
- **Rule 3 (closed by gap1 P1-05):** the engagement is a checklist. Planning / fieldwork / review are recorded markers; sign-off works from any of them once its evidence is there (work papers cleared by a reviewer other than the preparer, notes closed, representation letter, EQCR); issue and close open only after the partner's sign-off; close also needs an issued report deliverable and no open high-risk finding. No "next step" button.
- Retention and legal hold (gap1 P1-09, contract 13): audit engagement files 7 years from the report (ICAI SQC 1 para 83 / SA 230, unverified), closed notices 8 years, expired DSC records 3 years; PracHub legal holds (party, record, app) block deletion; dry run by default, deletion needs `GOVERNANCE_PURGE_ENABLED=true` and `confirm`. Appointments, risk scores and the knowledge base have no class yet.
- MCP tools are read-only with min_level viewer. `list_engagements` is internal data; the others are client_confidential.

**Services**
- Routers: appointments, engagements, programme (gap1 P2-04: programme apply, procedures, evidence, populations, samples, review points, quality review, report drafts), calendar (iCal), risk, registers (notices, DSC), kb, portal, meta, platform, search (`GET /api/search`: engagements and notices of the person's tenant; contract 15, gap1 P1-08).
- Worker:
  - every 15 s, sends the outbox to PracHub;
  - nightly after 02:00 IST, runs `notice_alerts`, `appointment_deadlines`, `deliverables_overdue` and `risk` (`dsc_expiry` is a no-op since gap1 P1-05: PracROC reminds);
  - hourly, re-pushes every notice to the PracHub notice register (gap1 P1-04).
- MCP tools: `list_engagements`, `get_engagement`, `list_notices`, `dsc_expiring` (reads PracROC's register).
- Portal feeds: deliverables, notices, dsc (passed on from PracROC), kb.
- DSC source (gap1 P1-05): PracROC `GET /api/int/dsc-register` with `PRACROC_URL`, `PRACROC_SERVICE_KEY` (scope `dsc`), `PRACROC_WEB_URL`; not configured or unreachable is shown as such. Legacy rows leave with `tools/export_dsc_for_pracroc.py` (no PAN).
- Calls: PracHub (parties, events, notice register `PUT /api/notices/sources/pracaudit/notice/{id}`; internal notes and summaries are never sent), PracHRMS (staff), PracDraftDesk (board resolutions; report drafts through `POST /api/service/drafts` with `DRAFTDESK_SERVICE_KEY`, scope `drafts`, templates `pracaudit_<kind>`, gap1 P2-04), PracVault (deliverables and procedure evidence, `POST /api/service/parties/{party_id}/documents`, contract 6). Risk signals come from the other apps' `/api/risk-signals`, but most source apps don't serve it yet, so scores are partial. PracVault and PracROC ids are typed in by hand for now.

### PracIPR
**What it does:** Intellectual-property app, split out of PracAudit on 2026-11-02; the only home of IP records (contracts updated by gap1 P1-05, IDG-1-009). It covers:
- a trademark portfolio, with add-by-application-number and CSV/Excel import;
- examination reports, oppositions and hearings;
- renewal, grace and restoration dates;
- patent, design and copyright matters with statutory deadlines;
- work checklists for 12 work types (TM search/filing, exam reply, hearing, opposition, renewal, patent FER, and so on);
- a Trade Marks Journal watch.

**Ports / host:** web 5742, dev 5741, API 8740, db 6741 · `ipr.db2.in`

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Counts of trademarks (registered, objected, opposed), patents, designs and copyrights; deadlines in the next 90 days and overdue; open work |
| Trademarks | `/trademarks`, `/trademarks/:id` | The portfolio. Each mark's page shows its deadlines, work, exam reports, oppositions and hearings |
| Patents, designs, © | `/matters`, `/matters/:id` | Patent, design and copyright matters, with deadlines computed from the statutes |
| Work | `/work`, `/work/:id` | Checklists for searches, filings, replies, hearings and renewals. Steps can be done in any order; filing steps open only after another person reviews |
| Deadlines | `/deadlines` | Every open statutory deadline across all IP types |
| Journal watch | `/watch` | Watch codes, and conflicting marks found in the Trade Marks Journal (entered by hand) |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database. Tables: trademarks, tm_objections, tm_oppositions, tm_hearings, tm_watch_codes, tm_watch_hits, ip_matters, ip_deadlines, ip_documents, work_items, work_steps, plus the standard platform tables.
- No field encryption. MCP output masks identifiers. Service keys are stored as SHA-256 hashes. Documents are referenced by PracVault id.
- Grant `app:pracipr:<level>`:
  - viewer: read and reports;
  - member: create, edit and work on items;
  - manager: adds the audit feed;
  - admin: adds the audit-log page.
- Maker-checker: the reviewer must be someone other than the preparer, and filing opens only after review. Evidence locks: a step that produces a paper needs its PracVault id, and a filing step needs the filing reference.
- Retention (gap1 P1-09, contract 13): classes in `backend/app/services/retention.py` with cited, unverified periods (8 years after closure or the end of the financial year; see the app's `docs/security-and-privacy.md`); `GET /api/governance/retention`, `POST /api/governance/purge` (dry run by default; deletion needs `GOVERNANCE_PURGE_ENABLED=true`, `confirm` and PracHub legal holds). Nothing runs on a schedule. Data, access, backups and gaps: `docs/security-and-privacy.md` (gap1 P0-09).
- MCP tools are read-only with min_level viewer. `get_job` is client_confidential; the rest are internal.

**Services**
- APIs: trademarks (including import), matters, watch, deadlines/renewals, dashboard, XLSX reports, work checklists.
- Worker: sends the outbox every 15 s and runs the `ip_deadlines` alerts nightly.
- MCP tools: `list_jobs`, `get_job`, `renewals_due`, `find_trademarks`.
- Portal feeds: `trademarks` (client-visible marks only), `ip-matters`, `calendar`. Fail closed since gap1 P1-03: off unless `PORTAL_ENABLED`, `X-Prac-Tenant` and `X-Prac-On-Behalf-Of` required, and a party is served only after staff switch on **Share on client portal** on the party page (`portal_shares`, member+, audited). Also serves `/api/risk-signals` to PracAudit.
- Calls PracHub and PracHRMS. There is no IP India connection. `tools/import_from_pracaudit.py` migrates the old IP rows from PracAudit.

### PracTDS
**What it does:** TDS/TCS compliance. It covers:
- deductors (one per TAN);
- deductee deduction rows, with s.201(1A) interest when late;
- ITNS 281 challans, with late deposits flagged;
- quarterly statements: 24Q/26Q/27Q/27EQ up to FY 2025-26, and Forms 138/140/144/143 under the Income-tax Act 2025 from FY 2026-27;
- the s.234E / s.427 late fee and Form 16/16A due dates;
- work checklists (statement, correction, TRACES default, notice, Form 13, TAN application);
- calculators.

Due dates (gap1 P1-07): new statements take their due date from the PracHub compliance engine; `services/tdsrules.py` is the fallback.

There is an import tool for the old PracTax TDS register.

**Ports / host:** web 5752, dev 5751, API 8750, db 6751 · `tds.db2.in`

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Active deductors, statements overdue or due within 30 days, late challans, deductions with no challan, open defaults and notices |
| Deductors | `/deductors`, `/deductors/:id` | Each TAN the firm handles, with "this quarter in the books" and its checklists |
| Statements | `/returns` | Quarterly statements: due date, filing token, late fee, checklist. One click creates the year's statements |
| Challans | `/challans` | Tax deposits, with late ones flagged (due the 7th of the next month; 30 April for March) |
| Deductions | `/deductions` | Deductee rows: amount, rate, date, the paying challan, interest when late |
| Work | `/work`, `/work/:id` | Checklists for statements, corrections, TRACES defaults, notices and certificates |
| Deadlines | `/deadlines` | Unfiled statements and monthly deposit dates |
| Calculators | `/calculators` | Interest on late deduction or payment, and the late filing fee |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database. Tables: deductors, deductions, challans, tds_returns, work_items, work_steps, plus the platform tables.
- Data minimisation: only the last 4 characters of a deductee's PAN are stored. MCP output masks identifiers. Service keys are stored hashed.
- Grant `app:practds:<level>`: viewer reads and exports; member creates, edits and generates statements; manager adds the audit feed; admin adds the audit-log page.
- Maker-checker: the reviewer must not be the preparer. The review step can't be skipped or marked N/A, and filing opens only after it. Evidence locks require a PracVault id or a reference number.
- Retention (gap1 P1-09, contract 13): classes in `backend/app/services/retention.py` with cited, unverified periods (8 years after closure or the end of the financial year; see the app's `docs/security-and-privacy.md`); `GET /api/governance/retention`, `POST /api/governance/purge` (dry run by default; deletion needs `GOVERNANCE_PURGE_ENABLED=true`, `confirm` and PracHub legal holds). Nothing runs on a schedule. Data, access, backups and gaps: `docs/security-and-privacy.md` (gap1 P0-09).
- MCP tools are read-only with min_level viewer. `get_job` and `list_returns` are client_confidential.

**Services**
- APIs: deductors, deductions, challans, statements, section rates, calculators (`/calc/interest`, `/calc/late-fee`), deadlines, dashboard, reports, work checklists.
- Worker: sends the outbox and runs the nightly `statement_due` alerts.
- MCP tools: `list_jobs`, `get_job`, `deadlines`, `list_returns`.
- Portal feeds: `tds-returns` (TAN masked), `calendar`. Fail closed since gap1 P1-03: off unless `PORTAL_ENABLED`, `X-Prac-Tenant` and `X-Prac-On-Behalf-Of` required, and a party is served only after staff switch on **Share on client portal** on the party page (`portal_shares`, member+, audited).
- Calls PracHub and PracHRMS. There is no TRACES or e-filing connection and no FVU generation.

### PracFEMA
**What it does:** FEMA/RBI reporting. It covers:
- inward and outward investment transactions; each suggests its RBI form and can raise the filing;
- for FDI money, the 60-day allotment and 15-day refund deadlines;
- filings: FC-GPR, FC-TRS, CN, DI, ESOP, LLP-I/II, Form OI, ECB, ECB-2, FLA and APR, with computed due dates, AD bank acknowledgement and a late submission fee (LSF) estimate;
- work checklists for 8 types of work, including compounding.

Due dates (gap1 P1-07): FLA and APR due dates come from the PracHub compliance engine; event-triggered forms stay local.

**Ports / host:** web 5762, dev 5761, API 8760, db 6761 · `fema.db2.in`

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Filings overdue or due within 30 days, filings waiting for acknowledgement, FDI waiting for allotment or past 60 days, open compounding cases |
| Transactions | `/transactions` | Inward and outward investments, each with its suggested form and due date |
| Filings | `/filings` | FIRMS and RBI returns: due date, LSF estimate, checklist. Also generates the annual FLA and APR returns |
| Work | `/work`, `/work/:id` | Checklists for FIRMS filings, annual returns, Form OI and compounding |
| Deadlines | `/deadlines` | Unfiled filings, and FDI money still waiting for share allotment |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database. Tables: fema_transactions, fema_filings, work_items, work_steps, plus the platform tables.
- No field encryption. MCP output masks identifiers. Service keys are stored hashed.
- Grant `app:pracfema:<level>`. The levels follow the same pattern as PracTDS.
- Maker-checker and evidence locks work as in PracTDS.
- Retention (gap1 P1-09, contract 13): classes in `backend/app/services/retention.py` with cited, unverified periods (8 years after closure or the end of the financial year; see the app's `docs/security-and-privacy.md`); `GET /api/governance/retention`, `POST /api/governance/purge` (dry run by default; deletion needs `GOVERNANCE_PURGE_ENABLED=true`, `confirm` and PracHub legal holds). Nothing runs on a schedule. Data, access, backups and gaps: `docs/security-and-privacy.md` (gap1 P0-09).
- MCP tools are read-only with min_level viewer. `get_job` and `list_filings` are client_confidential.

**Services**
- APIs: transactions, filings, `annual/generate`, calculators (`/calc/due`, `/calc/lsf`), deadlines, dashboard, reports, work checklists.
- Worker: runs the nightly `filing_due` and `fdi_allotment` alerts.
- MCP tools: `list_jobs`, `get_job`, `deadlines`, `list_filings`.
- Portal feeds: `fema-filings`, `calendar`. Fail closed since gap1 P1-03: off unless `PORTAL_ENABLED`, `X-Prac-Tenant` and `X-Prac-On-Behalf-Of` required, and a party is served only after staff switch on **Share on client portal** on the party page (`portal_shares`, member+, audited).
- There is no FIRMS or FLAIR connection; references and acknowledgements are entered by hand.

### PracLicenses
**What it does:** Business licences and registrations. It covers:
- a licence register: trade licence, S&E, FSSAI, factory, drug, fire NOC, pollution CTE/CTO, IEC, Udyam, PT, CLRA, RERA and others. A catalogue supplies the default authority, term and lead time for each type;
- obligations under each licence (recurring ones roll forward when done);
- work checklists: new, renewal, amendment, surrender, inspection/notice, periodic return;
- playbooks: a checklist, a guidance-only workflow and a SIPOC guidance note for each job. These include firm registration (Form No. 1, s.58), with links to PracDraftDesk.

Due dates (gap1 P1-07): not converted to the PracHub compliance engine; renewal dates come from each licence's validity (decision logged).

**Ports / host:** web 5772, dev 5771, API 8770, db 6771. Host `licenses.db2.in` (live tunnel, config, manifest and `PLATFORM-CONTRACTS.md` agree since gap1 P2-13); the PracHub launcher tile opens the manifest `web_url`.

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Licences total, active, due for renewal, expired and expiring within 30 days; overdue obligations; open applications |
| Licences | `/licenses`, `/licenses/:id` | Every licence a client holds (number, authority, validity, renewal start), with its obligations and work |
| Obligations | `/obligations` | Returns and duties due under the licences |
| Work | `/work`, `/work/:id` | Checklists for applications, renewals, amendments, inspections and returns. The "usual order" shown is guidance only |
| Playbooks | `/playbooks`, `/playbooks/:kind` | Library of how each job is done: checklist, usual order and guidance note |
| Deadlines | `/deadlines` | When to start each renewal, plus expiries and obligations |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database. Tables: licenses, license_obligations, work_items, work_steps, plus the platform tables.
- No PAN handling or encryption. MCP output masks identifiers. Service keys are stored hashed.
- Grant `app:praclicenses:<level>`:
  - viewer: read;
  - member: create, edit, renew and work on jobs;
  - manager: adds the audit feed;
  - admin: adds the audit-log page.
- Maker-checker and evidence locks work as in the other compliance apps.
- Retention (gap1 P1-09, contract 13): classes in `backend/app/services/retention.py` with cited, unverified periods (8 years after closure or the end of the financial year; see the app's `docs/security-and-privacy.md`); `GET /api/governance/retention`, `POST /api/governance/purge` (dry run by default; deletion needs `GOVERNANCE_PURGE_ENABLED=true`, `confirm` and PracHub legal holds). Nothing runs on a schedule. Data, access, backups and gaps: `docs/security-and-privacy.md` (gap1 P0-09).
- MCP tools are read-only with min_level viewer. `get_job` is client_confidential.

**Services**
- APIs: licenses, license-types catalogue, obligations, deadlines, dashboard, reports, work checklists and playbooks.
- Worker: runs the nightly `licence_expiry` and `obligations_due` alerts.
- MCP tools: `list_jobs`, `get_job`, `deadlines`, `find_licences`.
- Portal feeds: `licenses`, `calendar` (expiries, open obligations). Fail closed since gap1 P1-03: off unless `PORTAL_ENABLED`, `X-Prac-Tenant` and `X-Prac-On-Behalf-Of` required, and a party is served only after staff switch on **Share on client portal** on the party page (`portal_shares`, member+, audited).
- Links to PracDraftDesk only through the browser. There is no connection to the issuing portals (GHMC, FoSCoS, TS-iPASS, DGFT).

### PracTrade
**What it does:** Import and export (foreign-trade) compliance, built 2026-11-04 by gap1 P3-03 (branch `gap1/p3-03`, pending deploy). It covers:
- IEC profiles (IEC, status, branches, ports, AD codes, RCMC, LUT reference, link to the PracLicenses IEC record) and the yearly April-June IEC update on the DGFT portal as a checklist; IEC modification;
- a shipment register: exports (shipping bill, let export order) and imports (bill of entry, out of charge), each with a document checklist (invoice, packing list, SB / BoE reference, bill of lading, certificate of origin, insurance, GST LUT or IGST);
- export incentive claims on shipping bills (RoDTEP, RoSCTL, drawback, supplementary drawback) with their time limits and a claim checklist;
- Advance Authorisation and EPCG: export obligation worked out (EPCG 6 x duty saved, AA as on the authorisation), EO period and extension, EPCG block 1 (50% in 4 years), exports counted, EO discharge / redemption checklist.

Due dates (contract 14): rules `TRADE-IEC-UPDATE`, `TRADE-AA-EO`, `TRADE-EPCG-BLOCK1`, `TRADE-EPCG-EO`, `TRADE-RODTEP-CLAIM`, `TRADE-DBK-SUPPL` in the PracHub compliance engine (all unverified); a cited local table is the fallback, and every date shows its source and an Unverified tag. Nothing is filed on DGFT or ICEGATE.

**Ports / host:** web 5792, dev 5791, API 8790, db 6791 · `trade.db2.in` (Cloudflare route and PracAuth return origin: Sai)

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Unverified-dates banner; IEC profiles, shipments with open documents, claims to file, active authorisations, overdue; due in 60 days; open work |
| IEC profiles | `/iec`, `/iec/:id` | Profiles with the next annual update (date, source, citation); "Open the update checklist" |
| Shipments | `/shipments`, `/shipments/:id` | Register; shipment workspace with the document checklist, incentive claims, PracFEMA realisation card, PracGST card |
| Incentive claims | `/incentives` | RoDTEP / drawback claims with their time limits |
| Authorisations | `/authorisations`, `/authorisations/:id` | AA / EPCG with EO value, how it is worked out, progress overall and block 1, exports counted, redemption checklist |
| Work | `/work`, `/work/:id` | Every checklist (IEC update / modification, shipment documents, claims, redemption) |
| Deadlines | `/deadlines` | IEC updates, claims, EO and block-1 dates, 30 to 730 days ahead |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database (Alembic `0001`). Tables: iec_profiles, shipments, incentive_claims, authorisations, eo_exports, work_items, work_steps, party_snapshots, plus the platform tables.
- Grant `app:practrade:<level>`: viewer reads (IEC masked); member creates, edits and ticks; manager adds the audit feed; admin the audit-log page. Maker-checker on IEC update / modification, claims and redemption (review by someone other than the preparer; filing, credit and EODC steps open after it). Statuses are recorded facts, never locks.
- The IEC is PAN-like: masked to the last 4 in lists, deadlines, MCP and audit labels. No field encryption; no retention endpoint yet (`docs/security-and-privacy.md`).
- MCP tools (read only, min_level viewer): `list_jobs`, `get_job` (client_confidential), `deadlines`, `list_shipments` (client_confidential), `list_authorisations` (client_confidential).

**Services**
- APIs: IEC profiles and annual update, shipments and realisation, incentive claims, authorisations and EO exports, `calc/eo`, deadlines, dashboard, rules, work checklists, PracHub party webhook.
- Calls: PracHub parties, events, engagement links (contract 10), compliance engine due dates, resolve and obligation links (contract 14); PracFEMA `GET /api/int/export-realisation` (**proposed**, not served by PracFEMA yet: the card says "Not connected"); PracHRMS staff. PracGST LUT and refunds: references and a link only.
- Worker: outbox delivery only (no due-date alerts yet).

---

### PracNGO
**What it does:** Built 2026-11-04 by gap1 P3-01 (branch `gap1/p3-01`, pending deploy). Compliance for trusts, societies and Section 8 companies:
- entity profile linked to the PracHub party (kind, state, objects, Darpan ID, PAN encrypted and shown as the last 4), trustees / governing body;
- registrations with validity and the date the renewal must be filed: 12AB and 80G (provisional and regular, Form 10A/10AB), FCRA (FC-3C), CSR-1, Darpan, trust deed, society; windows cited and unverified;
- donor register (ID numbers encrypted, masked everywhere) and donations with receipt numbers; cash above Rs 2,000 flagged (s.80G(5D)); Form 10BD export in the e-filing column order (manager+, audited);
- FCRA separation: foreign receipts only into the designated FCRA account, domestic money never into an FCRA account, foreign utilisation only from FCRA accounts and never above the unspent balance; administrative share against the 20% cap; quarterly receipts;
- projects and grants (domestic, foreign, CSR) with utilisation certificates approved by a second person;
- checklists (Rule 3): annual compliance per entity and FY (10BD, 10BE, 10B, Form 10, 9A, ITR-7, FC-4, FCRA quarterly, state filing), 12AB/80G registration, 10AB renewal, FCRA renewal, CSR-1. Any order; each filing opens after its own review by someone other than the preparer; steps for registrations not held start "not applicable" (undoable).

Due dates (P1-07 engine): rules `NGO-10BD`, `NGO-10BE`, `NGO-FORM10`, `NGO-9A`, `NGO-10B`, `NGO-ITR7`, `NGO-FC4`, `NGO-FCRA-QTR` seeded unverified in PracHub (migration `0009_p301_ngo_rules`); PracNGO reads them through `/api/compliance/due-dates` with its local table as fallback (`due_source`, warning). Registration renewals are computed locally from each certificate. ITR-7 computation stays in PracTax; Section 8 ROC filings in pracROC.

**Ports / host:** web 5782, dev 5781, API 8780, db 6781 (dev fake PracAuth/PracHub 8784). Host `ngo.db2.in` (Cloudflare route for Sai).

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Entities, renewals due / overdue / expired, open checklists and projects, UCs awaiting approval; dates due in 90 days (unverified) |
| Entities | `/entities`, `/entities/:id` | Entity list; entity workspace with tabs Profile, Registrations, Donations and 10BD, FCRA, Projects and UCs, Checklists, Client portal |
| Registrations | `/registrations` | Every registration, soonest renewal first, filter by standing |
| Checklists | `/work`, `/work/:id` | Checklists with "n / total done", green done steps, lock reasons (evidence, maker-checker), due date per filing |
| Deadlines | `/deadlines` | Renewals and statutory dates for entities holding the registration, engine or local source shown |
| Audit log (admin) | `/admin/audit-log` | Every change in the firm's PracNGO data |

**Data & governance**
- Own PostgreSQL 16 database (Alembic `0001_initial`): entities, governing_members, registrations, bank_accounts, donors, donations, projects, utilisations, utilisation_certificates, work_items, work_steps, portal_shares, party_snapshots, users, audit_logs, outbox_events.
- PAN and donor ID numbers Fernet-encrypted with `PII_KEY` (fail closed when missing) and shown as the last 4; bank account numbers never stored (last 4 only); party snapshots keep identifiers masked. The full donor ID appears only in the 10BD file.
- Grant `app:pracngo:<level>`: viewer reads; member creates, records and ticks; manager adds the 10BD export, audit feed and retention; admin adds the audit-log page and purge.
- Donor and donation audit rows stay local (not sent to PracHub); entity, registration, project, UC and checklist events go to PracHub (contract 2).
- Retention (contract 13): donations and utilisation entries 11 years after the FY (rule 17AA, unverified), finished checklists 8 years (firm policy); PracHub legal holds honoured; dry run by default.
- MCP tools read only, min_level viewer, no donor data.

**Services**
- Calls PracHub (party master, events, compliance engine, legal holds). Serves portal feeds `registrations`, `calendar`, `documents` (off unless `PORTAL_ENABLED`, tenant and on-behalf-of required, party shared by staff; never donors). Federated search types `entity`, `registration`, `project`. MCP tools `find_entities`, `get_entity`, `deadlines`, `get_checklist`.
- Worker: outbox delivery only. No connection to the income-tax, FCRA or MCA portals; certificates and UCs are referenced by PracVault id (no upload from PracNGO yet).

### PracLabour
**What it does:** EPF, ESIC and labour-law compliance, built 2026-11-05 by gap1 P3-02 (branch `gap1/p3-02`, pending deploy). A separate app connected to PracHRMS and PracLicenses rather than a module in either (decision D-01: client workers are not the firm's staff master; PracLicenses is a licence register without personal data). It covers:
- establishments of clients (roster and monthly wage sheets imported as CSV) and of the firm itself (roster and locked payroll amounts read live from PracHRMS, contract 22, never copied); PF / ESIC codes masked; S&E, factory and CLRA registrations kept as links to PracLicenses records;
- per worker and month: EPF / EPS / EDLI shares (ceiling Rs 15,000, EPS nil at 58), admin charges, ESI contributions (coverage limit, contribution-period continuation, Rs 176 a day exemption), minimum-wage shortfall against a cited rate table (shipped central-sphere rows; state rows entered with the G.O., four-eyes verification; no rate = needs input); PracHRMS amounts reconciled;
- EPFO ECR 2.0 text file and ESIC monthly-contribution data for client establishments (the firm's own ECR stays PracHRMS's); Form A, Form B, Form XII and Form XIII registers (CSV); contractors;
- inspections and notices with a reply checklist, pushed to the PracHub notice register (contract 12); bonus and gratuity calculators;
- checklists (Rule 3): monthly PF and ESI return, CLRA Form XXIV / XXV, bonus and Form D, gratuity payment, inspection reply; maker-checker before upload, payment or reply.

Due dates (contract 14): rules `LAB-EPF-ECR`, `LAB-ESIC-MONTHLY`, `LAB-CLRA-XXIV`, `LAB-CLRA-XXV`, `LAB-BONUS-PAY`, `LAB-BONUS-RETURN`, `LAB-GRATUITY-PAY` seeded unverified in PracHub (migration `0013_p302_labour_rules`); a cited local table is the fallback. Every rate and date shows an Unverified tag; the effect of the four labour codes (in force from 21-11-2025, as read) is an open question. Nothing is filed on EPFO, ESIC or state portals.

**Ports / host:** web 5870, dev 5871, API 8870, db 6861 (business slot 8) · `labour.db2.in` (Cloudflare route and PracAuth return origin: Sai)

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Unverified banner with the labour-codes note; establishments, workers, months not filed, months below minimum wage, open inspections, overdue; due in 60 days; open work |
| Establishments | `/establishments`, `/establishments/:id` | Register (codes masked); workspace tabs Profile, Roster, Wage months, Contractors, Registers, Inspections, Returns |
| Wage months | `/wages`, `/wages/:id` | Months with PF / ESI totals and flags; month page with lines, minimum-wage cells, due dates, ECR / ESIC downloads, monthly return checklist |
| Contractors | `/contractors` | CLRA contractor register with PracLicenses licence links |
| Inspections and notices | `/inspections`, `/inspections/:id` | EPFO / ESIC / Labour Dept / CLC / Factories notices; PracHub register state; reply checklist |
| Calculators | `/calculators` | Bonus and gratuity with worked figures and citations |
| Rates | `/rates` | Minimum-wage rates (shipped / entered; Verify by a second manager); EPF and ESI parameters |
| Work | `/work`, `/work/:id` | Every checklist |
| Deadlines | `/deadlines` | ECR / ESIC not filed, CLRA, bonus, gratuity, inspection replies |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database (Alembic `0001`): establishments, contractors, workers, wage_months, wage_lines, min_wage_rates, inspections, work_items, work_steps, party_snapshots, plus the platform tables.
- Workers' UAN and ESIC IP numbers Fernet-encrypted (`PII_KEY`, fail closed) and masked to the last 4 everywhere except the ECR / ESIC files and Form A / XIII (member+, audited). PracHRMS identifiers arrive masked; PracLabour never asks for `labour_identifiers`.
- Grant `app:praclabour:<level>`: viewer reads and uses calculators; member writes, imports, downloads files and registers; manager adds and verifies minimum-wage rates (four-eyes) and the audit feed; admin the audit-log page.
- Retention (contract 13): wage months, exited workers, closed inspections, finished checklists, 8 years (firm policy, unverified); dry run by default.
- MCP tools (read only, viewer): `list_jobs`, `get_job`, `deadlines`, `list_establishments`, `list_wage_months` (totals only), `list_inspections` (no internal notes).

**Services**
- APIs: establishments, roster import, wage months (import, fetch from PracHRMS), ECR / ESIC files, registers, contractors, inspections, returns, calculators, rates, deadlines, dashboard, rules, work checklists, governance, PracHub party webhook.
- Calls: PracHub parties, events, engagement links, notice register, legal holds, compliance engine; PracHRMS staff and labour feed (scope `labour`). PracLicenses and PracVault: links / ids only.
- Worker: outbox delivery and an hourly notice-register re-push (no due-date alerts yet).

### PracSEBI
**What it does:** SEBI compliance for listed companies and intermediaries, built 2026-11-05 by gap1 P3-05 (branch `gap1/p3-05`, pending deploy; built on request, demand not separately confirmed). A separate app: the SDD needs its own grant, access log and immutable store. Company-law filings, minutes and the director master stay in pracROC; the secretarial audit and SEBI notices stay in PracAudit. Nothing is filed on an exchange, SCORES or the SI Portal by the app. It holds:
- a profile per entity (main board, SME, debt-only, or intermediary class; exchanges, market-cap rank, capital, turnover, links to pracROC and PracAudit); Reg 15(2) exemption worked out, missing figures give "needs input";
- the LODR calendar: shareholding pattern, corporate governance report, investor complaints statement, RSCA (D&P Reg 76), results, deviation statement, annual items; generating a quarter opens the checklists and the trading-window closure;
- the insider list (PAN Fernet-encrypted) and the structured digital database: append only, SHA-256 hash chain, ORM guard and database triggers, corrections as new entries, every read on an append-only access log, sequence and hash anchored in the PracHub activity feed;
- trading windows (from the day after quarter end until 48 hours after the recorded results; event closures), PIT Reg 7(2) and SAST disclosures with a closed-window flag and the Rs 10 lakh quarter total;
- the RPT register with Schedule XII materiality and an approval checklist; the grievance register with SCORES references and the Reg 13(3) statement; board and committee composition checks with the regulation (Reg 17 to 21);
- checklists (Rule 3) for every filing, RPT, complaint and disclosure; maker-checker before anything is filed.

Due dates (contract 14): 19 `SEBI-*` rules seeded unverified in PracHub (migration `0014_p305_sebi_rules`); local cited table in `sebirules.py` as fallback. Rules in working or trading days carry an early calendar date.

**Ports / host:** web 5890, dev 5891, API 8890, db 6881 (business slot 8) · `sebi.db2.in` (Cloudflare route and PracAuth return origin: Sai)

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Unverified banner with the regulation versions; entities, composition gaps, windows closed, complaints, RPTs, disclosures, overdue; due in 60 days; open work |
| Regulated entities | `/entities`, `/entities/:id` | Register; workspace tabs Profile, Calendar, Board and committees, Insiders, SDD, Trading window, RPTs, Grievances, Disclosures, Work |
| Deadlines | `/deadlines` | Filings not done, disclosures, ATRs, prior intimations |
| Related-party transactions | `/rpts`, `/rpts/:id` | Register across entities; record with materiality and checklist |
| Investor grievances | `/grievances` | Complaints across entities (masked for viewers) |
| Disclosures | `/disclosures` | PIT and SAST disclosures with flags and dates |
| Work | `/work`, `/work/:id` | Every checklist |
| Rules | `/rules` | The cited local rule table |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database (Alembic `0001`): listed_entities, board_members, committee_members, insiders, sdd_entries, sdd_access_logs, trading_windows, disclosures, rpts, grievances, work_items, work_steps, party_snapshots, plus the platform tables. No DIN stored; no document store.
- Grant `app:pracsebi:<level>`: viewer reads (complainants and disclosing persons masked; no SDD, no insiders); member writes, reads insiders and the SDD (each SDD read logged); manager exports the SDD, reads the access log and a full PAN (audited); admin audit log and purge.
- Retention (contract 13): closed grievances, filed disclosures, RPTs, finished checklists, 8 years (firm policy, unverified). SDD, its access log and insiders are never purged here (PIT Reg 3(6)).
- MCP tools (read only, viewer): `list_jobs`, `get_job`, `deadlines`, `list_entities`, `entity_calendar`, `composition_findings`, `trading_window_status`, `list_rpts`, `grievance_statement`. The SDD, insiders and complainants are never exposed.

**Services**
- APIs: entities, board, committees, composition, insiders, SDD, trading windows, disclosures, RPTs, grievances and statement, calendar, deadlines, dashboard, rules, work checklists, retention, `/api/mcp`, manifest.
- Calls: PracHub parties, events, engagement and obligation links, legal holds, compliance engine; PracHRMS staff. pracROC, PracAudit and PracVault: links / ids only.
- Worker: outbox delivery only (no due-date alerts yet).

---

---

### PracIBC
**What it does:** Insolvency engagements under the Insolvency and Bankruptcy Code 2016, built 2026-11-05 by gap1 P3-04 (branch `gap1/p3-04`, pending deploy), for a practice supporting insolvency professionals. A separate app: it has its own authorities (NCLT, IBBI), registers and confidentiality. It covers:
- one engagement per corporate debtor process (`cirp`, `liquidation`, `voluntary_liquidation`): the debtor as a PracHub party, the professional, NCLT bench and case number; a CIRP that goes to liquidation keeps its record and gains a liquidation commencement date;
- statutory timelines from the commencement date (CIRP Reg 40A, liquidation Reg 47 as substituted in 2026, voluntary liquidation), each row cited, anchored on earlier rows' actual dates, recordable in any order; s.12(2) extension and AA-excluded days move the end rows;
- claims register by creditor class with the claim form; late claims flagged, not refused; a claim is decided by a person other than the one who recorded it, with reasons for rejection or part admission;
- CoC voting shares worked out from admitted claims (related parties out; Reg 16 when there is no unrelated financial creditor); meetings with a snapshot of shares, notice and minutes warnings, resolutions and votes against cited thresholds (51, 66, 90%), notice and minutes through PracDraftDesk;
- resolution applicants (list status, s.29A) and plans, with warnings, never locks; amounts confidential;
- liquidation estate (valuation, realisation, s.36(4) exclusions, distribute-by date) and the s.53 waterfall as amended in 2026, from admitted claims, with second-person approval of a run;
- checklists (Rule 3): CIRP admission, resolution process, IBBI and NCLT filings (CP forms), CoC meeting, liquidation filings, voluntary filings. Nothing is filed by the app; NCLT litigation stays in praclegal.

Due dates (contract 14): 44 rules `IBC-CIRP-*`, `IBC-LIQ-*`, `IBC-VOL-*`, seed `compliance_seed_p304_ibc.json`, migration `0014_p304_ibc_rules`, all unverified, read from the IBBI consolidated regulations (CIRP to 30-10-2026, liquidation to 22-09-2026, voluntary to 02-06-2026) and the IBC (Amendment) Act 2026; the local table in `services/ibcrules.py` is the fallback and says so. Every value shows an Unverified tag and its source.

**Ports / host:** web 5880, dev 5881, API 8880, db 6871 (business slot 8) · `ibc.db2.in` (Cloudflare route pending, Sai) · alias `pracibc-api` · idle shutdown default, needs PracHRMS and PracDraftDesk.

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Unverified banner; engagements by process, claims awaiting a decision, open checklists, overdue dates; due in 30 days; open work |
| Engagements | `/engagements`, `/engagements/:id` | Register; workspace with tabs Timeline, Claims, CoC, Meetings, Plans, Estate, Distribution (member+), Filings |
| (from Meetings) | `/meetings/:id` | Warnings, papers, shares for the meeting, resolutions and votes, meeting checklist |
| Deadlines | `/deadlines` | Open timeline dates with source tags |
| Work | `/work`, `/work/:id` | Every checklist |
| Rules and sources | `/rules` | The cited local table and voting thresholds |
| Audit log (admin) | `/admin/audit-log` | Every change |

**Data & governance**
- Own PostgreSQL 16 database (Alembic `0001`): ibc_engagements, ibc_timeline_entries, ibc_claims, ibc_coc_meetings, ibc_coc_resolutions, ibc_applicants, ibc_plans, ibc_estate_assets, ibc_waterfall_runs, work_items, work_steps, party_snapshots, users, audit_logs, outbox_events.
- Claimants are names with an optional party id: no PAN, bank detail or address. Plan amounts, fair and liquidation value: member and above; never in MCP, search or audit summaries.
- Grant `app:pracibc:<level>`: viewer reads (no plan amounts, valuations, notes or runs); member records and works; manager retention summary; admin audit log and purge. Maker-checker on claim decisions, distribution runs and checklist reviews.
- Retention (contract 13): ended engagements with everything under them, finished checklists, 8 years (CIRP Reg 39A, Liquidation Reg 45A, as read, unverified); purge off by default.
- MCP tools (read only, viewer): `list_jobs`, `get_job`, `deadlines`, `list_engagements`, `get_timeline`, `claims_summary` (class totals), `coc_shares`, `list_meetings`. Search (contract 15): `engagement`, `claim`.

**Services**
- APIs: engagements, timeline, claims and decisions, CoC, meetings, resolutions and votes, applicants, plans, estate, distribution runs, work, deadlines, dashboard, rules, search, governance, `/api/mcp`, `/api/manifest`.
- Calls: PracHub parties, events, engagement links, legal holds, compliance engine; PracHRMS staff; PracDraftDesk service drafts. Links: praclegal (matter id), PracVault (ids as evidence).
- Worker: outbox delivery (no due-date alerts yet).

## 5. Work, finance and support apps

### pracworkos
**What it does:** A single "work and life operating system": one web app plus an Expo mobile app.
- **Office work:** clients, projects, service tickets, jobs with checklists, tasks, recurring work, approvals.
- **Personal areas:** personal, health, finance, banking, legal, family, assets, learning, travel.
- **One shell for everything:** Home, My Work, Today, Inbox, Calendar, Search, Notifications.

Statutory re-dating (gap1 P1-07): `POST /api/events/compliance` re-dates a job linked to a statutory obligation in PracHub and adds an internal note.

Multi-tenant: the organisation is the tenant, isolated with **PostgreSQL row-level security**, and workspaces separate contexts inside an organisation. It is the first consumer of PracSphere integration: PracROC compliance items and filings arrive over Redis Streams and become office tasks.

**Ports / host:** `workos.db2.in` · web 5210 · db 6201 · Redis 6202 · dev API 8031. The dev ports fall outside the app's port block (to confirm).

**Sidebar** (`frontend/web/src/app/navigation.ts`, `domains/sections.ts`)
| Nav item | Route | What it does |
|---|---|---|
| Home | `/home` | Landing dashboard |
| My Work | `/my-work` | Everything assigned to you, across sections |
| Inbox | `/inbox` | Incoming items |
| Calendar | `/calendar` | Dated work on a calendar |
| Today | `/today` | What is due today |
| Starred | `/starred` | Starred records |
| Notifications | `/notifications` | Notification centre |
| **Workspaces** → All Workspaces | `/all-workspaces` | Grid, list and activity view of every workspace; switch between them or create one |
| Workspaces → (one entry per workspace) | `/workspaces/{id}/overview` | Overview of that workspace (Office, Personal, Health, Finance and so on) |
| **Work** → Projects | `/projects` | Plan, track and deliver projects (active, completed, templates) |
| Work → Service Tickets | `/service` | Raise, track and resolve requests; knowledge base; SLA and reports. Duplicates PracSupport's ticket lifecycle; retirement needs Sai (gap1 P1-05) |
| Work → Jobs | `/jobs` | Jobs with checklists: assign, monitor, meet deadlines; views by workspace, status and calendar; templates. Each job has a confidentiality level and named members; admins also get the Confidential register |
| Work → Jobs → Template Library, My Timesheet, Timesheet Approvals, Capacity, Budget vs Actual (gap1 P2-05) | `/jobs/template-library`, `/jobs/timesheet`, `/jobs/timesheet-approvals`, `/jobs/capacity`, `/jobs/budget`, `/jobs/job-budget/{id}` | Versioned practice templates linked to PracHub services (items with guidance, role, effort budget, billing basis); weekly timesheets (time per job and checklist item, timer, submit, approval by another administrator); people x weeks capacity board (PracHRMS leave when available); budget vs actual per item, job and engagement with near / over warnings; period jobs for recurring services |
| Work → Tasks / Todos | `/tasks` | Every to-do across all workspaces |
| Work → Recurring | `/recurring` | Schedules that create work automatically |
| Work → Approvals | `/approvals` | Requests waiting for a decision |
| Work → Reports | `/reports` | Saved and scheduled reports, report builder, export history |
| **Library** → Service Catalog | `/service-catalog` | Services the organisation offers, and requests for them |
| Library → Job Cards | `/job-cards` | Client work from request to completion, by status, service or client |
| (footer) Settings | `/settings` | Organisation, users and access, workspaces, modules, automation, integrations, notifications, security, billing, system |

**Data & governance**
- Database: own PostgreSQL 17 plus Redis, with Alembic (73+ revisions).
- Main entities: organizations, workspaces, memberships, roles, teams, clients, projects, tickets, jobs (checklist items, review items, approvals, documents, comments), tasks, recurring rules, approvals, files (mostly metadata), notifications, `prachub_outbox`, `security_audit_events`. Each personal area (health, banking, family, legal, assets, learning, travel) has its own tables.
- **Sensitive personal data:** health, bank (account numbers stored masked), family and legal records. The policy (`docs/security/12-sensitive-data-handling.md`) is to mask previews, log as little as possible and restrict exports.
- Protection:
  - local passwords use Argon2, and refresh tokens are stored hashed;
  - the PracAuth refresh token is Fernet-encrypted on the server;
  - **the API runs as a non-superuser DB role, so RLS is enforced.**
- Access:
  - grant `app:pracworkos:<level>`, mapped to local roles:
    - admin: organisation admin + workspace admin;
    - manager and member: organisation member + workspace member;
    - viewer: organisation member with no workspace membership;
  - admin-class roles are revoked at each sign-in for anyone below admin;
  - RBAC keys look like `office.job.read`.
- Audit: `security_audit_events` and `recurring_audit_log`. Each work action also writes an outbox row to PracHub in the same transaction.
- **Visibility (gap1 P0-03, 2026-11-04):** one rule (`backend/app/shared/visibility.py`) is applied to every database read of clients, projects, tickets, jobs, tasks, recurring definitions and approval requests (lists, detail, search, counts, dashboards, exports, MCP). You see work only in workspaces you belong to; organization admins see every workspace. Tasks are also visible to their assignee, approvals to requester and approvers.
- **Job confidentiality levels:** Normal, Private (admins, creator, assignee, named members) and Legal-confidential (named members and the assignee only). Admins see that a legal-confidential job exists, in the **Confidential register** on All Jobs, but not its title or content. The level shows as a `StatusTag` on lists and on the job; the job's Details tab has a "Confidentiality and access" card to set the level and named members. Every change is audited.
- Deletion: deletes are soft, with restore. **Permanently deleting a job needs `office.job.purge` (organization admin, workspace owner or admin); members get 403 and archive instead (restorable).** Archive, restore and delete are audited. Workspace purge is blocked by foreign keys. No retention policy.
- Privacy settings enforced: travel document numbers are masked in API responses when the travel setting is on (default); journal entries marked "exclude from global search" never appear in search.
- Maker-checker: jobs have reviewers and review items, but **there is no enforced rule that the reviewer differs from the preparer**. Weekly timesheets (gap1 P2-05) are approved only by an organization administrator who is not the person (403 `self_approval`, also a database check); submitted and approved time is locked on every path.
- Practice work (gap1 P2-05, migration `p205_practice_work_0001`): `pw_templates` / `pw_template_versions` (published versions never change; jobs keep their version), `pw_job_items` (budget, guidance, role, billing basis per checklist item), `pw_time_entry_items` (time per item; time itself stays in `jobs_time_entries`), `pw_timesheets`, `pw_period_links`; `engagement_jobs.period` (one job per period). Permissions `office.work_timesheet.read|manage|approve`, `office.work_capacity.read`.
- **Known security gaps (deviation register):**
  - D-SEC-2: plain members cannot write in family / personal / health domains.
  - D-SEC-3 (rest): inside a shared personal / health / family / finance / banking / legal workspace every member sees every record (no per-record owner).
  - D-SEC-5 (rest): health sharing and the family permission matrix list people, not users, so they are not enforced.
  - D-SEC-7 (rest): legal workspace records have no confidentiality level (office jobs do).
- MCP tools (internal; **office jobs only, never personal workspaces, never legal-confidential jobs**): `list_jobs`, `get_job`, `job_deadlines`.

**Services**
- `/api/v1`: a CRUD kit for each screen module (list, stats, get, patch with version check, soft delete, restore). Jobs confidentiality: `GET /jobs/capabilities`, `GET /jobs/confidential-register`, `GET /jobs/{id}/access`, `PUT /jobs/{id}/confidentiality`, `POST/DELETE /jobs/{id}/access-members`. Also identity (OIDC, SCIM, MFA step-up), office, projects, jobs, tasks, recurring, approvals, inbox, calendar, search, reporting, files, integration hub, work automation.
- Federated search (contract 15, gap1 P1-08): `GET /api/search` for jobs and tasks under the visibility rule; private and legal-confidential jobs (and tasks on them) never appear. It is the only route that also takes a raw PracAuth token (linked users only).
- Practice work (gap1 P2-05): `/api/v1/practice-work/*`: templates (create, draft, publish, apply to a job), time and timer, `timesheets/me` + submit, `timesheets` list and decision, `budget`, `jobs/{id}/budget`, `engagements/{id}/budget`, `capacity`, `engagement-jobs/{id}/periods` (period jobs, registered with PracHub as engagement links). The billing request carries `period` and approved time lines (`work`).
- Workers: an optional `workers` profile runs every 30 s (event outbox, notifications, scheduled workflows). Further workers handle automation, search indexing and the PracROC stream consumer.
- Engagement jobs (gap1 P1-02): `POST/GET /api/int/engagement-jobs` (PracHub key, scope `engagements`) creates the job for an engagement service in the party's office client workspace, with the template checklist (when pracworkos owns the service) plus an optional "Raise invoice (billing)" item; idempotent on engagement + service (table `engagement_jobs`, migration `p102_engagement_jobs_0001`). Ticking that item (any time) or completing the job queues one billing request to PracFinance, sent by the periodic `engagement_link.billing` runner with backoff.
- Support ticket links (gap1 P1-05, contract "Support ticket <-> job link"): `PUT|DELETE|GET /api/int/support-links/{ticket_number}` (service key scope `support`, caller `pracsupport`) store the PracSupport ticket's number, title, status and link against a job and answer the job's status and checklist done/total (table `support_ticket_links`, RLS, migration `p105_support_ticket_links_0001`); the job page shows a "Support tickets (PracSupport)" card (`GET /api/v1/jobs/{job_id}/support-links`, P0-03 visibility rule).
- Calls: PracAuth, PracROC (Redis stream `pracsphere:events:v1`), PracHub, PracFinance (billing requests, gap1 P1-02), SMTP and Twilio (skipped when not configured). Since gap1 P2-05 also PracHub `GET /api/services` and `POST /api/engagement-links` (key needs `engagements:read|write`) and PracHRMS `/api/int/employees` + `/api/int/availability` (scope `staff`; not configured or not served = leave not loaded, shown).
- Calls: PracAuth, PracROC (Redis stream `pracsphere:events:v1`), PracHub (parties, events, and since gap1 P1-06 every e-mail, SMS and WhatsApp through PracHub communications; no SMTP or Twilio code). Staff API to message an office client linked to a party: `/api/v1/office/workspaces/{ws}/clients/{id}/comms/...`.

### pracfinance (PracFinance suite)
**What it does:** A modular accounting and finance suite for practices and their client companies. It is a pnpm monorepo of **20 Vite apps over one shared FastAPI backend**, with Finance Home as the launcher.
- Record: ledger, bank, cash, billing, payables, expenses, inventory, assets.
- Comply and close: tax, close, Company Master, PracFinancials (versioned Schedule III statements).
- Plan and analyse: cost, plan, flow (cash forecast), pulse (reporting), group (consolidation).
- Integrate: connect (imports), PracAutoMate (document AI → vouchers → Tally or the ledger).

Status: none is accepted yet. gap1 P2-09 (2026-11-04) wrote acceptance evidence for all 20 (`pracfinance/docs/acceptance/`, 113 DB-backed outcome tests in `backend/tests/acceptance/`) and **proposes** 16 `accepted with known gaps` and 4 `not ready`; **Sai signs off**. A `not ready` app shows the tag "Preview — not for live use" in its top bar. **AutoMate is not production-ready** (its own release register), and the suite-wide release-blocking rows (GAP-ACC-07, AUD-01, OPS-01, TST-01) stay open, so no app is proposed `accepted`.

**Acceptance status (proposed 2026-11-04, pending Sai's sign-off):**

| Sub-app | Proposed status | Outcomes proven (tests) | Main open gap |
|---|---|---|---|
| Finance Home | accepted with known gaps | KPIs = books, approvals queue, close progress, setup gaps (5) | presentation items (GAP-HOME) |
| Ledger | accepted with known gaps | post, reverse, trial balance, account ledger, journal maker-checker, idempotent replay (7 + 1 xfail) | GAP-ACC-01 same key + other payload posts |
| Bank | accepted with known gaps | import without duplicates, valid matching, reconcile to statement balance (4) | GAP-BNK-02 matches to invoices/bills |
| Cash | accepted with known gaps | cash book = GL, no negative cash, count variance adjusted (4) | GAP-CSH-01/02/04 |
| Billing | accepted with known gaps | CGST+SGST / IGST invoices, receipt, credit note, ageing = GL, maker-checker, approval required before issue (8) | GAP-BIL-01 one revenue account |
| Payables | accepted with known gaps | input tax, second-person approval, payment, AP ageing = GL (5) | no reject, no payment runs |
| Expenses | **not ready** | claim, policy flags, second-person approval, reimbursement (5) | GAP-EXP-01 no receipt file, GAP-EXP-02 no reject |
| Inventory | accepted with known gaps | receipt, issue, transfer, count tie to the stock account (5) | GAP-INV-02 manual COGS |
| Assets | accepted with known gaps | capitalise, depreciate once, dispose, register = GL (5) | GAP-AST-17 depreciation run without review |
| Close | accepted with known gaps | readiness gates, hard close and reopen by a second person, late posting refused (5) | GAP-CLS-01 manual tasks |
| Tax | **not ready** | codes, workpapers from posted documents, inter-state tie, ready status (5 + 1 xfail) | GAP-TAX-01 no computation, GAP-TAX-03 split GST accounts |
| Company | accepted with known gaps | profile, renewals, share register = cap table, PAN masked (6) | GAP-COM-01..06 |
| Financials | accepted with known gaps | statements tie to TB, append-only versions, finalise rules (5 + 1 xfail) | GAP-FIN-04 self-finalise (off unless the maker-checker switch is on) |
| Cost | accepted with known gaps | allocation by driver, second-person review, profitability (5) | GAP-CST-09 live Tally costing |
| Plan | accepted with known gaps | budget approval by a second person, budget vs actual = GL (5) | GAP-PLN-01 not per period |
| Flow | accepted with known gaps | projection, recurring rules, receivables import, liquidity alert (5) | GAP-FLW-01..03 |
| Pulse | accepted with known gaps | P&L, BS, cash flow, TB tie to the ledger, drill-down (6) | GAP-PUL-02/04/07/08 |
| Group | accepted with known gaps | consolidated TB, eliminations, proportionate members (5) | single currency (GAP-GRP-01..05) |
| Connect | **not ready** | stage, map, validate, review (5 + 1 xfail) | GAP-INT-01 no apply step |
| AutoMate | **not ready** | document, extraction with human review, voucher maker-checker, no auto Tally send (5) | APP-18 §16 release register |

**Ports / host:** `fin.db2.in` · web 5410 (Finance Home at `/`, other apps at `/<slug>/`) · API 8050 · db 6401 · dev Vite 5401–5423 (one port per app)

**Suite sidebar** (`packages/ui/src/SuiteBar.tsx`; apps you can't view are hidden):
- **Overview:** Home
- **Record:** Ledger, Bank, Cash, Billing, Payables, Expenses, Inventory, Assets
- **Comply & close:** Close, Tax, Company, Financials
- **Plan & analyse:** Cost, Plan, Flow, Pulse, Group
- **Integrate:** Connect, AutoMate

Each app's own navigation is below.

#### Finance Home
| Nav item | Route | What it does |
|---|---|---|
| Home | `/` | Launcher dashboard: KPIs (revenue, profit, cash, receivables, payables), needs attention, setup gaps, close readiness, pending approvals (maker-checker queue), import exceptions, recent activity |
| Suite groups | `/<slug>/` | The other apps, filtered by the modules available to you |

#### Ledger
| Nav item | Route | What it does |
|---|---|---|
| Trial balance | `#/trial` | Balances for a date range; drill into an account ledger |
| Journals | `#/journals` | Manual journals: draft, maker-checker, reverse, recurring; journal history |
| Chart of accounts | `#/accounts` | Account tree with control accounts |
| Periods | `#/periods` | Period status for each module, pre-close checks, year-end close |
| Payroll journals | `#/payroll` | PracHRMS payroll journals: map pay components to ledgers, create drafts |

#### AutoMate
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Processing metrics, exceptions, recent activity |
| Documents | `/documents` | Upload and manage source documents |
| AI Extraction | `/extraction` | Extract fields from documents and verify them side by side |
| Smart Bookkeeping | `/bookkeeping` | Voucher and ledger suggestions with evidence; ledger mappings |
| Vouchers | `/vouchers` | Prepare, validate, approve and post vouchers |
| Tally Sync | `/tally` | Sync masters and vouchers with TallyPrime |
| Bank Automation | `/bank` | Import statements, classify transactions |
| GST Intelligence | `/gst` | GST validation, 2B reconciliation, ITC review, supplier GSTINs |
| TDS & TCS | `/tds` | Rules, certificates, quarterly statements |
| Reconciliation | `/reconciliation` | Match bank, books, GST and Tally records |
| Automation Studio | `/automation` | Rules, triggers, workflow runs |
| Review & Approvals | `/review` | One queue for everything that needs a person; bulk actions |
| AI Assistant — Mate | `/mate` | Ask questions about the accounting data |
| Reports | `/reports` | Processing, accuracy and exception reports |
| Integrations | `/integrations` | Connections to Tally, AI providers and others |
| Settings | `/settings` | Thresholds, AI settings, users and roles, approvals, retention, audit log |

#### Billing
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Billing dashboard |
| Customers / Tally Customers | `/customers`, `/tally-customers` | Customer master (PracHub link, portal sharing); customers found in Tally |
| Pre-Billing → RFQs, Quotations, Sales Orders | `/rfqs`, `/quotations`, `/sales-orders` | Pre-sale documents |
| Fulfilment → Delivery Challans, Deliveries, Service Completion | `/delivery-challans`, `/deliveries`, `/service-completions` | Evidence of delivery or service before invoicing |
| Sales Invoices / Credit Notes | `/invoices`, `/credit-notes` | Raise and post invoices; credit notes |
| Receipts / Tally Receipts / Apply Advances | `/receipts`, `/tally-receipts`, `/advances` | Customer receipts, receipts found in Tally, advance adjustment |
| Receivables → Outstanding, Overdue, Ageing | `/receivables/*` | Receivables views |
| Collections → Queue, Follow-ups, Promises to Pay, Reminders | `/collections/*` | Collection work |
| Customer Statements | `/statements` | Account statements |
| GST & Compliance → GSTR-1, E-Way Bills | `/gst/gstr1`, `/gst/eway-bills` | Outward GST data |
| Projections → Orders, Revenue, Collections | `/projections/*` | Forward projections |
| Billing Settings | `/settings` | Numbering series and settings |

Books of record (gap1 P1-05): a company (legal entity) can be linked to its PracHub party (`PUT /api/v1/company/books-system/link`, `POST .../refresh`, `GET /api/v1/company/books-system`; migration `192_p105_books_system.sql`); when PracHub says its books are in Tally, ledger posting is refused (409 with the reason; one guard in `post_journal`). Company Master > Overview shows "Books of record". pracfinance is the only app that creates invoices (pracROC raises billing requests). AutoMate GST (GSTR-1, 2B match, 3B paper, ITC) duplicates PracGST and is marked for removal with a plan (contract "GST and books of record").

Work lines and periods (gap1 P2-05, migration 191): billing requests take an optional `period` (one request and draft invoice per engagement + service + period) and `work` (approved time lines priced at the PracHub engagement hourly rate, plus the fixed fee when the job has fixed-fee items; no rate = `needs_fee`); `work_summary` is kept for the reviewer.

Engagement billing requests (gap1 P1-02): `POST /api/int/billing-requests` (callers pracworkos, pracroc, prachub; scope `billing`; `Idempotency-Key`) keeps one request per engagement + service, reads the fee from PracHub (service fee override, service default fee, or the engagement fee when it has one service), finds the billing customer by `party_id` and creates a **draft** sales invoice (reference = engagement reference; GST rate from `PRACFINANCE_ENGAGEMENT_GST_RATE`, unverified, to be checked before approval), then registers it with PracHub. Outcomes `invoice_drafted`, `needs_customer`, `needs_fee`, `failed` are kept and retried. `GET /api/int/billing-requests?engagement_id=` serves PracHub's work chain. Table `engagement_billing_requests` (migration 189). Approval stays the P0-02 maker-checker.

#### Other suite apps (navigation is in-page tabs)
| App | Tabs / items | What it does |
|---|---|---|
| Bank | Transaction Feed, Unidentified receipts, Unidentified payments, Import, Reconciliation, Statement coverage, Tally cross-check, Accounts (`?tab=`) | Bank feed, suspense workbenches, statement import, reconciliation, Tally cross-check |
| Cash | Cash Book, Cash Counts, Cash Accounts | Cash and petty-cash books, physical counts |
| Close | One "Period Close" page: close order, workflow, readiness evidence, controlled adjustments, transition approvals | Month-end close and reopen governance |
| Payables | Bills, Suppliers, Debit Notes, Payments, Staff Reimbursements, Prepaid, Ageing, Reconciliation, Settings | Supplier bills (tax and TDS per line), payments, prepaid amortisation, GL-to-register reconciliation |
| Expenses | Claims, Reimbursements, Policy Review | Employee claims with policy checks |
| Inventory | Stock, Movements, Transfers, Counts, Setup, Profitability (`#/profitability`) | Stock on hand and movements; margin by lot |
| Assets | Register, Capital WIP, Classes, Depreciation, Tax book, Reports, Verification, Labels, Opening import, Unregistered balances, History (`?tab=`) | Fixed asset register, depreciation (books and tax), Schedule III / 3CD reports, QR labels, physical verification |
| Tax | Codes, Transactions, Workpapers, Export Readiness | Tax codes, taxed transactions, filing workpapers |
| Company | Overview, Statutory profile, Registrations & licences, Directors & people, Share capital, Agreements, Reports (`?tab=`) | Company master; directors' PAN masked; registration renewals |
| Financials | Financial years list (+ Add year); workspace tabs: Trial balance, Company & capital, Tax inputs, Balance sheet, P&L, Notes, Ratios, Tax & deferred tax, History | Versioned Schedule III statements; every save is a numbered version, and finalising supersedes the previous final. Excel export keeps live formulas |
| Cost | Overview, Cost Mapper, Cost Objects, Elements & Rules, Sources (incl. Tally lines), Drivers, Allocations, Profitability & Cost sheets, Reconciliation & close (`#<id>`) | Cost allocation and profitability |
| Plan | Versions, Assumptions, Lines, Variance, By cost object | Budgets and budget vs actual |
| Flow | Scenarios, Forecast Items, Recurring Rules, Projection, Alerts | Cash forecast and liquidity alerts |
| Pulse | Dashboard, P&L, Balance Sheet, Cash Flow, Trial Balance, Comparison, Trends, Budget vs Actual, Multi-Entity, Reporting, Governance, Metrics | Reporting, KPIs, report sharing and distribution |
| Group | Groups, Members, Maps, Intercompany, Eliminations, Reports | Consolidation |
| Connect | Connectors, Mappings, Imports, Review, Logs | Import staging and review. **There is no apply step yet** (GAP-INT-01) |

**Data & governance**
- One shared PostgreSQL 16 for all sub-apps, with raw SQL migrations 001–190 (190 from gap1 P2-09, rollback file in `backend/migrations/rollback/`). Tenancy is organisation → legal entity (company) → financial year and period.
- Main entities: accounts, periods, journals, documents, bills, invoices, receipts, bank statements, assets, cost objects, plans, financials packs (append-only trigger), `pam_*` AutoMate tables, security users/roles/permissions, audit events, approvals, jobs, outbox.
- **The dev database holds real client data, so treat it as real.** A synthetic rebuild exists (`backend/scripts/reset_dev_db.py --wipe --seed`, `scripts/seed_uat.py`); the wipe of the current dev DB is Sai's step (`docs/gap-implementation-1/P0-02/DEV-DATA.md`).
- PII: user and party contacts, PAN, GSTIN, directors' PAN, claimant identity.
- Protection:
  - PAN is masked in lists, audit snapshots and MCP output; bank details are never returned through MCP;
  - **connector secrets use AES-256-GCM** (`PRACFINANCE_SECRET_STORE_KEY`, no default key, write-only through the API);
  - company documents are sealed when document encryption is configured, with an optional ClamAV scan;
  - local passwords use argon2id; public share links use hashed tokens.
- Access:
  - deny-by-default middleware maps `/api/v1/{module}` to `{module}.view` or the module's write permission, and CI checks the route permissions;
  - grant `app:pracfinance:<level>` (403 without it), mapped to managed roles:
    - admin: everything;
    - manager: everything except security admin, setup and AutoMate settings;
    - member: manager's rights minus approve, reopen, reverse, unreconcile, PII view, KYC download and audit;
    - viewer: every view except PII and audit;
  - **step-up** (signed in within 15 minutes, or MFA) is required for period reopen, role admin, connector write-back and share revocation;
  - authentication: the code default is `token` (gap1 P0-02). `header` mode (trusts `X-User-Subject`) starts only with `PRACFINANCE_ENVIRONMENT=development` and a loopback `PRACFINANCE_BIND_HOST`, and a header identity is refused outside development and from a non-loopback peer. With the PracAuth provider (live) the header is always refused.
- **Maker-checker:**
  - an approval engine covers bills, expenses, plans, manual journal posting, payment run release, period close and reopen, and report distribution;
  - self-approval is blocked (IAM-11) and answered 403 `self_approval_forbidden` (expenses, bills, plans, security approvals, invoices);
  - the approver, decider and requester are always the signed-in person; `approved_by` / `decided_by_user_id` / `requested_by_user_id` in a body are ignored with a warning (gap1 P0-02);
  - PracBilling invoices: optional submit for approval -> a reviewer other than the preparer approves (`billing.approve`) or rejects; a submitted invoice cannot be edited or issued until decided (lock reason on screen);
  - per company, Billing Settings > Approvals "Approval required before an invoice is issued" (gap1 P2-09, migration 190, default off): when on, only an approved invoice can be issued;
  - `PRACFINANCE_ENFORCE_MAKER_CHECKER=true` (gap1 P2-09, default off) overrides every per-company "allow self-approval" setting and requires a second person to finalise PracFinancials; off until Sai decides.
- Audit:
  - every non-GET call and every denial is recorded (`audit_events`), but only best-effort (GAP-AUD-01);
  - approval events (requested, approved, rejected, refused) go to `approval_audit_events`: actor, time, entity, before/after hash, per-organisation hash chain, append-only by trigger (migration 188; `GET /api/v1/security/approval-audit`, `/verify`). The general domain audit (all other changes) is still best-effort and unchained (GAP-AUD-02 partly closed).
- Retention (spec): books at least 8 years (Companies Act s.128(5)), GST records 72 months, legal hold and governed disposal (AutoMate has a disposal module). Backups: daily plus WAL, kept 35 days.
- Routes added by gap1 P0-02: `POST /api/v1/billing/invoices/{id}/submit|approve|reject`, `GET /api/v1/security/approval-audit` and `/approval-audit/verify`.
- MCP tools (each also checks `billing.view`): `list_companies`, `find_customers` (internal); `list_invoices`, `receivables_ageing`, `list_receipts`, `customer_summary` (client_confidential).

**Services**
- About 28 router groups under `/api/v1`: one per app, about 25 `automate_*` routers (tally, gst, tds, einvoice, bank, recon, review, rules, mate, reports, disposal, ingestion), report sharing and distribution, public share links, `hrms` intake.
- Workers:
  - the job worker (leased jobs, Tally clone schedule, ingestion);
  - the Pulse notification governance worker (300 s);
  - the notification scheduler.
- Platform endpoint: one router serves the manifest, the PracHub party webhook and the PracClientPortal feeds (invoices, receipts).
- Calls: TallyPrime (:9000), pracAI (optional; AutoMate extraction, Mate, bookkeeping and bank suggestions, document split, all through task `structured_json` with a data class; bank narrations are personal_sensitive, so local model only; no model key in PracFinance since gap1 P0-06; picture input is not available through pracAI), ClamAV, PracAuth, IMAP/S3/folder ingestion, PracHub. It receives payroll journals and reimbursements from PracHRMS. Pulse notification e-mail goes through PracHub communications (`NOTIFICATION_PROVIDER=prachub`, gap1 P1-06; no SMTP or HTTP mail provider code).

### PracSupport
**What it does:** PracSphere's service-management platform.
- **ITSM core:** incidents, bugs, change requests, service requests, SLA and escalations, problems and known errors, major incidents with post-incident reviews, and a status page.
- **Portals:** an employee self-service portal, a client portal and an agent workbench, plus an implementation-brief workflow for changes.
- **Engineering:** delivery/agile, self-hosted Git with CI/CD, deployments, DevOps change records (DCR) and observability.

Around this sit about 590 generated "governance" modules, which are mostly registry CRUD; since gap1 P2-11 they are hidden (tier later or drop, see the sidebar table). It was migrated from MongoDB to PostgreSQL.

**Ports / host:** `support.db2.in` · web 5510 · API 8200 (outside its port block) · DB not published · dev 5185. A separate deployment runs at `support.shelb.in` with its own DB.

**Sidebar** (`frontend/src/config/navigation.tsx`; filtered by route permission and, since gap1 P2-11, by module tier)

Every screen path is classified in `frontend/src/config/moduleClassification.json` (longest path match; an unclassified
path counts as `later`, fail closed). **core** = shown, each with a named test proving a business rule beyond CRUD
(checked by `backend/tests/test_p211_module_classification.py`); **later** = generated register or unfinished module,
hidden from every sidebar, tab bar and dashboard card, opens as "Not available yet"; **drop** = another app's domain,
hidden like later and listed for Sai (nothing deleted). Build flag `VITE_PRACSUPPORT_LATER_MODULES=on` shows later and
drop modules again. Backend inventory of all 631 module groups: `docs/gap-implementation-1/P2-11/module-inventory.csv`
(core 38 groups / 374 operations, later 545 / 2,912, drop 48 / 199).

| Group → Nav item | Route | Tier | Business rule (test) |
|---|---|---|---|
| Home → Dashboard | `/dashboard` | core | cards only for areas the user can open and that are shown |
| Home → My Work | `/my-work` | later | placeholder page |
| Service → Incidents | `/incidents` | core | priority matrix; assignment rules on create; SLA started |
| Service → Requests / Service Catalog / Service Tasks / Approvals | `/requests`, `/catalog`, `/tasks`, `/approvals` | core | approval gate → fulfilment task → request completed; requester cannot decide own approval (maker-checker) |
| Service → Problems / Known Errors | `/problems`, `/known-errors` | core | checklist with evidence locks (known error needs root cause) |
| Service → Changes; DevOps → Change Records | `/changes`, `/devops/change-records` | core | maker-checker: preparer's own approval refused; authorise needs another approver |
| Service → SLA Management | `/sla` | core | business-time timers, breach once + escalation |
| Delivery → Overview, My Delivery Work, Projects, Backlog, Sprint, Boards, Epics, Stories, Tasks, Bugs, Releases, Roadmap, Dependencies, Agile Reports | `/delivery/*`, `/work/:key` | core | assignee must be an active delivery user; QA states |
| Delivery → Management, Planning, RAID, Scope, Acceptance | `/delivery/{management,planning,raid,scope,acceptance}/*` | later | generated registers (b59-b65) |
| DevOps → Overview, Repositories, Pull Requests, Pipelines, Builds, Deployments, Environments, Deployment Approvals, Credentials, Traceability; Analytics → DORA | `/devops/*`, `/analytics/dora` | core | secrets/PAT protection, deploy approval authority, traceability chain |
| DevOps → Runners | `/devops/runners` | later | no CI runner exists |
| Operations → SLOs, Status Page, On-call, Major Incidents, Post-Incident Reviews | `/slo`, `/status`, `/operations/on-call`, `/major-incidents`, `/post-incident-reviews` | core | SLO status from measurements; current on-call; MI resolve needs a summary |
| Operations → Command Center, Services, Monitoring, Alerts, Alert Rules, Metrics, Logs, Traces, Event Correlation, Service Map, CMDB, Assets, Notification Policies, Collectors, 15 governance registers | `/operations/*`, `/observability/*`, `/cmdb`, `/assets` | later | registers / unfinished |
| Security & Governance; AI (Copilot, Governance, Records); Collaboration (Chat, Channels, Meetings, War Rooms, Announcements) | `/security/*`, `/ai/*`, `/collaboration/*` | later | registers / placeholders |
| Collaboration → Notifications | `/notifications` | core | dedupe, per-tenant policies |
| Support → Agent Workspace, My Work, Queues, Requests, Escalations, Assignment Rules | `/support/*` (these six) | core | queue conditions; escalation lifecycle; first-match assignment rule |
| Support → Customers, Contacts, Client Portal, My Tickets | `/customers`, `/contacts`, `/portal/client`, `/portal/employee/*` | core | organisation drives the SLA policy; a client sees its own organisation only; staged attachments |
| Support → Conversations, Support & Workforce Intelligence, Customer Success Intelligence; agent Workforce, Coverage Forecast, Quality | other `/support/*`, `/customers/*` | later | generated registers |
| Knowledge → Articles, SOPs, Runbooks, Documents (placeholders), Knowledge Governance | `/knowledge/*` | later | placeholders / registers (the employee Knowledge Base stays core) |
| Knowledge → Global Search | `/search` | core | permission- and tenant-aware results |
| Automation → Workflows, Business Rules, Scheduled Jobs, Integration Hub, Webhooks, Platform Studio; Admin → Forms | `/automation/*`, `/integrations/*`, `/platform/*` | later | registers |
| Analytics → Service Analytics, Audit Integrity; Admin → Audit Integrity, Integration Health, Platform workspaces | `/operations/service-health`, other `/admin/*` | later | registers |
| Admin → Overview, Users, Groups, Roles, Tenants; Profile | `/admin/{overview,users,groups,roles,tenants}`, `/profile` | core | deny-by-default; group roles flow to members; login lockout |
| (no sidebar) finance, billing, commercial, legal, revenue/profitability analytics, contracts, usage metering | `/finance`, `/billing`, `/commercial`, `/legal`, revenue `/analytics/*`, `/admin/contracts` … | drop | pracfinance / Praclead / praclegal domain |

There are also smaller sidebars for each persona (same tiers apply):
- **Employee:** requests, approvals, get support, report a bug, request a change, knowledge base, known issues, service status.
- **Agent:** workspace, my work, queues, requests, customers, contacts, known errors, escalations, major incidents, PIRs, problems, assignment rules, SLA.
- **Developer:** boards, bugs, backlog, implementation briefs, change records, incidents, repositories, pipelines, deployments.

**Data & governance**
- Database: own PostgreSQL 16 (`pracsupport`). Tables have real columns plus `data jsonb`, under Alembic (baseline `0001`, `0002` tenant-scopes 52 formerly global tables). 1,546 tenant tables; 32 global (identity, number counters, portal integration state, a few platform/unused tables).
- PII and secrets: user emails, customer contacts, ticket content, attachments (5 MB cap).
  - Passwords use argon2id.
  - **DevOps secrets and PATs are Fernet-encrypted and never logged.**
  - `security_vault` and `data_governance/crypto.py` provide envelope-encrypted fields.
  - Internal notes, attachments and audit events never reach the employee portal, and published known errors omit the root cause.
- Access:
  - deny-by-default tenant isolation middleware plus route policy; the frontend route guard fails closed;
  - about 18 seeded roles;
  - staff need grant `app:pracsupport:<level>` (admin: platform + tenant admin; manager: support_manager; member and viewer: employee; there is no read-only role);
  - customers keep a local sign-in.
- **Tenant isolation (gap1 P0-04):** the tenant comes only from the caller's PracAuth/local session membership (the `X-PracSupport-Tenant` header only picks one of the caller's own memberships); a body `tenant_id` for another tenant is refused and rows never change tenant; every business table, including notifications, watchers, escalations, team members and status incidents, is tenant-scoped; a statement guard (`PRACSUPPORT_TENANT_GUARD`, default `enforce`) refuses any statement on a tenant table without a tenant condition; a two-tenant test calls every API route as another tenant.
- Audit: `audit_logs` (entity, actor, field changes, visibility), including DevOps secret and environment changes and git pushes. An Audit Integrity admin page.
- **Maker-checker:**
  - DCR is a checklist; for non-standard changes, authorise, implement and close need approval by someone other than the preparer;
  - the preparer cannot approve their own change (403; Approve disabled with the reason), and whoever raised a service request (or it is for) cannot decide its approval, admins included (gap1 P2-11);
  - deployments need `devops.deploy`;
  - bulk resolve needs notes, and bulk close is not allowed.
- Retention: an hourly cleanup deletes expired rows, telemetry older than 90 days and abandoned staged portal attachments older than 24 hours (both configurable). Contract 13 (gap1 P1-09): `GET /api/governance/retention` and `POST /api/governance/purge` (PracHub key only): attachments of tickets closed more than 3 years ago are deletable (Limitation Act 1963, firm policy, unverified); closed tickets themselves are counted but never deleted (dry run only) until a safe deletion design exists.
- MCP tools (also need `incidents.read`): `find_tickets`, `ticket_counts` (internal); `get_ticket` (client_confidential).

**Services**
- `/api/v1`: about 646 routers and 3,480 operations. Hand-built cores:
  - auth and tenancy;
  - incidents, requests, SLA, problems, major incidents, implementation briefs;
  - delivery/agile;
  - DevOps (Git Smart HTTP authenticated by PAT, pipelines, DCR);
  - observability;
  - knowledge.

  Everything else is generated.
- Public: health, status, SCIM, the public portal, external auth.
- Workers: a 60 s loop per tenant (SLA engine, major-incident checks) and an hourly cleanup. Celery is present but unused.
- Calls: PracAuth. Serves the portal feed `tickets`. Links customers to PracHub parties and sends `ticket.status_changed` and `ticket.replied` events to PracHub. Webhooks and integration hub.
- PracWorkOS job links (gap1 P1-05): an agent links a request to a pracworkos job on the request page ("PracWorkOS job" card: job status, done/total, as of); `GET|POST|DELETE /api/v1/support/agent/requests/{number}/job-links` (table `ticket_job_links`, migration `0003_p105`); PracSupport pushes the ticket status to pracworkos on link, on view and every 15 minutes (`PRACWORKOS_URL`, `PRACWORKOS_SERVICE_KEY`, scope `support`). Each app keeps its own lifecycle.

---

## 6. Business apps

### Praclead
**What it does:** CRM, sales pipeline, digital-marketing integration and revenue governance.
- **CRM:** organisations, contacts, leads (email and mobile normalised; a lead converts into a contact and organisation), activities, tasks, duplicate detection, lead assignment.
- **Sales:** pipelines and opportunities, forecasting, quotas, commissions, deal-desk approvals, customer success and retention.
- **Marketing:** lead sources and UTM, attribution, campaigns, delivery connectors.
- **Lead intake:** ad-platform lead ingestion (Meta, Google Ads, LinkedIn) and a public website lead API.

Size: about 54 routers, 875 operations and 336 tables. The sales pipeline is outside Rule 3 by decision.

**Ports / host:** `lead.db2.in` · web 5820 · db 6811 · dev API 8801 · dev web 5801

**Sidebar** (`frontend/src/components/layout/AppLayout.tsx`; each item is hidden unless you have its permission)
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/` | CRM overview |
| Leads / My Leads | `/crm/leads`, `/crm/leads/my` | Lead register: create, normalise, convert to contact and organisation; your own leads |
| Organisations / Contacts | `/crm/organisations`, `/crm/contacts` | Client and prospect organisations (GSTIN/PAN/CIN) and the people at them |
| Activities / My Tasks | `/crm/activities`, `/crm/tasks` | Timeline of calls, meetings and notes; follow-up tasks |
| Duplicates | `/crm/duplicates` | Find duplicate leads and contacts, and review merges |
| Lead Assignment | `/crm/lead-assignment` | Queues, teams, territories, routing rules, availability |
| Sales Pipeline | `/sales/pipeline` | Pipelines, stages, opportunities |
| Lead Sources / Attribution | `/marketing/lead-sources`, `/marketing/attribution` | Sources and UTM mapping; lead and revenue attribution |
| Website API / API Security | `/integrations/website`, `/integrations/security` | Website lead sites and site keys; origin allow-list, rate limits, security events |
| Integration Engine / Webhooks / REST API | `/integrations/connectors`, `/webhooks`, `/rest` | Generic connectors, jobs and runs; inbound webhooks (optional HMAC); REST connector |
| Meta Lead Ads / Google Ads / LinkedIn | `/integrations/meta`, `/google-ads`, `/linkedin` | Ad-platform lead ingestion |
| Campaigns / Marketing Analytics / Spend Metrics | `/marketing/campaigns`, `/analytics`, `/spend-metrics` | Campaign master, analytics, ad spend |
| Orchestration / Delivery / Delivery Ops | `/marketing/orchestration`, `/delivery`, `/delivery-ops` | Journeys and audiences; email, SMS and WhatsApp via HTTP providers; the delivery worker, retries, dead-letter queue (DLQ) and SLA |
| Revenue Feedback | `/marketing/conversion-feedback` | Upload conversions back to the ad platforms |
| Lead Intelligence / Sales Forecast / Deal Coaching | `/sales/lead-intelligence`, `/forecasting`, `/coaching` | Lead scoring, forecasting, deal coaching |
| Sales Performance / Territories / Commissions | `/sales/performance`, `/territories`, `/incentives` | Quotas and targets, territory capacity, incentives |
| Deal Desk / Post-Sale Ops | `/sales/commercial`, `/post-sale` | Quotes, contracts and commercial approvals; handoff after a sale |
| Customer Success / Retention Ops | `/sales/customer-success`, `/retention` | Renewals, retention and expansion |
| Revenue Intelligence / Growth Intelligence / Revenue Command | `/sales/revenue-intelligence`, `/growth-intelligence`, `/revenue-command-center` | Lifecycle analytics, growth scenarios, executive command centre |
| Revenue Review / Controls / Control Operations / Assurance / Governance | `/sales/revenue-review`, `/revenue-controls`, `/revenue-control-operations`, `/revenue-assurance`, `/revenue-governance` | Forecast governance, data-quality controls and alerts, control-effectiveness assurance, management certification |
| Revenue Audit / Remediation / Control Improvement | `/sales/revenue-audit`, `/revenue-remediation`, `/revenue-improvement` | Requests for audit evidence, findings and remediation, continuous improvement |
| Audit Planning / Fieldwork / Testing | `/sales/revenue-audit-planning`, `/-fieldwork`, `/-testing` | Risk-based audit universe, fieldwork, sampling and exceptions |
| Reports | — | Placeholder button; there is no reports page |
| Administration → Users / Roles | `/admin/users`, `/admin/roles` | Users (in PracAuth mode, creating a user creates the person in PracAuth); roles and permissions |

**Data & governance**
- Database: own PostgreSQL 17 (`praclead`), with migrations 0001–0054.
- PII: lead and contact names, emails and mobiles, plus website consent and submission records. Delivery logs keep only the masked destination. The MCP `find_leads` tool returns no email or mobile.
- **Secrets aren't stored in the database.** `*_ref` columns hold environment-variable names, which are resolved at run time. Website site keys are stored hashed; local passwords use argon2.
- Access:
  - `AUTH_MODE=local` or `pracauth`. The grant `app:praclead:<level>` maps to a local role (admin, manager, sales/marketing, viewer) on every request.
  - If PracAuth is down the app answers 503 (it never fails open).
  - 18 RBAC permission codes. Integration and public-security routes check `integrations.view` / `integrations.manage`; report routers (marketing analytics and attribution, sales performance, forecasting, revenue intelligence) also need `reports.view`; the sidebar hides those links without the permission (gap1 P0-09).
- Audit: `*_audit_events` for each module, plus `platform_audit_events` and the outbox (`lead.created`, `lead.converted`, `opportunity.won`/`lost`).
- Approvals: commercial approval rules and requests. No general maker-checker.
- Retention (gap1 P1-09, contract 13): unconverted leads and their activities and tasks 24 months after the last update, erasable on request (DPDP Act 2023 s.8(7), s.12(3); firm policy, unverified); converted leads are kept. `GET /api/governance/retention`, `POST /api/governance/purge` (dry run by default, PracHub holds, `GOVERNANCE_PURGE_ENABLED`), CLI `python -m app.platform.governance [--apply]`.
- MCP tools: `find_leads`, `find_opportunities` (client_confidential); `pipeline_summary`, `followups_due` (internal). The level is fixed to viewer.

**Services**
- `/api/v1` routers: auth, admin, crm, sales, marketing, integrations.
- Public endpoints:
  - `POST /public/website/leads`, protected by site key, origin allow-list, rate limit, honeypot and Idempotency-Key;
  - `POST /public/webhooks/{endpoint_code}`.
- **No scheduler.** The delivery worker, syncs and rebuilds run only on demand. The event sender is `python -m app.platform.events`.
- Outbound calls to Meta Graph, Google Ads, LinkedIn, REST endpoints and delivery providers. Links converted leads to PracHub parties. No portal feeds.
- Deal won → PracHub engagement (gap1 P1-02): moving a deal to a won stage (or creating it in one) queues a hand-off (table `engagement_handoffs`, migration `0055_p102_engagement_handoff`); Praclead matches the party (lead's party, else exact GSTIN/CIN/PAN lookup; `needs_party` otherwise, never a blind create) and calls PracHub `POST /api/lifecycle/deal-won`. The deal page shows the engagement reference or the failure with "Send again"; `GET/POST /api/v1/sales/opportunities/{id}/engagement`; the event worker retries.

### PracSync
**What it does:** A browser-based finance back office built around **TallyPrime**.
- An autosync loop pulls Tally companies, ledgers, groups, stock and vouchers into its own PostgreSQL, and every page reads that local copy.
- **Writes for Tally are queued in `tally.outbox` and pushed only after a person approves them.**
- Modules: masters and vouchers, banking and treasury, AR/AP, procure-to-pay, inventory costing, manufacturing, payroll, period close, reconciliations, schedules, fixed assets, consolidation, GST and direct tax, continuous controls, audit trail, analytics, automation, data quality, an OpenAI assistant and a database centre.
- Size: about 497 API operations and 274 routes.

**Ports / host:** `sync.db2.in` (older code says `tally.db2.in`) · app 5810 (FastAPI serves the SPA) · db 6801 · Tally at `host.docker.internal:9000`

**Sidebar** (`webapp/src/routes/navigation.ts`: a rail of 13 areas, each with groups of links; about 250 links in all)
| Area → Group | Links (route prefix) | What it does |
|---|---|---|
| Home | Dashboard, Companies, Control Tower (`/dashboard`, `/companies`, `/control-tower`) | Landing page, synced Tally companies, control tower |
| Accounting → Masters | Ledgers, Groups, Stock Items, Stock Groups, Units, Godowns, Cost Centres, Voucher Types (`/masters/*`) | Synced Tally masters |
| Accounting → Transactions | All, Sales, Purchases, Receipts, Payments, Contra, Journals, Credit/Debit Notes (`/transactions/*`) | Voucher registers by type |
| Accounting → Workbench | Workbench, Staging Inbox, Ready to Post, Review Queue, Posted, Journal Proposals (`/workbench`, `/staging/*`) | Stage, review and post entries |
| Banking → Banking / Bank Automation / Treasury | Accounts, Transactions, Reconciliation, Cash & Bank Book; Statements, Auto Matching, Rules, Unclassified, PG Settlements; Cash Position, Forecast, Payments, Loans, FX Revaluation (`/banking/*`, `/treasury/*`) | Bank books, statement import and matching, treasury |
| AR / AP → Receivables / Payables / Procure to Pay | Customers, Quotations, Delivery Challans, Collections, Promises, Credit Risk, Aging; Vendors, Bills, Approvals, Payment Runs, Aging; Requisitions, 3-Way Match, POs, GRNs, GR/IR (`/receivables/*`, `/payables/*`, `/procurement/*`) | Receivables and payables operations, procurement |
| Inventory → Inventory / Costing / Matching / Manufacturing | Stock summary, movement, low stock, valuation, aging; FIFO, LIFO, Weighted Avg, Specific, Landed Cost, Provisions; Lots, Serials, Traceability; BOM, Production, Job Work (`/inventory/*`) | Stock reports, costing, manufacturing |
| Payroll → Payroll / Payroll Accounting / HRMS | Employees, Salary Structures, Runs, Reimbursements, Loans; Journals, Cost Allocation, Liabilities, Bank Advice; Attendance, Leave, Expense Claims (`/payroll/*`) | Payroll and HR basics |
| Finance Ops → Reconciliation / Schedules / Recurring / Fixed Assets / Close Review | Balance sheet, bank, customer, vendor, ledger, intercompany and GR/IR recs, Certifications; Prepaids, Accruals, Provisions, Deferred Revenue, Advances; Recurring journals, Reversals, Templates; Asset Register, Additions, Depreciation, Transfers, Disposals, CWIP; Flux, Variance, Exceptions, Certification (`/reconciliation/*`, `/schedules/*`, `/accounting/*`, `/assets/*`, `/close/*`) | Month-end work and sign-off |
| Taxation & Compliance | GST Dashboard, GSTR-1/3B/2B, HSN, E-Invoicing, E-Way, GST/ITC Recon; TDS, TCS, Advance Tax; Compliance Calendar, Statutory Liabilities, MCA/ROC (`/gst/*`, `/compliance/*`) | Tax workings from the books |
| Consolidation → Setup / Process / Reporting | Entities, Group COA, Mappings, Ownership; Intercompany, Eliminations, Adjustments, FX, Runs; Group TB, P&L, BS, Cash Flow, Versions (`/consolidation/*`) | Group consolidation |
| Intelligence → Dashboards / Reports / MIS / Reporting Tools | Executive, CFO, CEO, Working Capital, Cash, Close, Studio; TB, P&L, BS, Cash Flow, Day Book, Ledger; Insights, KPIs, Variance, Forecasting; Report Builder, Board Packs, Scheduled, Snapshots, Certified (`/analytics/*`, `/reports/*`, `/insights/*`, `/reporting/*`) | Dashboards, statements as of the last sync, MIS |
| Controls → Period Close / Continuous Controls / Audit & Traceability | Period Control, Close Checklist, Recs, Adjustments, Posting Controls, History, Reopen Requests; Rules, Violations, Investigations, Risk Scoring; Audit Trail, Change History, Voucher Versions, Evidence, Data Lineage, User Activity, Access Review (`/controls/*`, `/audit/*`, `/security/access-review`) | Period locks, rule-based controls, audit trail and evidence |
| Automation → Automation / Import-Export | Centre, Rules, Workflows, Runs, Approvals, Exceptions; Excel, Bank Statement, GST JSON, Document Inbox (`/automation/*`, `/import-export/*`, `/inbox`) | Rules and workflows (schedules are metadata only), imports |
| Sync → Sync Control / Monitoring / Tally Connector / Data Mapping / Integrations | Sync Centre, Status, Queue, **Tally Approvals**, Push, Pull, Manual; Activity, History, Logs, Failed Records, Conflicts; Tally connection, companies, masters, vouchers, XML Console, Logs; Ledger/Group/Stock/Voucher mappings; GSTN, MCA, Banks, Payment Gateways, Payroll, Commerce, API (`/sync/*`, `/tally/*`, `/integrations/*`) | Sync runs, approving the Tally write outbox, connector and mappings |
| Data Quality → Data Quality / Technical Tools | Duplicates, Ledger Mapping, Voucher Validation, Anomalies, Missing Data; Tools (`/data-quality/*`, `/tools/*`) | Data quality checks |
| AI & System → PracSync AI / Database / System | Assistant, Insights, Actions, Review, Investigate; Database Centre, Health, Backups, Audit; Settings, Companies, Users & Roles, Sync, Tally, Integrations, Audit Logs (`/assistant/*`, `/system/database/*`, `/settings/*`) | OpenAI assistant; DB centre (owner/admin; Backups only shows a status file); settings. Users & Roles is a read-only member list from PracSync's own memberships (gap1 P0-08) |

**Data & governance**
- Database: own PostgreSQL 17 (`pracsync`), about 30 schemas. Key tables: `tally.synced_records`, `sync_state`, `sync_runs`/`sync_errors`, `tally.outbox`, `core.companies`, `auth.finance_memberships`, `audit.events`, `audit.outbox_events`.
- PII: client companies' financials, plus employee and salary data in payroll. **No encryption at rest or masking.** Local passwords use bcrypt. `JWT_SECRET` and the pracAI service key (`PRACAI_SERVICE_KEY`, gap1 P0-06) are in the environment; no model key.
- PII: client companies' financials, plus employee and salary data in payroll. **Masking since gap1 P0-08:** employee PAN, UAN, PF, ESI and bank account and vendor bank accounts are masked in lists and in `audit.events`; full values only from the record's detail route, and each such read is audited (`sensitive_viewed`). No encryption at rest (encrypted-disk runbook, Sai's step). Local passwords use bcrypt. `OPENAI_API_KEY` and `JWT_SECRET` are in the environment.
- Access:
  - every route needs a finance user; permissions are checked per route and per company;
  - `app:pracsync:admin` or `platform:admin`: everything;
  - manager: close and journals, including approve and post;
  - member: create journals and staging;
  - **viewer is read-only** (every non-GET call returns 403).
- Audit: a `before_flush` hook writes `audit.events` for mutations.
- **Maker-checker:**
  - **every Tally write needs a person to approve it**;
  - at close, the reviewer and certifier must differ from the preparer, unless the firm turns on "allow self review".
- Retention: sync history is bounded. Backups are taken by PracDevOps: pg_dump plus the `evidence` and `data` volumes (gap1 P0-08). Uploaded audit evidence is on the named volume `evidence` (`EVIDENCE_DIR`).
- MCP tools: `list_companies`, `sync_runs` (internal); `sync_errors`, `ledger_balances`, `outstanding_summary` (client_confidential).

**Services**
- About 80 router modules under `/api`.
- Autosync loop (pulls only; default every 300 s). Event sender to PracHub. Not linked to PracHub parties and no portal feeds.
- Books of record (gap1 P1-05): a Tally company can be linked to its PracHub party (`PUT /api/books-system/link`, `POST /api/books-system/refresh`, `GET /api/books-system?company=`; migration `20261104_p105_37`); when PracHub says its books are kept in PracFinance, queueing or approving a Tally write-back is refused with the reason and nothing reaches Tally. The GSTR-1 / 3B summaries and GST return JSON duplicate PracGST and are marked for removal with a plan (contract "GST and books of record"); e-invoice and e-way bill stay (books side).
- Calls: TallyPrime XML on :9000, pracAI (the Assistant's steps, task `structured_json`, client_confidential; "AI unavailable" when pracAI is not configured or down), GSTN (optional). **Residual calls to the old Go CRM** (`/api/organisations`, Users and Access Review pages), which isn't routed in Docker.
- Calls: TallyPrime XML on :9000, OpenAI, GSTN (optional). No call to the old Go CRM remains (gap1 P0-08): organisation members come from PracSync's own `auth.finance_memberships` (`GET /api/system/users`).

### praclegal
**What it does:** Practice management and drafting for advocates and law firms: clients, matters, hearings, court management (filing diary, limitation tracker), drafting registers, documents, tasks, finance, research, administration and a support desk. Data is scoped per organisation (`/api/organisations/{org_id}/...`). Since gap1 P2-10 (2026-11-04) the modules that used to be browser-only (Finance, Research, Administration, Tasks, Documents) keep their data on the praclegal server (one JSON document per module, `module_states`); their business rules still run in the browser services and normalised tables are still to come. A one-time "Import my browser data" banner moves old browser copies to the server.

**Ports / host:** `legal.db2.in` · web 5830 · db 6821 · dev API 8831 · dev web 3012

**Sidebar** (`frontend/web/lib/navigation.ts`: collapsible, filtered by permission, can be pinned and reordered; items open `/workspace/<group>/<item>`)
| Group → items | What it does | Status |
|---|---|---|
| Dashboard (`/dashboard`) | Counts from records | Partial |
| Clients → All Clients | Client register with duplicate check and Client 360 | API |
| Clients → Individuals, Organisations, Contacts, KYC & Identification, Client Documents, Portal Access | Catch-all pages | Not connected |
| Matters → All, My, Active, Upcoming Hearings, Closed, Archived | Matter register; Matter 360 (parties, hearings, notes, documents) | API, partial |
| Advocates → My Desk, Assigned Clients, My Matters, My Drafts, Upcoming Hearings, Directory | Each advocate's own views | — |
| Court Management → Daily Cause List, Court Calendar, Case Status Tracking, Filing Diary, Limitation Tracker, Orders & Judgments | Filings and limitation tracking via the API; no court-status provider | Partial |
| Drafting → Petitions, Affidavits, Applications, Notices, Agreements, Written Statements, Counters & Rejoinders, Templates, Generated Documents | Draft registers on the drafts API; server maker-checker (author cannot approve; finalise needs another reviewer's approval of the current text); review panel on Petitions | Partial |
| Tasks & Workflow → My Tasks, Team Tasks | Tasks API plus server module documents (My Tasks per user) | Partial |
| Tasks & Workflow → Task Board, Checklists, Approvals, Reminders, Internal Notes | Server module documents (Task Board and Internal Notes per user) | Partial |
| Documents → All, Recent, Court Filings, Evidence, Correspondence, Templates, Archives | Upload, replace and download on local disk; no versions or scanning | Partial |
| Finance → Estimates, Invoices, Receipts, Expenses | API plus server module documents | Partial |
| Finance → Disbursements, Time Entries, Client Ledger, Outstanding | Server module documents | Partial |
| Reports → Case, Hearing, Client, Task, Finance, MIS, Custom (all go to `/reports`) | Reports page; no report endpoints | Partial |
| Legal Research → Acts & Rules, Case Law, Saved Research, Keywords, Appeal Alerts, Legal Updates | Server module documents | Partial |
| Administration → Employees, Teams, Roles & Permissions | Server module documents (owners/admins write); the `/members` and `/roles` API is still not wired to these screens | Partial |
| Administration → Practice Areas, Case Types (API); Branches, Courts, Workflow Templates, Integrations, Settings | Masters | Mixed |
| Administration → Audit Logs | Audit search, detail, CSV export | API |
| Footer → Message Support, Product Updates, Share, Collapse | Support at `/workspace/support`, help at `/workspace/help` | — |

**Data & governance**
- Database: own PostgreSQL 16 plus a local file store. Dedicated tables: users, organisations, memberships, stored_files, audit_events, jobs, support, pracauth_sessions, client_party_links, matter_portal_shares, outbox_events. A **transitional JSON `records` table** holds clients, matters, tasks, drafts, documents, filings, invoices and more. `module_states` (gap1 P2-10) holds one versioned document per formerly browser-local module (per user for My Tasks, Task Board, Internal Notes, All Documents, Archives); `draft_reviews` holds review decisions. Only UI preferences stay in the browser.
- Secrets:
  - Local passwords use Argon2. The signed session cookie is invalidated on logout.
  - **PracAuth tokens are Fernet-encrypted** in `pracauth_sessions`.
  - Support attachments are SHA-256 hashed, but no virus scanner is connected. Writes are protected by an Origin check.
- Access:
  - membership roles owner, admin, editor and viewer, with a permission matrix for each collection;
  - grant mapping: admin to admin, manager and member to editor, viewer to viewer;
  - non-members get a 404 for an organisation.
- Audit: `audit_events` in the same transaction for clients, matters, conflict checks, members, role sync, module documents (`module_state`) and draft reviews. The UI has CSV export.
- **Maker-checker on drafting** (gap1 P2-10): the author can never approve a draft; finalising (filed, final, dispatched) needs an approval by another member for the current content; every decision is audited.
- Retention: everything is deleted with its organisation. No retention policy.
- MCP tools: `find_matters`, `get_matter`, `hearings_due` (client_confidential); `matter_counts` (internal).

**Services**
- APIs: auth, audit, jobs, members and roles, support, platform, portal, mcp, `workspace-state` (module documents and the one-time browser import), drafts review (`/drafts/{id}/review`), and a generic dispatcher `/organisations/{org_id}/{path}` for record collections. Read models: dashboards, Client 360, limitations, matter import with dry run.
- Federated search (contract 15, gap1 P1-08): `GET /api/search` for matters and clients in every organisation where the person's role has `matters.view`; never notes, fees, confidentiality flags or staff.
- Worker: `python -m app.events --loop`.
- Portal feed: `matters`; only client-visible matters and listed fields are sent.
- Links parties to PracHub, with suggestions by PAN, GSTIN, CIN or LLPIN. Not connected: court status, email/SMS, malware scanning, object storage.

### PracHRMS
**What it does:** HR, attendance, leave and Indian payroll, and the **staff master** that every other app references (contract 7).
- Employees: Employee 360, hierarchy, documents, onboarding and exit.
- Attendance: web punch, kiosk, regularisation, month lock.
- Leave: accrual and approvals.
- Payroll: structures, runs, payslips, arrears, PF/ESI/PT/LWF, TDS u/s 192, declarations, statutory outputs.
- Also expense claims, grievances (including POSH), visitors and an approvals inbox.

- Since gap1 P2-06: training (CPE hours, evidence, HR verification), performance reviews (cycles, goals, self and manager review, HR sign-off), a read-only timesheet view and workforce capacity from pracworkos, an establishments master, and service feeds for other apps (staff availability for pracworkos, labour-compliance data for PracLabour).

Labour returns and the returns calendar are in PracLabour (built by gap1 P3-02; it reads the labour feed with scope `labour` only). Not built yet: certifications register with expiry (TRN-04); skills register. Timesheets themselves are kept in pracworkos (gap1 P2-05); PracHRMS reads them.

**Ports / host:** `hr.db2.in` (proposed) · web 5840 · dev 5841 · API 8840 · db 6831

**Sidebar** (`frontend/src/App.tsx`; items show according to in-app roles)
| Nav item | Route | What it does |
|---|---|---|
| Home | `/` | Personal or HR dashboard and notifications |
| Approvals | `/approvals` | Inbox for leave, regularisation, claims and other approvals |
| Employees | `/employees`, `/employees/:id` | Employee records and Employee 360: job history, statutory IDs (masked; audited Reveal, gap1 P2-06), bank, family, salary, invite, exit |
| Org chart | `/org-chart` | Reporting hierarchy |
| Attendance | `/attendance` | Punch, daily summary, regularisation, month lock |
| Leave | `/leave` | Balances, requests, calendar |
| Timesheets (gap1 P2-06) | `/timesheets` | Read only: approved and submitted hours from pracworkos per day beside attendance, leave and holidays, with flags; Payroll inputs tab (HR, payroll). Hours never change pay |
| Training (gap1 P2-06) | `/training` | My training (Mark complete with evidence), Assignments (HR verify, maker-checker), Assign, Courses (incl. CPE hours), CPE hours per FY |
| Performance (gap1 P2-06) | `/performance` | My reviews, Reviews to do, All reviews and Cycles (HR), Ratings history; a review is a 4-step checklist (goals, self, manager, HR sign-off), any order, "n / 4 done", lock reasons shown |
| Capacity (gap1 P2-06; managers, HR, payroll) | `/capacity` | People x weeks: pracworkos budgeted load against hours available after weekly offs, holidays and leave; by team (department) or skill (designation) |
| Payslips | `/payslips`, `/payslips/:id` | Printable payslips (the employee or a payroll admin) |
| Income tax | `/tax` | Regime, declarations and proofs, projection, year-to-date openings |
| Expense claims | `/claims` | Claims with policy flags and partial approval |
| Grievances | `/grievances` | Encrypted grievances, anonymous raising, POSH routing |
| Visitors | `/visitors` | Appointments, walk-ins, badges, blocklist |
| Payroll (payroll admin) | `/payroll`, `/payroll/runs/:id` | Payroll run as a checklist: calculate, approve, lock, record payment |
| Rate tables (payroll admin) | `/rate-tables` | Statutory rates with four-eyes verification |
| Masters | `/setup` | Departments, designations, branches, locations, holidays, establishments (gap1 P2-06: PF / ESI / PT / LWF / S&E registrations per premises) and more |
| Settings and roles (HR admin) | `/settings` | In-app role assignment and settings |
| Audit log (HR admin) | `/audit` | The firm's audit log |
| (not in nav) Kiosk | `/kiosk` | Device-token kiosk for punch and visitor check-in |

**Data & governance**
- Database: own PostgreSQL 16. Every table carries `tenant_id`, and another tenant's record answers 404.
- **Encryption:**
  - bank accounts and grievance text are Fernet-encrypted;
  - an anonymous grievance raiser is stored only as an HMAC;
  - kiosk tokens are hashed, and kiosk PINs use PBKDF2 with lockout;
  - **Aadhaar is kept as the last 4 digits only**;
  - sensitive field groups are masked in API responses; PAN, UAN, PF and ESI numbers are masked for everyone (the person included) and shown only through an audited reveal (gap1 P2-06); the labour feed sends them masked unless the key also holds `labour_identifiers`.
- Access:
  - PracAuth only; grant `app:prachrms:<level>`.
  - In-app roles: hr_admin, payroll_admin, hr_exec, gate_keeper, grievance_officer, internal_committee. A PracAuth admin counts as HR and payroll admin, **but never as a grievance handler**.
  - Record scope: self, team, department, location or all.
  - Only the raiser and that category's handlers can read a grievance, and every view is audited.
- **Maker-checker:**
  - payroll is approved by someone other than the preparer, needs payment evidence, and an unlock is audited;
  - rate tables need four-eyes verification;
  - bank account changes need approval;
  - **locked runs are made immutable by DB triggers**.
- **Maker-checker (gap1 P2-06):** training is verified by HR who is neither the employee nor the person who recorded the completion; a review is signed off by HR who is neither the employee nor the manager reviewer, after the manager review.
- Audit: the firm's audit log, HR admin only. The spec (NFR-07) asks for an append-only log that includes sensitive reads.
- **Retention (planned, NFR-06):**
  - payroll, statutory and attendance records: 8 years;
  - visitor data: 1 year;
  - kiosk photos: 90 days;
  - deletion only by an admin-run command.
- Payslips stay in PracHRMS and are not sent to PracVault.
- MCP tools (internal; **no pay or personal data**): `find_employees`, `leave_balances`, `leave_calendar`, `attendance_today`, `holidays`.

**Services**
- Routers: platform, home (including the **staff-master API** for other apps, scope `staff`), setup, employees, attendance and kiosk, leave, payroll (rate tables, runs, loans, payslips, tax, PF ECR/ESI/PT outputs), claims, grievances, visitors, party events, mcp; since gap1 P2-06 training, performance, workforce (timesheets, capacity) and int_feeds: `GET /api/int/availability` (scope `staff`, contract 17) and `GET /api/int/labour/establishments|employees|wages` (scope `labour`, contract "Labour-compliance feed (gap1 P2-06)").
- Worker (every 15 s):
  - sends events to PracHub;
  - posts payroll journals and reimbursements to PracFinance (scope `hrms`);
  - closes forgotten check-outs;
  - sends training due and overdue reminders (in-app, gap1 P2-06).
- Calls: PracAuth (inviting an employee as a user), PracFinance, PracHub, pracworkos (gap1 P2-06: `/api/int/hrms/work-hours` and `/capacity-load`, its key with scope `hrms`; not configured = the page says so), and a generic bank CSV export.

### PracClientPortal
**What it does:** The **client-facing portal**. Client users sit in a separate PracAuth tenant (`pracsphere-clients`) and are linked to one or more PracHub `party_id`s as owner, member or viewer. They can:
- review and approve drafts;
- answer document requests (upload, or confirm an item such as a draft return; gap1 P1-03) and see their documents;
- see invoices and pay online;
- follow filings (ROC, GST, tax, and since gap1 P1-03 TDS, FEMA, licences, trademarks and IP), legal matters, support tickets and service requests;
- read notifications and manage their profile.

Firm staff get an admin area. **It stores no source-app records, only a short-lived feed cache.** Drafts are live end to end; the other feeds are built but wait for their source apps.

**Ports / host:** `portal.db2.in` (proposed) · web 5850 · dev 5851 · API 8850 · db 6841

**Client sidebar** (`ClientShell.tsx`; an item shows only if its module is on for that client; English, Telugu and Hindi)
| Nav item | Route | What it does (source app) |
|---|---|---|
| Home | `/` | Announcements, "Needs your attention", cards, all my clients |
| For your review | `/review` | Drafts to view as PDF, approve or send back for changes (PracDraftDesk) |
| Documents we need | `/requests` | Document requests and client uploads; owners confirm confirmation items; shows the area that asked and "n of total done" (PracVault) |
| Documents | `/documents` | View and download documents (PracVault) |
| Invoices | `/invoices` | Invoices, pay by redirect, receipts, statement (PracFinance) |
| Filings | `/filings` | MCA, GST, income-tax, TDS, FEMA, licence and trademark/IP status, plus a 90-day calendar (PracROC, PracGST, PracTax, PracTDS, PracFEMA, PracLicenses, PracIPR) |
| Legal matters | `/matters` | Matters and hearings (praclegal) |
| Support | `/support` | Support tickets (PracSupport) |
| Ask us | `/service-requests` | Service requests to the firm |
| Header: Notifications / Profile | `/notifications`, `/profile` | Inbox; details, preferences, invite colleagues, sessions, my activity |

**Staff admin sidebar** (`/admin/*`)
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/admin` | Overview and connected apps |
| Client access (manager+) | `/admin/access` | Access list, invitations (including bulk CSV), suspend and revoke, party links |
| Service requests (member+) | `/admin/requests` | Service request queue |
| Announcements (manager+) | `/admin/announcements` | Announcements, including scheduled ones |
| Activity (manager+) | `/admin/activity` | Portal activity, CSV export |
| Preview as client (admin) | `/admin/preview` | Read-only, audited preview of one client's views |
| Settings | `/admin/settings` | Sections, modules, per-client overrides, branding, terms, service catalogue |

**Data & governance**
- Database: own PostgreSQL 16. Holds client user links, roles, settings, announcements, notifications, service requests, the feed cache, rate limits, the audit log and the outbox.
- **Protection:**
  - PAN is shown masked (ABCDE\*\*\*\*F), **Aadhaar is never shown**, and bank accounts show the last 4 digits only;
  - uploads are checked for size, name, file type (magic bytes) and zip rules; EICAR is always refused, and ClamAV is used when configured;
  - every feed item is re-checked against its party (`feed.scope_violation`).
- **Two realms:** client tokens and staff tokens are refused by each other's API.
  - Staff need grant `app:pracclientportal:<level>`.
  - Client owners must use 2-step verification.
  - Staff can never get a client token. Preview needs a reason, lasts 1 hour, is GET-only and audited, and allows no downloads.
- Audit: an audit row and outbox event for every change **and every sensitive read**. The spec keeps `audit_logs` for 8 years; retention after a client leaves is an open question (Q-15).
- Approvals: owner invitations need approval.
- Retention: feed cache older than 15 minutes is purged.
- MCP tools (staff side only; client tokens are refused):
  - internal: `overview` (member), `list_announcements` (manager), `list_service_catalogue` (member);
  - client_confidential: `list_access`, `list_invites` (manager), `list_service_requests` (member), `get_service_request`.

**Services**
- Routers: client, admin, public, inbound (PracHub events: a merge re-points links, "no longer a client" suspends access, other apps' events become notifications), platform, mcp.
- Worker:
  - sends the outbox and purges the feed cache;
  - publishes scheduled announcements;
  - re-reads mirrored service requests from PracSupport;
  - hands queued e-mails (notifications, daily digest, announcements) to PracHub communications (`EMAIL_MODE=prachub`, gap1 P1-06; no SMTP code).
- **Feed client:** calls each app's `/api/portal/...` with a 60 s cache, a 15-minute stale copy, a 4 s timeout and a circuit breaker. Sources: PracDraftDesk, PracVault, PracFinance, PracROC, PracGST, PracTax, praclegal, PracSupport, and since gap1 P1-03 PracTDS, PracFEMA, PracIPR, PracLicenses. E-mail goes from `mail@db2.in` (`EMAIL_FROM`).
- PracAuth admin API: create client users, unlock, end sessions.

### PracDraftDesk
**What it does:** Non-litigation drafting: deeds, agreements, POAs, wills, board resolutions, bank letters, declarations, receipts and indemnity bonds. It has:
- a governed template library (30 categories, 194 templates migrated from PracCA) and one backend template engine;
- a generation wizard that prefills PracHub parties;
- a rich editor with versions, review and approval;
- DOCX/PDF export;
- a document register: client, party roles, term and expiry, obligations checklist, signatories;
- execution and lifecycle (gap1 P2-07): an execution checklist, a cited and unverified stamp-duty reference for
  Telangana and Andhra Pradesh (never computed) with the stamp details, clause checks as explained warnings, signatory
  status (sent, signed, declined), an e-sign adapter with no provider, termination, renewal reminders, and drafts
  requested by other apps (`POST /api/service/drafts`).

Court papers are out of scope (they belong in praclegal). This is the reference implementation for `_apptemplate`.

**Ports / host:** `draft.db2.in` · web 5860 · dev 5861 · API 8860 · db 6851

**Sidebar** (`frontend/src/App.tsx`)
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/dashboard` | Count boxes that each open a filtered list: active, awaiting signature, my reviews, obligations due |
| Drafts | `/drafts` (+ editor) | Draft list with client column and filters (incl. Terminated). The editor has clause checks, versions, comments, submit and approve, export, and an **Execution** tab: checklist "n / total done" (review, stamp duty, signatures, executed, signed copy in PracVault, registration, renewal reminder), stamp-duty reference and stamp details, termination |
| Client documents | `/clients` | Client 360 and documents between two parties |
| Obligations | `/obligations` | Firm-wide obligations checklist, due-within filter, add obligation |
| Library | `/library`, `/generate` | Template library and the generation wizard (prefill, preview, required-field checks) |
| Firm templates (admin) | `/templates` | Write and publish templates and categories |
| Settings (admin) | `/settings` | Firm profile (name, PAN, GSTIN, TAN) and settings |

**Data & governance**
- Database: own PostgreSQL 16. Tables: categories, templates, template_versions, drafts (soft delete; `submitted_by`, `engagement_id`, `request_key`, termination since migration 0006), draft_versions, draft_parties (PracHub snapshot), draft_comments, draft_reviews, draft_shares, draft_obligations, draft_signatories (status, method, e-sign reference since 0006), export_records, notifications, numbering_sequences, tenant_settings, user_favourites, user_recent_templates, users, audit_logs, outbox_events.
- Statutory content: `backend/app/reference/stamp_duty.json` is cited and `verified: false` until a professional signs it off; no duty amount is ever computed.
- PII: draft text and party details. The MCP `get_draft_text` tool is personal_sensitive. Religion is typed per partner for partnership Form No. 1 but **never stored in PracHub**. Service keys are stored hashed and compared in constant time. HTML is sanitised.
- Access (`app:pracdraftdesk:<level>`):
  - viewer: read; exports are watermarked;
  - member: generate, edit, version, comment, submit and execute their own drafts;
  - manager: approve, request changes, reopen, see all drafts;
  - admin: templates, categories, publishing, settings, deleting drafts that are still drafts.
- **Maker-checker:**
  - the reviewer must be a manager and not the preparer, and only the assigned reviewer or an admin can decide;
  - the approver is never the preparer or the submitter, admins included (gap1 P2-07; before, a manager could approve their own draft);
  - **signatories can sign, be sent for e-sign, and the draft be executed or get its signed copy only after approval**;
  - evidence lock: a stampable instrument is executed only with its stamp details (or "not applicable" with a reason).
- Audit: `audit_logs` plus the outbox, in the same transaction.
- Retention: the spec asks for daily DB dumps kept 30 days. Exported files go to PracVault. No data-retention rule.
- MCP tools: `find_drafts`, `get_draft`, `due_obligations` (client_confidential); `get_draft_text` (personal_sensitive); `drafts_summary`, `list_templates` (internal).

**Services**
- Routers: drafts (CRUD, generate, submit and review, versions, export), library, parties (PracHub proxy), register (clients, term, obligations, signatories), execution (stamp duty, clause checks, terminate, renewal reminder, e-sign), service_drafts (`/api/service/drafts`, scope `drafts`, idempotent; `/api/service/esign/events`, scope `esign`), settings, shares (review sharing and the portal feed), platform, mcp.
- Engines: template engine, DOCX (python-docx) and PDF export, numbering, diff.
- Outbox sender thread. Library seeding with `python -m app.seed_library`.
- Calls:
  - PracHub (parties, relationships such as `firm.partner_in`);
  - **PracVault** (files approved drafts with `POST /api/drafts/{id}/file-to-vault`);
  - PracHRMS (reviewers);
  - PracClientPortal (the live drafts-for-review feed).
- Called by: pracROC (`app/services/draftdesk.py`, board resolutions; no screen yet, P2-03 is the first user), PracLicenses (playbook step `POST /api/work/{id}/steps/{sid}/request-draft`, plus the deep links). praclegal and PracGST do not call it yet.
- E-sign provider: none configured (adapter only, Q-07/Q-15).
- `docs/architecture.md` rewritten 2026-11-04 (gap1 P2-07) to the built system.

---

## 7. Automation and pracSI suite

### pracAuto
**What it does:** A browser extension (WXT, Chrome MV3, React 19; internally still "PracBrow2") that helps staff with the GST, Income Tax e-filing, TRACES and MCA portals. It connects to the PracVault portal job queue with an agent token (`pva_…`). From there it lists the jobs assigned to the person, claims one, opens the portal tab and fills in the login. DSL actions can navigate, fill fields and download. It always stops at CAPTCHA, OTP, DSC, payment and the final review. Status: preview 0.1.0, loaded unpacked. Login autofill works on all 4 portals. The MCA fillers, downloads and status checks are not built: since 2026-11-04 (gap1 P0-05) they report **`not_implemented`** (orange "Not implemented" tag), never success.
**Ports / host:** WXT dev 5910 only. No backend or database of its own; it talks to PracVault (`vault.db2.in`).

**Screens (no sidebar)**
| Surface | Where | What it does |
|---|---|---|
| Popup | `entrypoints/popup` | Backend login and status; batch runner (claim and run; the batch card shows a `StatusTag` and "Login: held by the extension for this run (not shown)"). Developer Test Mode shows `not_implemented` as an orange tag. "Pause" only posts a status |
| Side panel | `entrypoints/sidepanel` | Backend login, then connection status and the automation runner (list, claim and run assigned jobs) |
| Options | `entrypoints/options` | One setting: the PracSphere API base URL |

**Data & governance**
- No database. The backend (agent) token is kept in `storage.local` (marked scaffold-only). A claimed job's login stays in the background service worker only: per job in `ClaimVault` (2 minutes, one run) and per portal tab for the fill (2 minutes, cleared when the tab closes). Nothing is written to extension storage.
- Portal passwords are never stored and, since 2026-11-04 (gap1 P0-05), never reach the popup or side panel: the claim response has no username or password (`hasLogin: true`) and the run re-attaches the login in the background. Developer Test Mode clears a typed password after the run.
- Portal text is never parsed as HTML (`showToast` uses `textContent`; a test fails on any HTML sink).
- Honest outcomes: a batch is `completed` only with evidence; placeholders are `not_implemented` and PracVault is told `failed` with a "Not implemented" note; runs that stop at CAPTCHA / OTP / review are not reported.
- There is no PracAuth sign-in and no audit log of its own (PracVault audits claims and outcomes). Tests: Vitest (`pnpm test`) since 2026-11-04.

**Services**
- PracVault `/api/agent/me`, `/api/agent/portal-jobs`, `…/claim`, `…/complete`.
- Actions: `login-gst`, `login-incometax`, `login-traces`, `login-mca`, MCA placeholders that return `not_implemented` (`fill-dir-12-appointment`, `fill-inc-22`, `fill-inc-24`, `check-srn-status`), and the DSL `website` engine.
- A 2-minute poll alarm exists but never fires. No manifest and no MCP.

### PracAutoDex
**What it does:** "Automation Studio", a single-user Windows desktop tool (PySide6 GUI, exempt from the Vite rule). Staff build and run Playwright browser automations for the Income Tax, GST, TRACES and MCA portals. An automation is an ordered list of steps; these are machine runs, so they are outside Rule 3. A second runtime, the CLI job runner (`python -m app.main`), picks up PracVault portal jobs. Runs always pause for a person at CAPTCHA, OTP, DSC, payment and submit.
**Ports / host:** local Studio API 127.0.0.1:8765. SQLite at `%LOCALAPPDATA%\PracAutoDex\studio.db`. No hostname.

**Sidebar** (`gui/main_window.py`. The tray menu has Open Studio, Execution Console, Logs, Downloads, Settings, Quit)
| Nav item | Page | What it does |
|---|---|---|
| Dashboard | DashboardPage | Stat counts, Playwright status, recent runs |
| Automations | AutomationsPage | List of automations: create, run, duplicate, delete |
| Automation Builder | BuilderPage | Step library and step editor for one automation. Branch, loop, try/catch and call-automation steps are marked "(not available yet)" |
| Executions | ExecutionsPage | Runs with pause, resume, cancel and retry. Status shown in its StatusTag tone (`not_implemented` = orange "Not implemented"). Retry is refused for a run that had secret inputs |
| Credentials | CredentialsPage | Save and delete portal logins; only "Has Password" is shown |
| Browser Profiles | ProfilesPage | Playwright profiles (browser, user-data folder) |
| Variables | VariablesPage | Global variables by scope; secret values are masked |
| Schedules | SchedulesPage | "Not available yet" notice; the form is disabled and the API refuses to create or change a schedule (501). Old rows can be deleted (gap1 P0-05) |
| Logs | LogsPage | Log files |
| Settings | SettingsPage | Install and check Playwright browsers |

**Data & governance**
- Tables: automations, automation_steps, automation_versions, automation_executions, step_executions, credentials, browser_profiles, global_variables, schedules, execution_artifacts, audit_logs.
- Credentials and secret variables are encrypted with Fernet (`STUDIO_ENCRYPTION_KEY` or a per-install key file). The API returns `has_password` only. Exports mask secrets. OTP is never logged.
- Runs (since 2026-11-04, gap1 P0-05): secret variables (`{{secret.x}}`) and credentials (`{{credentials.<name>.password}}`) are loaded into the run, and every stored or emitted record (step rows, execution row, events, logs, exports) shows `[secret:<ref>]` instead of the value. Migration 002 masks older rows. The `environment` scope holds only the names in `PRACAUTODEX_ENV_ALLOWLIST` (default none).
- Access: every `/api` call needs a per-install `X-Studio-Token` (2026-11-03); since 2026-11-04 the API also refuses non-loopback clients and foreign `Origin` headers (403) and binds loopback only. There is no PracAuth, and permissions are always true in single-user mode.
- Honest outcomes: steps the engine cannot perform end the run `not_implemented`; the CLI MCA fillers return `not_implemented` without opening the portal; a PracVault job is reported `completed` only with evidence (a screenshot), and `failed` with a "Not implemented" note for placeholders.
- Audit: only automation create/update/delete/publish and credential create are logged.
- **Risks:**
  - File steps accept any path.
  - Portal logins are kept here as well as in PracVault (IDG-2-007).
  - Existing installs keep pre-2026-11-04 run rows unmasked until migration 002 is run.

**Services**
- Studio API groups: dashboard, automations (CRUD, steps, validate, publish, versions, import/export, run, test), executions, credentials, browser profiles, variables, schedules (list and delete only), playwright (install, test selector, picker), step types (with `available`), logs. There is also a WebSocket for executions, which the GUI doesn't use.
- Portal presets: AIS, Form 16 and GSTR-2B open the portal and pause (assisted manual); DIR-12, INC-22 and INC-24 return `not_implemented` without opening the portal.
- Calls the PracVault agent API. No manifest and no MCP.

### pracAI
**What it does:** The suite's shared AI engine, and **the only app that calls a model**. Apps call it to run versioned prompt tasks (extract, classify, draft, summarise, map OCR fields to MCA forms) and to ask questions over knowledge collections. A model router enforces the data-class matrix. It was restored on 2026-11-03 without its own PII vault (D-30): PracSIVault is now the only vault and supplies the masks.
**Ports / host:** `ai.db2.in` (proposed) · web 5360 · dev 5361 · API 8360 · worker 8362 · db 6361 · local model server 8363

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Playground (member+) | `/playground` | Run a task on an input and see the output; a banner shows when the fake model is on |
| Tasks | `/tasks` | Task library and versions: copy, draft, edit, publish, run the examples |
| Models & providers | `/models` | Models list; add and test external providers |
| Routing policy | `/routing` | Routing for each data class, plus "Explain a route" (dry run) |
| Knowledge | `/knowledge` | Collections, document upload and ingest status, search and ask (shows the effective data class) |
| Runs | `/runs` | Run log, run detail, cancel |
| Usage & cost (manager+) | `/usage` | Runs, tokens, external cost, calls blocked by policy |
| Settings & consent (manager+) | `/settings` | Tenant setup, flags and budgets, purpose register, consent records |

**Data & governance**
- Tables: jobs, providers, models, routing_policies, tenant_settings, tasks, task_versions, runs, run_attempts, usage_daily, collections, kb_documents, kb_chunks, purposes, consents, users, audit_logs, outbox_events. The legacy `vault_*` tables are still in the models.
- Data-class routing:
  - every request carries a `data_class`, and a missing one counts as personal_sensitive;
  - **personal_sensitive never goes to an external provider**;
  - client_confidential goes external only with the tenant flag plus a DPA.
- PII is redacted to `[TYPE_n]` before any external call. Stored prompts and outputs are always redacted, and the redaction map is never stored. Async input and results are encrypted. A retention purge job runs on the worker.
- Access: grant `app:pracai:<level>`. Service callers use scopes `extract` and `tasks`. Every change is written to the audit log and outbox. Budgets and caps block external spend.
- MCP tools (no task runs exposed): `list_tasks`, `get_task`, `list_collections` (internal); `list_runs`, `get_run`, `list_documents` (client_confidential); `search_collection` (client_confidential, member+).

**Services**
- APIs: tasks (`/tasks/{key}/run`; seven system tasks, including `structured_json` since gap1 P0-06: caller-supplied instructions and answer schema, validated against that schema), `/extract`, runs, gateway (providers, models, routing, usage, `/redact/preview`), knowledge (collections, upload, search, ask), settings (purposes, consents), audit.
- Worker job kinds: `run_async`, `kb_ingest`, `vault_rewrap`, `retention_purge`.
- Providers: a local llama.cpp/Ollama server (Qwen2.5-7B Q4, Phi-4-mini, bge-m3), Anthropic, OpenAI, and a fake test model.
- Calls PracSIVault (masks) and PracHub. Called by pracMDOCR, pracROC (`answer_with_context`), PracFinance and PracSync (`structured_json`), each with its own service key (scope `tasks`); pracMEM will call it once built.

### pracMDOCR
**What it does:** Local OCR service. Each uploaded file becomes a job carrying a data class, purpose, party ids and retention. A worker runs each job through a 9-step checklist:
1. text layer (pypdfium2), otherwise Tesseract 5;
2. Markdown;
3. classify;
4. rule-based fields with Indian validators (GSTIN check digit, Verhoeff);
5. vault tokens;
6. human review when unsure;
7. webhook to the caller.

Corrections feed rule suggestions, which an admin promotes. **No external OCR or AI provider is used.**
**Ports / host:** `ocr.db2.in` (proposed) · web 5370 · dev 5371 · API 8370 · worker 8372 · db 6371

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/` | Job counts and summary |
| New job (member+) | `/jobs/new` | Batch upload with default data class, purpose and parties; reports duplicates and encrypted PDFs |
| Jobs | `/jobs`, `/jobs/:id`, `/jobs/:id/review` | Jobs list with "n / 9 done". The job page is its checklist; the review page shows the page image with boxes, masked Markdown and the fields to confirm, correct or reveal |
| Review queue (member+) | `/review` | Jobs waiting for a person to review fields |
| Doc types | `/doc-types` | Versioned document types; edits are admin-only |
| Field rules (admin) | `/field-rules` | Extraction rules, rule tests, promoting correction suggestions |
| Retention & privacy (admin) | `/settings/privacy` | Retention settings, purge forecast, purge by party, legal hold |
| Audit log (manager+) | `/audit` | Audit rows with filters and export |
| Integrations (admin) | `/integrations` | Webhooks to calling apps and the delivery log with resend |

**Data & governance**
- Tables: jobs, job_steps, pages, job_outputs, extracted_fields, field_corrections, doc_types, field_rules, tenant_settings, integrations, webhook_deliveries, users, audit_logs, outbox_events.
- **All source files, page images and OCR text are encrypted** with MultiFernet.
- Extracted PII becomes a `pii:` token in PracSIVault. Names and addresses are Fernet-encrypted, and fields are shown masked.
- Data class defaults to personal_sensitive. **Files and OCR text are deleted 90 days after the job (default).** Purge by party and legal hold are supported.
- Revealing a field or exporting unmasked needs manager level plus a reason, and is audited. Grant `app:pracmdocr:<level>`; service scope `ocr`.
- MCP tools: `list_jobs`, `get_job` (client_confidential; checklist only, no text or values), `job_summary`, `list_doc_types` (internal).

**Services**
- APIs: jobs (create, result, page image, Markdown, step retry/mark-done, review, hold, export, delete), fields (confirm, correct, reject, reveal), review queue, doc types, field rules, privacy, integrations, audit.
- Worker: 10-minute lease, 3 attempts with backoff, daily purge.
- Calls PracSIVault (tokens, reveal), pracAI `/api/extract`, PracHub, and caller webhooks.

### pracBrowser (+ desktop shell)
**What it does:** Two parts share one backend.
- **Headless job service:** runs read-mostly portal jobs with Playwright, unattended: MCA master data and SRN status, GST status and GSTR-2B, 26AS, TRACES. Jobs come from the UI, schedules or other apps, and results go back by webhook. A person creates each portal session once through a live view, and it is stored encrypted. CAPTCHA, OTP or an expired session moves the job to `waiting_for_human`.
- **Windows desktop browser** for government portals (Tauri 2 on WebView2, an accepted exception): tabs, sleeping tabs, a tracker block list, and "Work as client X", which files downloads to the backend. A PracSphere side panel handles pairing, the client picker and the activity log. There is no password manager, autofill is off, and nothing is injected into portal pages.

Write actions (file, submit, pay, DSC) are refused by the playbook rules. **No real-portal playbooks exist yet; only mock-portal ones are seeded.**
**Ports / host:** `browser.db2.in` (proposed) · web 5380 · dev 5381 · API 8380 · worker 8382 · db 6381 · mock portal 8383 · desktop 1480–1484

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Dashboard | `/` | Job summary |
| Live board | `/live` | Running and waiting jobs |
| Jobs | `/jobs`, `/jobs/:id`, `/jobs/:id/human` | Jobs list. The job page has a step checklist, evidence and a replay player. The human page is where a person does the CAPTCHA, OTP or DSC in the live view |
| New job (member+) | `/jobs/new` | Queue a read-only job (type, session, data class, purpose, parties) |
| Sessions | `/sessions` | Portal sessions (create via live view, re-sign, revoke), plus desktop devices and activity |
| Schedules | `/schedules` | Recurring jobs, with run-now |
| Downloads | `/downloads` | Encrypted downloads from jobs or the desktop app |
| Audit log (manager+) | `/audit` | Audit rows |
| Settings (admin) | `/settings` | Tenant settings and integrations |
| (not in nav) | `/desktop/connect` | Approve desktop pairing |

**Data & governance**
- Tables: portal_sessions (encrypted storage state), jobs, job_steps, step_evidence, downloads (encrypted), schedules, integrations, webhook_deliveries, playbook_cache, live_views, desktop_pairings, desktop_devices (token stored only as SHA-256), desktop_activity (host names only), party_snapshots, users, audit_logs, outbox_events.
- **No passwords are stored.** Live-view keystrokes stay in memory; tests check that typed text never reaches the DB, audit, outbox or logs. Logins use a single-use PracSIVault credential lease. The desktop token is protected with Windows DPAPI.
- Access:
  - grant `app:pracbrowser:<level>`; service scope `jobs`;
  - desktop tokens are refused on console routes;
  - a desktop device keeps its owner's level as last synced, so removing a grant takes effect at the next sign-in or when the device is revoked.
- Pacing is 1–3 s between actions, with stock Chromium (no stealth tricks).
- MCP (hand-rolled JSON-RPC): `list_job_types`, `list_sessions`, `queue_job`, `sign_in_session`, `get_job`, `list_jobs`. Viewers can't queue jobs or sign in. Results above `MCP_MAX_DATA_CLASS` are withheld.

**Services**
- APIs: jobs (board, log, evidence, live frame/click/type, step retry), sessions, schedules, files, playbooks, desktop (pairing, devices, parties, files, activity), admin.
- Worker: Playwright runs, schedules, webhooks, PracHub outbox, retention purge.
- Calls pracAgentChromeEX (playbooks), PracSIVault (lease redeem), PracHub, and caller webhooks (`POST <app>/api/events/pracsi`).

### pracAgentChromeEX (PracAgent for Chrome)
**What it does:** An MV3 Chrome extension plus an admin console. It fills forms on MCA21 V3, GST and Income Tax from PracSphere data, inside the user's own signed-in session.
- It runs versioned JSON playbooks (fill, click, select, upload, wait, read, human) as a run checklist, with a field-diff preview.
- A person must act at CAPTCHA, OTP, DSC, submit and pay.
- It reads back the SRN, challan or ARN and sends it to the calling app by webhook.
- "AI agent mode" lets MCP agents drive Chrome through a native host. It is off by default.

**It has been verified only against a mock portal.**
**Ports / host:** `agent.db2.in` (proposed) · web 5390 · dev 5391 · API 8390 · db 6391 · app key `pracagent`

**Sidebar** (admin console)
| Nav item | Route | What it does |
|---|---|---|
| Runs | `/runs`, `/runs/:id` | Fill runs: checklist, artifacts, results, webhook retry |
| Playbooks | `/playbooks`, `/playbooks/:key` | Playbook editor: draft, lint, review, verify, publish, retire |
| Portals & permissions (admin) | `/portals` | Portals and tenant portal settings |
| Audit log (manager+) | `/audit` | Audit rows |
| (not in nav) | `/extension/connect` | Extension pairing hand-off |

The extension's side panel covers pairing, picking the entity and form, preview, fill, the human-step prompt, results, "Fill sign-in from vault" and AI agent mode.

**Data & governance**
- Tables: portals, tenant_portal_settings, playbooks, playbook_versions, runs, run_steps, run_artifacts, reveal_records, extension_sessions, integrations, webhook_deliveries, users, audit_logs, outbox_events.
- PII arrives only as `pii:` tokens; raw PII from a source is refused. A reveal goes through PracSIVault with a purpose and the run id.
- Credential leases are held in memory only and redeemed once, with no-store. Run-time guards block human steps and password fills.
- Access: grant `app:pracagent:<level>`. Every change goes to the audit log and outbox.
- Agent mode audits every call to `%LOCALAPPDATA%\PracAgent\audit\*.jsonl` with values masked. It can drive only tabs in the PracAgent tab group, and `javascript_tool` is off by default.
- MCP tools: `list_runs`, `get_run` (client_confidential; no filled values), `list_playbooks`, `get_playbook` (internal; no step bodies).

**Services**
- APIs: extension sessions, playbooks (versions, lint, publish), runs (steps, human-confirm, reveal, credential lease, results), admin.
- Worker: webhook delivery.
- Fill data comes from PracROC (built) and PracGST (proposed). It serves playbooks to pracBrowser.

### PracSIVault
**What it does:** The **pracSI vault**. It holds:
- client portal credentials;
- personal details and identity documents, linked to PracHub parties;
- office API keys and personal items.

It offers per-item grants, single-use executor leases for PracAgent with approval for sensitive actions, full audit and immediate revocation. It also serves the suite's `pii:` token API. It is **separate from PracVault and never reads it** (D-08). **Its Docker stack has not been run yet.**
**Ports / host:** `sivault.db2.in` (proposed) · web 5340 · dev 5341 · API 8340 · db 6341

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Vault | `/items`, `/items/:id`, `/parties/:id` | Items with stat cards, filters and "Add to vault". The item page shows masked details, reveal with a reason, sharing, document and history. The party page lists every item for one client |
| Approvals (member+) | `/approvals` | PracAgent requests waiting for approval; you can't approve your own |
| Agent activity (member+) | `/agent` | Agent requests, uses and refusals; secrets are never shown |
| People (manager+) | `/people` | People who have signed in; offboard or reactivate |

**Data & governance**
- Tables: vault_items, item_grants, agent_requests, pii_tokens, users, audit_logs, outbox_events.
- **Envelope encryption:** each item has its own Fernet key, wrapped by `VAULT_KEYS` (MultiFernet, rotated with `python -m app.crypto rotate`).
- A secret can leave encryption only three ways, and each is audited:
  1. a person reveals it (needs a `view` grant plus a reason);
  2. the executor redeems a lease (scope `redeem`; single use; bound to one person, item and action; valid 600 s; only the hash is stored);
  3. an app reveals a PII token (scope `vault`; needs a purpose and reason).
- Grants on an item are view, use, edit and share, given to a person or a level, optionally until a date. Personal items are owner-only. Admins see secrets only through an audited grant.
- Revocation is immediate. **Offboarding** suspends the user, revokes their grants, cancels their agent work and marks every secret they could see as `rotation_due`.
- Actions that need another person's approval: prepare_submission, change_account_details, change_password, add_user, delete_data.
- OTP/TOTP seeds and CAPTCHA answers are refused. Aadhaar is kept as the last 4 digits only.
- Access: grant `app:pracsivault:<level>`, re-checked against PracAuth.
- MCP tools (bridge-only, so pracMCP never shows them to the model): `find_credentials`, `request_credential_use`, `check_credential_request`, `report_credential_use`.
- Planned: step-up MFA before a reveal, and an encrypted DR export.

**Services**
- APIs: items (CRUD, reveal, document, grants, history), parties, agent (directory, requests, leases/redeem), approvals, people, PII (`/vault/tokens`, `/vault/reveal`, `/vault/masks`).
- Worker: sends the outbox to PracHub.
- Used by: pracBrowser and pracAgentChromeEX (leases), pracAgentLite (through pracMCP), pracMDOCR and pracAI (tokens and masks), pracAiSync (directory only).

### pracAiSync
**What it does:** A hub plus a CLI (`pracaisync`) that keeps three things in step on each connected AI system (Claude Code, Codex, PracAgent Lite):
- the pracskills library;
- pracMEM memory;
- the PracSIVault directory (metadata only).

Sync runs are checklists, and each system has a data-class ceiling. No secrets pass through the hub. v0.1, not deployed.
**Ports / host:** `aisync.db2.in` (proposed) · web 5320 · dev 5321 · API 8320 · db 6321

**Sidebar**
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | Systems, stale systems, skills behind, runs needing attention, proposals, memory waiting |
| Connected systems | `/systems` | Connect, rotate key, disconnect (admin) |
| Skills | `/skills` | The pracskills library as systems receive it; rescan |
| Sync runs | `/runs` | Each run is a checklist, with retry or mark done (manager+) |
| Proposals (manager+) | `/proposals` | Skill changes sent back from systems: view the diff, accept or reject |
| Memory relay (manager+) | `/relay` | Relay queue counts; flush |

**Data & governance**
- Tables: nodes, skill_blobs, skill_snapshots, skill_files, skill_proposals, sync_runs, mem_relay, users, audit_logs, outbox_events.
- Node keys (`pas_`) are stored as SHA-256 and shown once.
- Memory events are sealed with `RELAY_KEYS`, dropped once pracMEM accepts them, and **purged after 7 days**. No API returns relay text.
- Each system has a max data class: skills need internal, the vault directory needs client_confidential, masks need personal_sensitive. Claude Code and Codex are advised to stay at internal.
- Skill writes need a manager's acceptance, `SKILLS_WRITABLE=true` and a base-hash match. Audit rows carry counts only.
- MCP tools (internal): `overview`, `list_systems`, `list_skills`, `list_sync_runs`, `relay_status` (manager+).

**Services**
- Staff APIs.
- Node API `/api/node/*` with `X-Prac-Node-Key`: plan, heartbeat, skills, proposals, memory events and context, vault directory.
- `/api/events/vault`, from PracSIVault (not sent yet).
- Worker (every 30 s): forwards memory to pracMEM and sends the outbox to PracHub.

### pracMCP
**What it does:** **The single MCP gateway between AI agents and the Prac\* apps.** An agent connects once, with a `pmcp_` key or the person's PracAuth token, and acts as that one person. It sees `<app>__<tool>` tools, filtered by data class, write permission and level, and every call is logged. Each app serves its own tools (contract 9). Not deployed yet.
**Ports / host:** `mcp.db2.in` · web 5330 · dev 5331 · API 8330 · db 6331

**Sidebar** (all member+)
| Nav item | Route | What it does |
|---|---|---|
| Overview | `/` | What the gateway does; summary |
| Connections | `/connections` | Agent connections for the signed-in person: create, authorize (PracAuth sign-in), set limits, rotate key, revoke |
| Call log | `/calls` | Every tool call, allowed or refused |
| Apps | `/apps` | Upstream apps: register, edit, health check |

**Data & governance**
- Tables: upstreams, agent_connections (each holds its own encrypted, revocable PracAuth session), tool_calls (argument keys plus a SHA-256 digest of the arguments, **never the values**), users, audit_logs, outbox_events.
- **Gate rules (`policy.py`); every rule must pass:**
  1. Destructive and human-step tools are never exposed.
  2. The tool's data class (missing = personal_sensitive) must be at or below min(connection limit, app ceiling). personal_sensitive also needs a connection whose model runs locally.
  3. Writes need `allow_write` on both the connection and the app.
  4. The person's level in the app must be at least the tool's `min_level`, and the app checks again itself.
- Bridge-only tools are hidden from the model but can be called by a client plugin. Calls are rate-limited per caller. Successful writes are also audited and sent to PracHub.

**Services**
- `POST/GET/DELETE /api/mcp` (the gateway), console APIs, manifest.
- Discovers upstream apps through their manifests. `docs/tools-by-app.md` lists the tools of 25 apps; **the only write tools are PracROC's `act` and `act_people`**. Native tool: `pracmcp__list_apps`.

### pracAgentLite
**What it does:** "PracAgent Lite", a slimmed fork of an open-source agent (MIT), for Prac\* work, government-portal filings, tenders, office documents and browser automation. The desktop app, TUI, dashboard and most chat platforms (all but Telegram and Email) and most providers were removed. It adds:
- skills: `pracsphere-apps`, `gov-portal-work`, `tender-work`;
- plugins: `pracsphere-pii` (masks PAN, Aadhaar, GSTIN, bank and card numbers in tool results) and `pracsphere-vault` (PracSIVault logins through pracMCP).

It reaches the apps **only through pracMCP**. First smoke run 2026-11-04 (gap1 P0-09, one-shot CLI against a stub of pracAI's local model server); setup, MCP and vault flows still untested.
**Ports / host:** none planned (upstream defaults are loopback only). Command `pracagent`; data folder `%LOCALAPPDATA%\pracagentlite`.

**UI:** no web UI or sidebar; a CLI plus a Telegram/Email gateway.

**Data & governance**
- No database of its own.
- Recommended settings: `redact_pii: true`, `allow_private_urls: false`, protected instruction files.
- The vault lease is held in memory and passed straight to pracBrowser, so the model never sees a password. CAPTCHA, OTP, DSC and submit/pay are always done by a person.
- The example config defaults to the local model server run for pracAI (`provider: custom`, `http://127.0.0.1:8363/v1`) since gap1 P0-06. **Open (Q-04, Sai):** accept the agent as an exception to "pracAI is the only service that calls a model", or give pracAI an OpenAI-compatible facade so its traffic is routed and logged by pracAI.
- Model route: the example config defaults to pracAI's approved local model server (`custom`, `http://127.0.0.1:8363/v1`); external providers only per invocation for public/internal work. **Open (Q-04):** pracAI has no inbound chat endpoint (the agent calls the model server directly) and the agent needs a 64K-context model.

**Services:** pracMCP (`https://mcp.db2.in/api/mcp`); through it, the PracSIVault bridge tools and pracBrowser `sign_in_session`.

### pracMEM (spec only)
**What it does (planned):** A shared memory service.
- Side A captures coding-agent session events.
- Side B captures business events from apps and staff.

Events will be redacted and compressed through pracAI. They will come back as session-start context, MCP search and per-client context packs. Planned stack: FastAPI, PostgreSQL + pgvector, Vite, a Python CLI. PII will be held only as vault tokens. **No code yet.**
**Ports (proposed):** `mem.db2.in` · web 5350 · dev 5351 · API 8350 · worker 8352 · db 6351
**Planned data:** spaces, sessions, events, inbox, observations; `<private>` exclusions, erasure, legal hold.
**Planned APIs:** `/api/events`, `/api/sessions`, `/api/context/pack`, `/api/search`, MCP. These are blocked until pracAI adds a token-returning redaction route, `/api/embed` and the `mem_*` tasks.

### pracskills (skill library, not an app)
About 95 business skills (`SKILL.md` folders), curated on 2026-11-02 from the MIT claude-skills set. Sai's rule: only what PracSphere, the office tools and PracWorkOS need, and no coding skills. Areas: operations, project management, productivity, documents, finance, C-level advisor, growth, commercial, marketing/SEO, research, agents. Indian statutory work comes from PracSphere playbooks, not from these skills. pracAiSync distributes the library (Docker mounts it read-only). Changes come back only as proposals a manager accepts. No ports, database or UI.

#### pracSI suite-wide governance (`pracSI/SUITE-CONTRACTS.md`)
- **Stack:**
  - Python 3.13 FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, with a DB job table worker (`SKIP LOCKED`); no Celery or Redis.
  - Vite + React 19 + AntD 6.
  - Tesseract, Playwright and the local model server run as tools behind Python.
  - **pracAI is the only app that calls a model.**
- **Auth:**
  - PracAuth grants `app:<key>:<level>`.
  - Credentials minted from a sign-in (extension sessions, desktop devices, MCP connections) stay tied to the person and end when PracAuth disables them (rule 9).
  - App-to-app calls use hashed, scoped `X-Prac-Service-Key`s.
- **Data classes** (every request, document and job carries one; a missing class counts as personal_sensitive):

  | Class | External AI allowed? |
  |---|---|
  | public | Yes |
  | internal | Only an enterprise provider with a no-training agreement |
  | client_confidential | Only with the tenant flag plus a DPA |
  | personal_sensitive | Never; local models only |

  Enforced by pracAI's router, pracMCP and pracAiSync's ceilings.
- **DPDP Act 2023:**
  - every job records its purpose and party_ids;
  - identifiers and secrets live only in PracSIVault, and other apps hold `pii:<uuid>` tokens;
  - Aadhaar is masked to the last 4 digits;
  - every reveal is audited;
  - source files and OCR text are kept 90 days by default;
  - portal passwords are used only through single-use leases, never in model context, logs or results;
  - no training on client data;
  - prompts and outputs are logged redacted.
- **Human steps:** CAPTCHA, OTP, DSC, final submit/pay and any payment always stop the agent with `waiting_for_human`. No CAPTCHA solving and no evasion. One session per login, with 1–3 s pacing.
- **Audit:** every pracSI app writes `audit_log` plus `outbox` in the same transaction as the change, and sends activity to PracHub.
- **Hardware baseline:** i5-11400F with 32 GB RAM and no usable GPU, so local models are CPU-only 3–8B Q4 at about 5–12 tok/s.

---

## 8. Not apps

- `pracCaptha`: Python training and utility folder (dataset, `train_captcha.py`); no server.
- `legacy/`: retired PracCA (its modules moved to PracAudit, PracVault, PracDraftDesk and others).
- `state/`, `testdata/`, `othermisctools/`, `mobileapps/`, `docs/`, `prompts/`: support folders. `state/pracdeploy.py` is superseded by PracDevOps.

---

## 9. Governance gaps found during this survey

These are open items that the apps' own docs or code show. They are listed here so they are not lost. Nothing was changed.

| App | Gap |
|---|---|
| PracWebTools | Partly closed 2026-11-04 (gap1 P0-01): PracAuth sign-in on every route, owner/tenant-scoped SBI extractions, 30-day retention, DB untracked and ignored; built on branch `gap1/p0-01`, pending deploy. Remains: Sai to run the git history purge, allow the tools.db2.in return origin in live PracAuth, and decide on pre-sign-in rows and client notification. Was: **No sign-in on the web build.** Anyone who reaches tools.db2.in can use every tool and read or delete every stored SBI bank-statement extraction (the original PDFs are kept as BLOBs). A copy of `data/sbi_extractions.db` is tracked in git |
| PracWebTools | New 2026-11-04 (gap1 P0-01): stored SBI statements (bank PII) are not encrypted at rest, and storing or deleting one writes no audit row and no PracHub event |
| pracfinance | Closed 2026-11-04 (gap1 P0-02): GAP-SEC-01 code default is `token`; header mode only in development on 127.0.0.1. Closed 2026-11-04 (gap1 P0-02): GAP-SEC-03 approver/decider/requester always from the session; self-approval 403. Partly closed 2026-11-04 (gap1 P0-02): GAP-AUD-02 approval events are hash-chained and append-only; other domain changes are not. Partly closed 2026-11-04 (gap1 P0-02): real client data still sits in the dev DB; synthetic reset and wipe steps ready (`docs/gap-implementation-1/P0-02/DEV-DATA.md`), Sai runs the wipe |
| pracfinance | Partly closed 2026-11-04 (gap1 P2-09): the per-company self-approval settings are overridden when `PRACFINANCE_ENFORCE_MAKER_CHECKER=true` (default off until Sai decides); the dev DB and live `.env` items remain. Was: New 2026-11-04 (gap1 P0-02): the dev DB container `pracfinance-pg` is published on 0.0.0.0:5440 (all interfaces); live `.env` still says `ENVIRONMENT=development` (IDG-1-002/015); per-company "allow self-approval" settings (AutoMate vouchers, bank bounces and suspense, write-offs) can switch maker-checker off |
| pracfinance | Partly closed 2026-11-04 (gap1 P2-09): "none of the 20 sub-apps accepted" (final review): acceptance evidence for all 20 (`pracfinance/docs/acceptance/`, 113 DB-backed outcome tests); proposed 16 `accepted with known gaps`, 4 `not ready` (Expenses, Tax, Connect, AutoMate, which show "Preview — not for live use"). Remains: Sai signs off each status; the browser UAT on fin.db2.in (Pass B) is pending deploy |
| pracfinance | New 2026-11-04 (gap1 P2-09): found by the acceptance tests: GAP-TAX-03 a tax workpaper ties to one control account, so an intra-state month with split CGST/SGST accounts never ties; GAP-CSH-04 cash count adjusted without a reviewer; GAP-AST-17 depreciation runs without review; GAP-GRP-05 eliminations without maker-checker; GAP-INT-06 Connect review records no reviewer; GAP-CLS-05 close self-approval answered 409 not 403. Fixed in the batch: GAP-TAX-02, GAP-PAY-02 approve-from-draft, a cross-organisation change of a tax workpaper, a PracCost allocation run that failed for a new company |
| pracSphere site | Closed 2026-11-04 (gap1 P0-09): lead PII Fernet-encrypted, `/api/leads` rate limited (429), retention/erasure command, privacy text drafted. Live steps for Sai: set `LEADS_PII_KEYS`, encrypt legacy rows, approve the wording and schedule the purge. Was: lead PII in plain text, no rate limit, no retention, privacy page silent |
| pracSphere site | Closed 2026-11-04 (gap1 P1-09): lead retention policy written down (365 days, DPDP s.8(7)/s.12(3), unverified) and served through contract 13 with record holds. Found: `app/purge_leads.py` (the P0-09 CLI) does not read PracHub holds; the compose stack is not on the `pracsphere` network, so PracHub reaches it through host ports |
| pracworkos | D-SEC-1/3/4/5/7. Closed 2026-11-04 (gap1 P0-03): D-SEC-1 (hard delete needs `office.job.purge`, admins only; members archive and restore) and D-SEC-4 (one visibility rule on every query of office work). Partly closed 2026-11-04 (gap1 P0-03): D-SEC-3 (work in workspaces you are not in no longer shows anywhere; per-record privacy inside shared personal / health / family / legal workspaces still open), D-SEC-5 (travel number masking and journal search exclusion enforced; health sharing and family matrix still records only), D-SEC-7 (office jobs have Normal / Private / Legal-confidential levels; legal workspace records have no level yet) |
| pracworkos | New 2026-11-04 (gap1 P0-03): D-SEC-2 still open (plain members cannot write in family / personal / health domains). The live API connects as a database superuser, so RLS is bypassed there (IDG-1-018); the P0-03 visibility rule runs in Python and does not depend on RLS |
| PracSupport | Closed 2026-11-04 (gap1 P0-04): the five tables (status incidents already were) and 48 more global tables holding tenant data are tenant-scoped (migration 0002, deploy pending), generated modules audited with a statement guard and a two-tenant sweep over every route, staged attachments deleted after 24 h. Was: five tables not tenant-scoped (notifications, watchers, escalations, status incidents, team members); generated modules unaudited; staged attachments never cleaned up |
| PracSupport | (gap1 P0-04) Open (route errors partly closed 2026-11-04 by gap1 P2-11: 46 of the 50 are in modules now hidden as later/drop; `/tenancy/*` and `/users` fail only on fixture rows): migration 0002 backfills the live database on the next deploy (Sai). A staging run with a real second tenant through PracAuth is still needed before a second firm is onboarded (IDG-1-010). The two-tenant sweep lists generated routes that error for reasons unrelated to tenancy (`docs/gap-implementation-1/P0-04/route-sweep-report.json`) |
| PracSupport | Closed 2026-11-04 (gap1 P2-11): every screen classified core/later/drop (`frontend/src/config/moduleClassification.json`, table in the PracSupport section); later/drop hidden from all sidebars behind `VITE_PRACSUPPORT_LATER_MODULES` with a "Not available yet" page; each visible module names a tested business rule; maker-checker added to service-request and change approvals. Was: much of PracSupport is generated registers (CRUD, no business behaviour) |
| PracSupport | (gap1 P2-11) Open: deleting the drop modules' code and tables needs Sai; later-module APIs stay mounted; status notifications through PracCommunications (P1-06) wait for that batch; agents have no knowledge-article authoring screen. Closed 2026-11-04 (gap1 P1-05): the ticket <-> pracworkos job link is built (both sides show the link and the other's status) |
| PracGST | Partly closed 2026-11-04 (gap1 P0-07): viewer read-only and per-client access built; statutory constants moved to a cited rate set with a verification register. Remaining: no encryption at rest (storage-layer approach documented, host change for Sai); the rate set is not yet verified by a professional |
| PracTax | Partly closed 2026-11-04 (gap1 P0-07): maker-checker on ITR filing, CSV formula escaping, cited rate sets with a verification register and final-lock. Remaining: no encryption at rest (approach documented, host change for Sai); rate sets not yet verified by a professional (spec/08 Q-01) |
| PracTax | Partly closed 2026-11-04 (gap1 P2-02): review §2 income-tax depth built on `gap1/p2-02`, pending deploy: ITR-1 to ITR-4 preparation with validation categories and a NOT FOR UPLOAD export, AIS/26AS reconciliation, lot-wise capital gains, FA/FSI/TR with foreign tax credit and Form 67 reminder, 15CA/15CB checklist (PracFEMA data, UDIN, maker-checker), PracAudit tax-audit link, belated/revised eligibility, appeals in the PracHub notice register. Remains: depth statutory data unverified (spec/08 Q-P202-1); export not mapped to the official utility schema (Q-P202-2); ITR-5/6/7 and ITR-U not prepared; AIS read from PracTax layout only; s.50C/54-54F not modelled; one revised record per AY |
| pracROC | Partly closed 2026-11-04 (gap1 P0-09): director PAN encrypted and masked, Aadhaar last 4 only, `encryption.md` rewritten. Remaining: Aadhaar legal reading and live data steps need Sai. Was: stale `encryption.md`, director PAN in clear, Aadhaar caveat |
| PracHub (all apps) | Partly closed 2026-11-04 (gap1 P1-01): the engagement master and service catalogue are built in PracHub (contract 10: `engagement_id`, links from apps, setup checklist with maker-checker); built on branch `gap1/p1-01`, pending deploy. Partly closed further 2026-11-04 (gap1 P1-02): Praclead, pracworkos, pracROC and pracfinance now register deals, jobs, work orders and invoices (branch `gap1/p1-02`, pending deploy). Remains: portal feeds (P1-03), other compliance apps and documents (P2-05, P2-08). Was (review §3, §6): no single cross-app engagement record joining client, scope, fees, jobs, documents and invoices, and no shared `engagement_id` / `job_id` |
| PracAudit | Closed 2026-11-04 (gap1 P1-05): the engagement is a checklist (any order, green, n / total, actionable rows; sign-off from any working status; issue and close only after the partner's sign-off; close needs the issued report), maker-checker kept; branch `gap1/p1-05`, pending deploy. Partly closed 2026-11-04 (gap1 P1-09): retention classes and PracHub legal holds built (dry run by default). Partly closed 2026-11-05 (gap1 P2-04): specialised programmes (statutory, tax, internal, secretarial, stock, bank branch, concurrent; versioned, with required evidence and CARO / 3CD reporting links), sampling (MUS / random / systematic / judgemental, size calculator, recorded seed, re-draw check), procedure evidence in PracVault with an evidence lock, review points log and quality review before sign-off and issue (maker-checker), report drafts from completed items through PracDraftDesk; branch `gap1/p2-04`, pending deploy. Remains: programme content and sampling factors unverified (OQ-P204-1); PracDraftDesk `pracaudit_*` templates and the `drafts` key (OQ-P204-2); no sample-result evaluation; no retention class for appointments, risk scores, knowledge base. Was: the engagement stage machine breaks Rule 3; retention and legal hold not built |
| PracHub (all apps) | Closed 2026-11-04 (gap1 P1-06): unified client correspondence is built in PracHub (templates with maker-checker, consent per party and channel, test mode, queue with retries, delivery status, timelines per party and engagement; contract 11); PracClientPortal, pracworkos, pracROC, pracfinance and PracGST send through it and hold no SMTP / Twilio code (`docs/gap-implementation-1/P1-06/check_no_direct_sending.py`); built on branch `gap1/p1-06`, pending deploy. Was (review §6): no unified e-mail, WhatsApp, SMS, templates, delivery logs or client correspondence across apps |
| PracHub (communications) | New 2026-11-04 (gap1 P1-06): no real e-mail / SMS / WhatsApp provider is configured (adapter has only `none` and a dev outbox; Sai chooses providers, DLT and WhatsApp Business registration); test mode is on; each caller's PracHub service key needs scope `messages:send` and the wrapper templates must be approved on live; plain-text only (the portal's HTML e-mail is not sent through PracHub); no MCP tool for messages; no "message client" screen in PracTax or in the pracworkos UI (API only); Party detail has no Correspondence tab yet |
| Praclead | New 2026-11-04 (gap1 P1-06): marketing campaigns to prospects keep their own HTTP provider accounts and suppression list (decision D-C10 in PracHub); not moved to PracHub communications |
| PracHub | New 2026-11-04 (gap1 P1-01): engagement owner and reviewer are PracAuth people, not PracHRMS staff (`employee_id` optional only, spec 09 Q14); pracworkos `office_catalog_services` and PracClientPortal's request catalogue are separate lists that should point at PracHub service codes |
| All PracAuth apps | New 2026-11-09 (E2E audit 1 J10, D-J10-01): the PracAuth tenant check runs only when `PRACAUTH_TENANT_ID` is set (`if settings.pracauth_tenant_id and ...` in about 30 apps; `pracauth_client.verify()` does not check the tenant). With it empty, a person of another PracAuth tenant holding `app:<key>:<level>` there gets in (seen on a throwaway pracROC: firm-B admin became admin of firm A). Live `.env.docker` files set it. Fixed for pracROC on branch `e2e1/j10` (startup refuses outside local environments). Rolled out 2026-11-20 on branch `prod1/pr-01` (prod1 PR-01): `_apptemplate` and 39 more apps refuse to start outside `APP_ENV=local|test` (Praclead / PracSupport `ENVIRONMENT`, pracworkos `PRACWORKOS_ENV`; the older apps only with PracAuth sign-in) when `PRACAUTH_TENANT_ID` is empty; praclegal already did. Live PracAcademy `.env.docker` has it empty: Sai sets it before the next deploy. Remains: a removed grant works until the token expires (PracAuth `ACCESS_TTL`, 10 min); a scoped introspection credential is proposed in PracAuth `ai-context/03` |
| PracVault | Closed on branch `e2e1/j10` 2026-11-09 (E2E audit 1 J10, D-J10-11, not merged): a PracAuth viewer was mapped to `staff` and could create clients, change and delete documents and create agent tokens; viewers are now read-only (403 `read_only`) |
| Praclead, PracHub, pracworkos, pracROC, pracfinance | Closed 2026-11-04 (gap1 P1-02): lead → engagement → job → invoice share `party_id`, `engagement_id` and `job_id` (contract 10 "Lifecycle": deal won drafts the engagement, Start work creates the job and the ROC work order, the billing item or close raises one billing request per engagement + service, pracfinance drafts the invoice with the engagement's fee; idempotent with visible failures; maker-checker on invoice approval); built on branch `gap1/p1-02`, pending deploy. Was (review §3): the journey was entered twice in each app |
| pracROC | New 2026-11-04 (gap1 P1-02): only the three event playbooks can be started from a PracHub engagement; annual filing (`AnnualFilingWorkspace`) has no playbook or engagement link, so an annual ROC service gets a pracworkos job but no pracROC record |
| pracworkos | Closed 2026-11-04 (gap1 P2-05): recurring services get one job per period (`engagement_jobs.period`; people add period jobs in pracworkos, each registered with PracHub and billed on its own); built on branch `gap1/p2-05`, pending deploy. Was: New 2026-11-04 (gap1 P1-02): Start work makes one job per engagement service; recurring services do not yet get one job per period (P2-05) |
| pracworkos, PracHub, pracfinance | Closed 2026-11-04 (gap1 P2-05): practice-wide job templates (versioned, linked to PracHub services), effort budgets with budget vs actual per item, job and engagement, weekly timesheets with maker-checker approval, capacity board, and work-to-billing (approved time and fixed-fee items into the pracfinance billing request at the engagement hourly rate); built on branch `gap1/p2-05`, pending deploy. Was (review §2): no standard practice-wide job templates, effort budgets, timesheets, capacity planning or work-to-billing integration |
| pracworkos, PracHRMS | Closed 2026-11-05 (gap1 P2-06): PracHRMS serves `GET /api/int/availability` exactly as contract 17 (scope `staff`; leave 8 h, half day 4 h, holidays once); pracworkos's own client read it in UAT. The board loads leave once the keys are set at deploy. Was (gap1 P2-05): PracHRMS served no leave or holiday feed, so the capacity board computed without leave and said so |
| PracHRMS | Partly closed 2026-11-05 (gap1 P2-06): review §2 "timesheets, employee training, performance reviews, workforce capacity and statutory labour-compliance management": timesheet view from pracworkos, training with CPE and maker-checker verification, performance reviews with maker-checker sign-off, capacity by team and skill, establishments, masked statutory IDs and a labour feed for PracLabour are built. Remains: labour returns and renewals (PracLabour, P3-02); skills register (capacity uses the designation); certifications register with expiry (TRN-04); hours never feed pay (decision D-P206-2) |
| PracHRMS | New 2026-11-05 (gap1 P2-06): employees without a PracAuth sign-in cannot be matched to pracworkos time (match is by `pracauth_user_id`); the availability feed uses 8 h days (contract 17), not each employee's shift hours (PracHRMS spec 09 OQ-P206-4) |
| pracworkos | New 2026-11-04 (gap1 P2-05): the older `office_timesheet_entries` (Office > Timesheets) and `office_time_entries` are separate from the job time store and their approve routes do not stop self-approval; merging them is a live data move (needs Sai) |
| Praclead | New 2026-11-04 (gap1 P1-02): converting a lead straight into a won stage (`from-lead`) stores the deal as open and hands nothing off (Praclead spec 07 OQ-14); `python -m app.sales.pipeline.bootstrap` fails on an empty database |
| pracfinance | New 2026-11-04 (gap1 P1-02): the GST rate on engagement draft invoices is a firm setting (default 18%, Notification 11/2017-CT(Rate), unverified); a professional must confirm it per service before approval |
| PracHub (all apps) | Partly closed 2026-11-04 (gap1 P1-08): permission-aware federated search is built (contract 15; PracHub `/search`, pracROC, PracGST, PracTax, PracVault, pracworkos, PracAudit, praclegal answer with the person's own token; no central index; query audit). Remains: other apps (PracHRMS, PracDraftDesk, pracfinance, PracSupport, Praclead, PracIPR, PracTDS, PracFEMA, PracLicenses) do not answer yet; no ranking across apps. Was (review §2, §6): no PracSearch across clients, documents, filings, tasks, notices and records respecting each app's permissions |
| PracTax, PracVault, PracAudit, pracROC | New 2026-11-04 (gap1 P1-08): no per-client or per-record access inside the firm (anyone with the app grant reads every client); search follows the same rule, so it shows them too. pracworkos's API accepts a raw PracAuth token only on `/api/search` (other routes and `/api/mcp` take its own session token) |
| PracVault | Partly closed 2026-11-04 (gap1 P0-08): agent tokens re-check the PracAuth grant per call (cached at most 60 s, fail closed); the audit log is hash-chained with a verify command; PostgreSQL + Alembic path and a tested move tool are ready. Remains: the live SQLite to PostgreSQL move (IDG-1-007) and encryption at rest (encrypted-disk runbook) are Sai's steps |
| PracSync | Partly closed 2026-11-04 (gap1 P0-08): identifiers masked in lists and audit events (unmasked reads audited); PracDevOps backs up the database and the `evidence` and `data` volumes; evidence on a named volume; no Go CRM call remains. Remains: encryption at rest (runbook, Sai); existing evidence must be copied out of the running container before the next deploy (runbook, Sai) |
| PracSync | New 2026-11-04 (gap1 P0-08): bank advice and payment-run outputs still show full account numbers (they feed the bank file); the Database Centre's backup status is not fed by PracDevOps |
| PracVault / PracSIVault | New 2026-11-04 (gap1 P0-08): the same client portal login can be held in both vaults and drift; ownership split proposed in `docs/gap-implementation-1/P0-08/CREDENTIAL-OWNERSHIP.md`, awaiting Sai |
| PracDevOps | New 2026-11-04 (gap1 P0-08): only PracVault and PracSync declare file/volume backups; other stacks' non-database data (pracROC MinIO, SQLite apps, upload volumes) is not backed up |
| PracDraftDesk | Closed 2026-11-04 (gap1 P2-07): e-signature and execution tracking (signatory status, e-sign adapter, signed copy to PracVault), stamp-duty reference and evidence lock, clause checks, lifecycle (terminate, renewal reminders), drafts requested by other apps; maker-checker hole (manager approving own draft) fixed. Gap review §2 item |
| PracDraftDesk | New 2026-11-04 (gap1 P2-07): no e-sign provider chosen (Q-07/Q-15); stamp-duty reference unverified until a professional signs it off (Q-17); caller service keys to issue at deploy; pracROC and PracLicenses have no button yet; praclegal and PracGST do not call the API |
| praclegal | Partly closed 2026-11-04 (gap1 P2-10): browser-local modules moved to server module documents with an "Import my browser data" action (fixture records no longer written); server maker-checker on drafting (author cannot approve, finalise needs another reviewer); unused Tauri packages removed (IDG-1-011 praclegal half). Remaining: module rules still run in the browser on whole-module documents (normalised tables to come); each user must run the import after deploy; tasks not yet pracworkos jobs (P1-02); no notice-register link until P1-04 |
| Praclead | Partly closed 2026-11-04 (gap1 P0-09): `integrations.*` and `reports.view` enforced server-side (re-run the RBAC seed on live). Closed 2026-11-04 (gap1 P1-09): retention rules for unconverted leads (24 months, erasable on request, holds, dry run by default). Was: permissions seeded but never enforced; no retention rules |
| PracAutoDex | Closed 2026-11-04 (gap1 P0-05): run records store `[secret:<ref>]`, never the value (migration 002 masks older rows); the `environment` scope is an allow-list; schedules are hidden ("not available yet", API 501); the Studio API also refuses non-loopback clients and foreign origins (IDG-1-004 follow-up) |
| PracAutoDex | New 2026-11-04 (gap1 P0-05): existing installs keep pre-P0-05 rows unmasked until migration 002 is run (`alembic stamp 001; alembic upgrade head`, after copying `studio.db`); tracebacks in those old `log_text` rows cannot be masked. Portal logins are kept here as well as in PracVault (IDG-2-007) |
| pracAuto | Partly closed 2026-11-04 (gap1 P0-05): the claimed password stays in the background (never in UI state); `textContent` replaces `innerHTML`; MCA fillers report `not_implemented` (never success) and PracVault is told `failed` + "Not implemented". Remains: the MCA fillers themselves are not built |
| pracAuto / PracVault | New 2026-11-04 (gap1 P0-05): PracVault's portal job queue has no "not done" status, so a not-implemented run is recorded as `failed` with a note |
| pracAgentLite | Partly closed 2026-11-04 (gap1 P0-06): the example config now defaults to the local model run for pracAI, not OpenRouter. Remains: the sensitive-work route (Q-04) needs Sai, and the agent framework keeps its own provider adapters (allowlisted in `check-ai-routing.py`). Never run |
| pracROC, pracfinance, PracSync | Closed 2026-11-04 (gap1 P0-06): direct model calls (OpenAI in pracROC and PracSync, Anthropic/OpenAI adapters in PracFinance AutoMate) replaced by pracAI task runs with a data class on every request; model keys, SDK and vendor hosts removed; "AI unavailable" fallback; `check-ai-routing.py` guards the repo. Live `.env` files may still hold old vendor keys: unused now, Sai revokes them |
| PracWebTools | Found 2026-11-04 (gap1 P0-06): the optional PDF "AI cleanup" (`pybackend/app/services/pdf_ai_cleanup.py`, `config.py` `ai_cleanup_*`) still calls OpenAI directly. Not in P0-06's app list; allowlisted as OPEN in `check-ai-routing.py` until it moves to pracAI `structured_json` |
| Compliance engine (all compliance apps) | Partly closed 2026-11-04 (gap1 P1-07): PracHub holds versioned, cited statutory rules (31 seeded), notified extensions with an impact report, client calendars and obligation links; PracGST, PracTax, PracTDS, PracFEMA and pracROC read due dates from it (local tables kept as fallback with a warning) and pracworkos re-dates linked jobs with a note; built on branch `gap1/p1-07`, pending deploy. Remains: no rule verified by a professional yet; apps keep their own applicability; PracLicenses, event-triggered forms, MGT-7A, 27Q/27EQ, state rules (PT, labour) not in the engine; no holiday calendar; no MCP tool or portal feed for the calendar |
| Compliance apps | Found 2026-11-04 (gap1 P1-07): duplicated or conflicting due dates: TDS dates kept in both PracTax and PracTDS; DPT-3 in pracROC's rule file is a year later than the PracHub seed (PracHub spec 09 Q20); PracTax ITR non-audit-business date wording conflicts (Q19); due-date extensions are also recorded locally in PracGST (`due-overrides`) and pracROC (`compliance-rules/extensions`) |
| PracGST | New 2026-11-04 (gap1 P0-07): three values look stale against later notifications (B2CL threshold, s.50(3) interest, CMP-08 late fee); flagged in spec/09 Q15-Q17, not changed |
| PracGST | Partly closed 2026-11-04 (gap1 P2-01): review §2 PracGST depth - registration, amendment, cancellation, reply to cancellation notice, revocation, LUT and appeals are checklist jobs with documents, cited time limits, pre-deposit and generated drafts (PracDraftDesk) and document copies (PracVault); notice hearings and reply drafts; GSTR-9 working with differences explained; books vs GSTR-1 / 3B / 2B checks with action notes; data checks with explanations; built on `gap1/p2-01`, pending deploy. Remains: every new time limit and the pre-deposit are unverified (rate set `GST-2026-11/2` not signed off); filed figures are typed in (no portal import); GSTR-9 tables 10-18 not compared; no e-invoice / e-way reconciliation; books are PracGST's registers, not pracfinance / PracSync (P1-05). Was (review §2): registration, amendment, cancellation, revocation, LUT, notices and appeals; GSTR-9/9C workflows; statutory validation and source-data reconciliation |
| PracDisputes (PracGST part) | Partly closed 2026-11-04 (gap1 P2-01): GST reply drafting (sent to PracDraftDesk), hearing history (every date in the PracHub register) and appeals (APL-01 / APL-05 jobs with limitation and pre-deposit) built in PracGST; the P1-04 row's "Remains: GST reply drafting, hearing history and appeals (P2-01)" is done. Remains: no GST letter template in PracDraftDesk yet; appeal orders and Tribunal stages are recorded, not tracked as hearings of the appeal job |
| PracGST / PracDraftDesk | Found 2026-11-04 (gap1 P2-01): PracGST now calls PracDraftDesk `POST /api/service/drafts`, but PracDraftDesk's library has no GST letter template (`gst_reply_letter`) and PracGST has no PracDraftDesk key yet; until both exist the send answers with that reason (PracGST spec/09 Q24) |
| Compliance engine (PracGST) | Found 2026-11-04 (gap1 P2-01): PracHub has no event rules for GST registration and appeal time limits (`GST-REG01`, `REG14`, `REG16`, `REG18`, `REG21`, `RFD11`, `APL01`); PracGST uses its cited local table with a warning (PracGST spec/09 Q25) |
| PracAuth | Partly closed 2026-11-04 (gap1 P0-09): named per-operator admin tokens, audited by name; the shared key stays on behind `ADMIN_SHARED_KEY_ENABLED` until Sai issues tokens, moves callers and switches it off. Was: single shared admin key |
| pracAgentLite | Partly closed 2026-11-04 (gap1 P0-09): example config defaults to pracAI's local model server; first smoke run done. Remaining: pracAI has no chat endpoint, a 64K-context model is needed, root `CLAUDE.md` exception row for the Node/Express WhatsApp bridge (IDG-1-011) proposed to Sai. Was: model route undecided, external default, never run |
| Compliance apps (IPR, TDS, FEMA, Licenses) | Partly closed 2026-11-04 (gap1 P0-09): `docs/security-and-privacy.md` written for all four. Closed 2026-11-04 (gap1 P1-09): retention rules with cited, unverified periods, PracHub legal holds, dry run by default (contract 13) |
| Compliance apps (IPR, TDS, FEMA, Licenses) | Partly closed 2026-11-04 (gap1 P1-03): portal feeds now require `X-Prac-Tenant`, `PORTAL_ENABLED`, `X-Prac-On-Behalf-Of` and a staff share switch per party. Remaining from P0-09: no field encryption (`party_snapshots.primary_ident` holds a full identifier); PracIPR risk signals filter by tenant only when `X-Prac-Tenant` is sent; MCP tools set no `min_level`; audit labels with personal data go to PracHub; no backup job of their own; tokens in browser `localStorage` |
| pracROC | Found by gap1 P0-09: PAN is still clear in `clients`, `entities`, `dsc_certificates`, `llp_partners`, `professionals` and the shareholder tables |
| pracROC | Partly closed 2026-11-04 (gap1 P2-03): transaction-driven flows built (eleven transaction types, one checklist job each, cross-record consistency checks blocking generation and filing, registers updated once from the transaction with history); branch `gap1/p2-03`, pending deploy. Remaining: statutory routes/notice/stamp notes unverified until a professional signs off; inter-ROC/inter-state office shift, buy-back, sweat equity, preference shares, FC-GPR not covered; the older PAS-3 workspace and Share Transfers page still write ledger rows without updating holdings; no MCP tool for transactions. Was (review §2): no transaction object, no cross-record checks, registers not updated from event filings |
| pracAgentLite | Found by gap1 P0-09: dependencies install only on Python 3.14 (markers); the agent refuses models under 64K context while pracAI's local model runs 8K/32K; the first one-shot can hit the gateway start deadline |
| PracClientPortal | Closed 2026-11-04 (gap1 P1-03): TDS, FEMA, IPR and Licenses feeds shown in the portal (Filings tabs, cards, calendar); client confirmations; central document-request tracking in PracVault (any app raises requests, notices back, cross-app staff view). Was (review §2): those four feeds not integrated, no confirmations, no central document requests |
| PracTDS, PracFEMA, PracIPR, PracLicenses | New 2026-11-04 (gap1 P1-03): none of them raises PracVault document requests from its own screens yet (service API ready); they send no events the portal turns into client notifications |
| Docs drift | Partly closed 2026-11-04 (gap1 P2-13, P2-07): Prac2FA docs say Vite; pracSphere docs no longer point at PracCA; pracIntern says 30 products and port 5901 and its catalogue matches the monorepo; PracLicenses host is `licenses.db2.in` everywhere; pracROC `docs/security/encryption.md` already matched the code (gap1 P0-09); PracDraftDesk `docs/architecture.md` rewritten to the built system (P2-07). PracHRMS `docs/design-screens/README.md` written (P2-06). Remains: none of the P2-13 list |
| Docs drift | Found by gap1 P2-13: `PracAuth/docs/governance/MAPPING.md` still lists PracWebTools as "no sign-in" (it signs in through PracAuth since gap1 P0-01); PracAuth was outside P2-13's apps, so it was not edited. pracSphere `/login` defaults to `app.pracsphere.com`, which has no live route (Sai to pick PracHub or PracAuth). pracIntern: older catalogue entries still hold hand-written figures (for example PracAuto on port 8000, `suiteStats`); each P3 app must be added to `apps.ts` when it merges |
| PracHub | Closed 2026-11-04 (gap1 P1-04): consolidated notifications (review §2): in-app bell and notification centre, per-user settings and a daily staff digest from notice register and engagement due dates; built on branch `gap1/p1-04`, pending deploy. The digest sends nothing until Sai sets `NOTIFY_SMTP_*` (or it moves onto the P1-06 message service, PracHub spec 09 Q19); system notifications (NTF-03) are not built |
| PracDisputes (PracHub, PracGST, PracTax, PracAudit) | Partly closed 2026-11-04 (gap1 P1-04): unified notices, hearings, demands and appeals (review §1) as a shared notice register in PracHub (contract 12); PracGST (new minimal notice intake), PracTax and PracAudit push their notices; legal handling stays in each app; built on `gap1/p1-04`, pending deploy (apps need a PracHub key with `notices:write`). Remains: GST reply drafting, hearing history and appeals (P2-01), income-tax depth (P2-02), praclegal court matters are linked by hand only, pracROC keeps no MCA notices (PracHub spec 09 Q17), no MCP `find_notices` tool (Q18) |
| pracworkos | New 2026-11-04 (gap1 P1-04): legal-area `legal_notices` are deliberately not sent to the firm's notice register (personal area, D-SEC-7); if office notices are ever recorded in pracworkos they need a separate, non-personal model |
| All apps (data governance) | Partly closed 2026-11-04 (gap1 P1-09): access reviews, consent register, retention with legal holds, data-subject deletion requests with maker-checker, lineage registry and contract monitoring built in PracHub (contract 13, migration `0004_p109`) and nine apps. Remains: every purge stays a dry run until Sai enables `GOVERNANCE_PURGE_ENABLED` per app; retention periods need professional sign-off; access-review removals are manual in PracAuth; consents are not yet read by a sender (P1-06); pracROC, PracGST, PracTax, pracfinance, pracworkos, praclegal, PracHRMS, PracDraftDesk, PracClientPortal and PracSync have no retention endpoint yet |
| PracSupport | Found 2026-11-04 (gap1 P1-09): closed tickets, their replies and notes, service requests, e-mail bodies and recordings cannot be deleted safely yet (tickets are referenced by number across many tables; replies are audit rows); only attachments of old closed tickets are purgeable |
| PracVault | Found 2026-11-04 (gap1 P1-09): no retention rule for portal logins of clients who have left |
| pracROC, PracAudit | Closed 2026-11-04 (gap1 P1-05): one DSC register, kept in pracROC (`/api/int/dsc-register`); PracAudit shows it read-only (writes 410) for its screen, calendar, portal feed, MCP tool and risk signal; branch `gap1/p1-05`, pending deploy. Remains (Sai): confirm the owner (it reverses the 2026-10-26 "DSC into PracAudit" line), run the export / dry-run import on live, drop PracAudit's legacy `dsc_*` tables later; PAN of copied rows is not carried over. Was (review §4): two DSC registers |
| pracROC, pracfinance | Closed 2026-11-04 (gap1 P1-05): no invoice is created outside pracfinance: pracROC's invoice writes answer 410, old invoices are read-only history, Billing Requests raises pracfinance billing requests at any time. Remains: work orders without a PracHub engagement cannot be billed from pracROC (spec 07 question); legacy invoice screens and tables to retire later. Was (review §4): pracROC billing vs pracfinance billing |
| PracSupport, pracworkos | Closed 2026-11-04 (gap1 P1-05): ticket <-> job link (contract "Support ticket <-> job link"), each app keeps its own lifecycle. New: pracworkos's generated Service Tickets module duplicates PracSupport's ticket lifecycle; retiring it (module and data) needs Sai. Agents link by pasting a job id (no picker); pracworkos shows the ticket status as last pushed. Was (review §4): tickets and jobs not linked |
| PracGST, pracfinance, PracSync | Partly closed 2026-11-04 (gap1 P1-05): ownership written down (contract "GST and books of record": PracGST owns statutory returns, books apps supply data). Remains: pracfinance AutoMate GST (GSTR-1, 2B, 3B, ITC) and PracSync GSTR-1/3B/JSON routes are marked for removal with a plan, not removed; PracGST does not yet read books data by the books setting (P2-01). Was (review §4): PracGST vs Finance GST vs Sync GST |
| PracHub, pracfinance, PracSync | Closed 2026-11-04 (gap1 P1-05): books of record per party in PracHub (`books_system`); pracfinance refuses ledger posting for a Tally company, PracSync refuses Tally write-back for a pracfinance company, each with the reason. Remains: no push when the setting changes (apps re-read on link or refresh); no party picker for linking in pracfinance or a PracSync screen (API only); pracfinance AutoMate's Tally two-way sync is not gated yet; a merged party's own setting is not moved. Was (review §4): which system is authoritative per company undefined |
| PracAudit, PracIPR | Closed 2026-11-04 (gap1 P1-05, IDG-1-009): no IP route, screen or feed in PracAudit (tested); contracts list PracIPR as the IP owner. Remains (Sai): PracIPR import on live, then drop PracAudit's nine retired IP tables. Was: IP had two homes |
| Praclead | Found 2026-11-04 (gap1 P1-09): some tables keep the lead link as set-null on delete (website submissions, sync records), so they keep their own copy of the person's details after a lead is purged |
| All apps (fresher journeys) | New 2026-11-04 (gap1 P2-12): fresher end-to-end runs scored (`docs/gap-implementation-1/P2-12/`): capital increase, GST reconciliation, ITR. Fixed in the batch: PracHub New engagement from a client's page (422), pracROC allotment guidance (rights offer, consideration, certificates), PracGST 2B notes (s.16(4), s.17(5), Rule 37), PracTax e-verify-by date and refund pre-validation note. Open rows below |
| PracHub, pracROC | New 2026-11-04 (gap1 P2-12, D-J1-1): a capital-increase service started from PracHub raises a bare `INCREASE_AUTHORISED_CAPITAL` work order; the P2-03 "New transaction" for the same increase is then refused (409 "already has an open increase"), so the engagement path loses the transaction page (cross-record checks, one register update) and the rights allotment runs as a separate transaction with no engagement link; the engagement bills when the increase work order closes, before the allotment. Needs "start the transaction from the engagement work order" (or attach one) |
| PracHub, PracGST, PracTax | New 2026-11-04 (gap1 P2-12, D-J2-1 / D-J3-1): Start work creates only a pracworkos job for services owned by PracGST or PracTax; nothing is created or linked in the app, finished returns / reconciliations never report back and never raise the billing request (PracHub spec 09 Q22, PracGST Q27, PracTax Q-P212-1) |
| PracGST | New 2026-11-04 (gap1 P2-12, D-J2-3 / D-J2-4): a month's 2B reconciliation and its mismatch decisions have no reviewer sign-off (only the return approval, locked while the rate set is unverified), and there is no way to send the mismatch list to the client for confirmation (spec/09 Q28, Q29) |
| PracTax, PracVault | New 2026-11-04 (gap1 P2-12, D-J3-2 / D-J3-3 / D-J3-6): documents cannot be requested from PracTax (a PracVault request is raised by hand, not tied to the return); no client approval of the computation before filing (a PracVault confirm item approves text only, nothing checks it); 234B/234C are not carried into the return (spec/08 Q-P212-2 to Q-P212-4) |
| pracROC | New 2026-11-04 (gap1 P2-12): no check that a rights allotment is dated after the offer closes, nor that money was received before allotment (guidance only); the company workspace overview of a `PRIVATE_LIMITED` entity calls `company-profile`, which answers 400 for that type |
| PracNGO (new) | Closed 2026-11-04 (gap1 P3-01): review §1 "PracNGO" built as a new app (trusts, societies, Section 8 companies; 12AB/80G/FCRA/CSR-1 registrations with renewal dates; donor register and Form 10BD export; FCRA separation; grants, CSR and maker-checker utilisation certificates; annual compliance checklist; portal feed; NGO rules in the P1-07 engine). Branch `gap1/p3-01`, pending deploy; Cloudflare route, first admin grant, service keys and `PII_KEY` are Sai's |
| PracNGO | New 2026-11-04 (gap1 P3-01): every NGO date and window is unverified (Income-tax Act 2025 mapping, 12AB validity for small trusts, FCRA renewal wording, state society filing dates, 10BD utility columns: PracNGO spec 09 Q-01 to Q-05); no PracVault upload or document request from PracNGO (ids only); checklists are not pracworkos jobs and register no engagement links yet; PracHub `FACT_KEYS` lacks `fcra_registered`, `ngo_accumulates_income`, `ngo_form_9a_option`, so the party calendar shows those rules as "needs input" |
| PracLicenses (contract text) | Found 2026-11-04 (gap1 P3-01): `PLATFORM-CONTRACTS.md` lists "society, trust" under PracLicenses but its code has no society or trust registration type; PracNGO now holds trust deed and society registrations |
| PracHub | Closed 2026-11-04 (gap1 P2-08): bulk imports (review §2) of parties, contacts, services and engagements: CSV/XLSX template, upload (idempotent by file hash), column mapping, dry run through the normal create rules with each row's problems explained, identifier, in-file and fuzzy-name duplicate detection, commit (needs a dry run), undo of a whole batch (keeps records changed or used since), formula-safe report; audited; built on branch `gap1/p2-08` (migration `0008_p208_imports`), pending deploy |
| PracHub (all apps) | Partly closed 2026-11-04 (gap1 P2-08): global client intelligence and consolidated engagement visibility (review §2): client 360 page reads PracVault documents, pracworkos open jobs and pracfinance invoices and outstanding live with the person's own token (new contract "Party 360 feed (gap1 P2-08)"; no central copy; apps without a grant never asked; notices of apps the person cannot open hidden), plus PracHub's engagements, due dates, notices and correspondence; practice dashboard (status, overdue, unbilled, notices due, by owner); every export formula-safe. Remains: PracGST, PracTax, pracROC, PracAudit, praclegal, PracHRMS offer no feed yet (PracHub spec 09 Q-P208-3); pending deploy |
| PracHub | New 2026-11-04 (gap1 P2-08): the notice register page shows notices owned by other apps to every PracHub viewer, while the client 360 page hides them without that app's grant (spec 09 Q-P208-2); import batches keep uploaded client rows with no retention class under contract 13 yet (Q-P208-1) |
| PracTrade (new) | Closed 2026-11-04 (gap1 P3-03): review §1 "PracTrade" (import / export documentation, DGFT services, IEC updates, customs-related compliance, export incentives, AA / EPCG obligations) built as a new app from `_apptemplate` with the onboarding steps done except Sai's (Cloudflare route, live admin grant); branch `gap1/p3-03`, pending deploy. Was: no app for foreign-trade work |
| PracTrade | New 2026-11-04 (gap1 P3-03): the `TRADE-*` rules and the EO defaults (EPCG 6x / 72 / 48 months / 50%, AA 18 months, RoDTEP one year, supplementary drawback three months) are unverified (paragraph numbers in FTP / HBP 2023 to confirm); no portal feeds, retention endpoint, federated search, notice-register push or due-date alerts; evidence is a PracVault id typed by hand; live steps for Sai: first admin grant, PracHub service key scopes, Cloudflare route `trade.db2.in` -> 5792, PracHub migration `0008_p303_trade_rules` |
| PracFEMA | Found 2026-11-04 (gap1 P3-03): no export-realisation register (EDPMS / IDPMS, e-BRC follow-up) although realisation belongs to PracFEMA; PracTrade calls a proposed `GET /api/int/export-realisation` (PracTrade `spec/06-INTEGRATIONS.md`) and shows "Not connected" until PracFEMA builds it |
| PracLicenses / PracTrade | Found 2026-11-04 (gap1 P3-03): IEC annual update kept twice: PracLicenses licence type `iec` has an "IEC annual update" obligation (`services/licrules.py`) and PracTrade has the update checklist and the engine rule `TRADE-IEC-UPDATE`; Sai to decide whether PracLicenses drops its obligation (PracTrade spec 09 Q-04) |
| PracGST | Found 2026-11-04 (gap1 P3-03): no LUT register (only the invoice flag `zero_rated_lut`) and no service API for refund claims, so PracTrade keeps the LUT ARN as text and links refunds by id |
| Compliance engine (PracHub) | Changed 2026-11-04 (gap1 P3-03): the `event` due basis took days only ("18 months from issue" could not be written); it now also takes calendar `months` (backward compatible), and `seed()` loads further `compliance_seed_*.json` files |
| PracLabour (new) | Closed 2026-11-05 (gap1 P3-02): review §1 "PracLabour" (EPF, ESIC, labour returns, minimum wages, gratuity, bonus, contract labour, statutory registers, inspections and notices) built as a separate app connected to PracHRMS (contract 22) and PracLicenses (links), with the onboarding steps done except Sai's (Cloudflare route, live admin grant); branch `gap1/p3-02`, pending deploy. Was: no labour-compliance app |
| PracLabour | New 2026-11-05 (gap1 P3-02): every EPF / ESI parameter, the `LAB-*` rules, bonus and gratuity parameters and the shipped central-sphere minimum wages are unverified, and the effect of the four labour codes (in force from 21-11-2025, as read) on each is open (PracLabour spec 09 Q-01, Q-02); no state minimum-wage rates shipped (Q-03); no portal feeds, federated search or due-date alerts; ESIC data is CSV with the template columns; PT / LWF not covered; live steps for Sai: first admin grant, PracHub key scopes, PracHRMS key (`staff|labour`), `PII_KEY`, Cloudflare route `labour.db2.in` -> 5870, PracHub migration `0013_p302_labour_rules` |
| PracAudit / PracLabour | Found 2026-11-05 (gap1 P3-02): labour notices kept in two apps: PracAudit takes EPFO / ESIC / Labour Dept notices (authority `labour`) and PracLabour keeps labour inspections and notices per establishment; both push to the PracHub register. Sai to decide whether PracAudit stops taking labour notices (PracLabour spec 09 Q-05) |
| PracLicenses / PracLabour | Found 2026-11-05 (gap1 P3-02): PracLicenses licence type `clra_licence` carries the obligation "Annual return under the CLRA rules" (15 February, `services/licrules.py`), which is the principal employer's Form XXV kept in PracLabour (rule `LAB-CLRA-XXV`), not the licence holder's return (the contractor files Form XXIV half-yearly); Sai to decide whether PracLicenses drops or corrects it (PracLabour spec 09 Q-06) |
| PracHRMS / PracLabour | Found 2026-11-05 (gap1 P3-02): the contract 22 labour feed sends no skill category, so minimum-wage checks on the firm's own establishments say "needs input"; a category field in the feed needs a PracHRMS change (PracLabour spec 09 Q-04) |
| PracIBC (new) | Closed 2026-11-05 (gap1 P3-04): review §1 "PracIBC" (insolvency engagements, CIRP, creditors, claims, resolution plans, liquidation, statutory timelines): built, Pass A 16/16, pending deploy. Fast track, PPIRP, CIIRP, group insolvency, individuals and personal guarantors are out of scope (spec 05) |
| PracIBC | New 2026-11-05 (gap1 P3-04): the `IBC-*` rules, voting thresholds and s.53 mapping are unverified; the law changed in 2026 (Act 6 of 2026, Liquidation Fourth Amendment, CIRP amendments to 30-10-2026) and an IBBI discussion paper of 02-07-2026 may change more; which sections of the Act are in force is from a secondary source and IBBI lists no consolidated Code after 2021. Readings for a professional: related parties out of the denominator, liquidator's fee not taken from class (a) (spec 09 Q-01, Q-03, Q-04) |
| PracIBC / PracDraftDesk | Found 2026-11-05 (gap1 P3-04): PracDraftDesk has no CoC notice or minutes template, so `POST /api/service/drafts` answers `unknown_template` until the firm adds `ibc_coc_notice` and `ibc_coc_minutes`; staff can paste a draft id meanwhile |
| PracIBC / praclegal | Found 2026-11-05 (gap1 P3-04): praclegal has no service read and no confirmed deep link by matter id, so PracIBC keeps the matter id and links to the matters list; hearings and orders are not shown in PracIBC |
| PracIBC | Not adopted 2026-11-05 (gap1 P3-04): contracts 5 portal feeds, 11 messages, 12 notice register, 16 Party 360; who the client is in a CIRP needs a decision (spec 09 Q-05). No due-date alerts (Q-06) |
| PracSEBI (new) | Closed 2026-11-05 (gap1 P3-05): review §1 "PracSEBI" (regulated-entity filings, registers, investor obligations) built as a separate app on request; demand was not separately confirmed. Pass B pending deploy. |
| PracSEBI | New 2026-11-05 (gap1 P3-05): every LODR, PIT, SAST and SCORES value and all 19 `SEBI-*` rules are unverified, and the SEBI gazette and master-circular texts were not retrieved (MSEI calendar and secondary summaries only); Schedule XII bands and Reg 19(1) differ between sources. A professional must verify them (PracHub Compliance > Rules; PracSEBI spec 09 Q-02 to Q-05, Q-11, Q-12). |
| PracSEBI | New 2026-11-05 (gap1 P3-05): PIT Reg 3(5) says the SDD is maintained internally by the company; whether a firm-hosted SDD can be the client's own must be agreed with each client before real use (spec 09 Q-01). |
| PracSEBI | New 2026-11-05 (gap1 P3-05): SME-listed and debt-listed entities (LODR Chapter V, HVDLE) and intermediaries other than investment advisers and research analysts get a profile and a generic checklist only; due-date alerts, client portal feeds (contract 5), federated search (contract 15) and the `sebi_*` facts on the PracHub party profile are not built (spec 09 Q-06 to Q-08, Q-14, Q-15). |
| PracHub / PracSEBI | Found 2026-11-05 (gap1 P3-05): the compliance engine has no working-day basis, so rules counted in working or trading days carry an early calendar date, not the exact last day (spec 09 Q-10). |
| PracROC / PracSEBI | Found 2026-11-05 (gap1 P3-05): no pracROC API gives directors, so board members for the composition check are typed into PracSEBI with a link id; a read-only feed would remove the double entry (spec 09 Q-13). |
| _apptemplate / all apps from it | Found 2026-11-05 (gap1 P3-05): `frontend/src/auth.tsx` clears the session on any failed `/auth/me`, so a page navigation during start-up signs the user out. Fixed in PracSEBI only; `_apptemplate`, PracLabour, PracTrade and PracNGO carry the same line (other apps not checked). |
