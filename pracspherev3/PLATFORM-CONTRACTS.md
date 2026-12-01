# PracSphere v3 platform contracts and shared decisions (2026-10-26, corrected 2026-10-28; contract 10 added 2026-11-04, gap1 P1-01; contracts 11-22 added 2026-11-04, gap1 P1-06, P1-04, P1-09, P1-07, P1-08; ownership contracts 18-21 added 2026-11-04, gap1 P1-05; contract 22 added 2026-11-04, gap1 P2-06; PracLabour adopts 12, 13, 14, 22 on 2026-11-05, gap1 P3-02; PracSEBI adopts 13, 14 on 2026-11-05, gap1 P3-05)

Shared source of truth for every PracSphere app. Written for PracHub, PracDraftDesk, PracClientPortal, PracHRMS and
PracAudit; since 2026-10-27 the older apps are being brought onto the same contracts one by one (status table at
the end). Do not deviate; if something is undecided, record it in that app's `spec/09-OPEN-QUESTIONS.md`.

**PracFinance (`pracfinance`) is retired (Sai, 2026-11-16)**; its code is in `legacy/pracfinance` (see its `RETIRED.md`). Every
contract below that names PracFinance or pracfinance (10, 19, 21, 23, 26, 29 and the status rows) is **dormant**: kept for the record,
not served. The apps on the other side keep their PracFinance settings empty (for example PracExpenses' `FINANCE_URL`: payments are
recorded in PracExpenses with Pay).

## Apps

| Folder | Product | PracAuth app_key | Purpose | Proposed URL (confirm) |
|---|---|---|---|---|
| `PracHub` | PracHub | `prachub` | Signed-in home: landing page, app catalogue, entitlements, unified activity log, tenant admin, **party master**, **engagement master and service catalogue** (contract 10) | `app.pracsphere.com` (alias `hub.db2.in`) |
| `PracDraftDesk` | PracDraftDesk | `pracdraftdesk` | Non-litigation drafting: deeds, agreements, POAs, wills, resolutions, letters; template engine | `draft.db2.in` |
| `PracLicenses` | PracLicenses | `praclicenses` | Registrations and licences (firm registration, Shops and Establishments, trade licence, FSSAI, Udyam, IEC, PT, society, trust): register, renewals, jobs from playbooks | `licenses.db2.in` |
| `PracClientPortal` | PracClientPortal | `pracclientportal` | Client-facing portal aggregating other apps for a party | `portal.db2.in` |
| `PracHRMS` | PracHRMS | `prachrms` | Employees (staff master), attendance, leave, payroll, training, kiosk, visitors | `hr.db2.in` |
| `PracAudit` | PracAudit | `pracaudit` | Audit engagements, risk, notices, knowledge base; shows PracROC's DSC register read-only (gap1 P1-05) | `audit.db2.in` |
| `PracIPR` | PracIPR | `pracipr` | Trademarks, patents, designs, copyrights: IP matters, deadlines, oppositions (owner of IP since 2026-11-02; gap1 P1-05) | `ipr.db2.in` |
| `PracTrade` | PracTrade | `practrade` | Import / export: IEC and annual update, shipments and documents, export incentives, AA / EPCG export obligation (gap1 P3-03) | `trade.db2.in` |
| `PracLabour` | PracLabour | `praclabour` | EPF, ESIC and labour law for client establishments and the firm's own: roster and wage imports or the PracHRMS labour feed, ECR / ESIC files, minimum wages, bonus, gratuity, CLRA registers, inspections, returns calendar (gap1 P3-02) | `labour.db2.in` |
| `PracIBC` | PracIBC | `pracibc` | Insolvency engagements under the IBC 2016: CIRP, liquidation and voluntary liquidation timelines, claims, CoC voting shares and meetings, plans, estate and the s.53 distribution, filing checklists; NCLT litigation stays in praclegal (gap1 P3-04) | `ibc.db2.in` |
| `PracSEBI` | PracSEBI | `pracsebi` | SEBI-regulated entities: LODR calendar and filing checklists, RPT approvals, insider list and append-only structured digital database, trading windows, PIT and SAST disclosures, investor grievances, board and committee composition checks (gap1 P3-05) | `sebi.db2.in` |
| `PracFrontDesk` | PracFrontDesk | `pracfrontdesk` | Front desk: one queue, leads, engagement intake checklists (PracVault requests), acting for the client, conversations, money counter with approve / send back (2026-11-06) | `frontdesk.db2.in` |
| `PracPayroll` | PracPayroll | `pracpayroll` | Payroll built for Zoho Payroll parity: salary structures, monthly pay-run checklist with maker-checker, EPF (Rs 25,000 ceiling), ESI, PT, new-regime TDS; PracHRMS stays the staff master (2026-11-11) | `payroll.db2.in` |
| `PracBridge` | PracBridge | `pracbridge` | Universal desktop integration agent: Tauri tray app on client/staff PCs syncs Tally (Busy, Marg later) to PracSphere; pairing, sync jobs, synced data, maker-checker outbox of writes back to Tally (2026-11-15) | `bridge.db2.in` |
| `PracFinancials` | PracFinancials | `pracfinancials` | Schedule III financial statements for client companies: company profile, FY working files, trial balance import and mapping, adjustment entries, balance sheet, P&L, cash flow, notes, ratios, tax and deferred tax; append-only versions with finalise, compare and Excel export (CalcGuru model, 2026-11-16) | `financials.db2.in` |
| `PracCMA` | PracCMA | `praccma` | CMA data and CMA reports for bank working-capital and term-loan proposals: company details, actual-year operating statement and balance sheet, loan / depreciation schedules and targets, projected years, Forms II-VI, MPBF (Tandon II and Nayak), ratios, DSCR; live-formula Excel, CMA PDF and BS & PL PDF in the bank format (cmadataonline.com model, 2026-11-16); project report (business plan for the bank: questionnaire, 14 sections, Financial plan from the CMA results, AI drafts through pracAI, Word / PDF; Finline model, 2026-11-16) | `cma.db2.in` |
| `PracAcademy` | PracAcademy | `pracacademy` | The firm's knowledge base and training (Odoo Knowledge + eLearning model, 2026-11-16): nested articles in Workspace / Shared / Private with sharing, favourites, templates, version history, trash and search; courses with sections, contents (article, video, document, image, Knowledge article, quiz), quizzes with points, enrolment, checklist progress, leaderboard and certificates | `academy.db2.in` |
| `PracExpenses` | PracExpenses | `pracexpenses` | Employee expenses (Odoo Expenses model, 2026-11-16): categories with mileage cost, included GST, ledger and limit; employees and approvers; receipts (SHA-256 on the server, duplicates flagged); draft, submit, approve (maker-checker, reason for policy flags), refuse, reset, split; company-card expenses paid on approval; approved employee-paid claims sent to PracFinance for payment (contract 29); analysis. The same features also live inside `pracfinance` as its PracExpenses app (posting straight to its ledger) | `expenses.db2.in` |

Sai's decision (2026-10-26): notices and the knowledge base go into PracAudit (tax notices overlap PracGST/PracTax; the
knowledge base could sit in PracHub/PracSupport: recorded in the open-questions files). **Changed since:** IP/trademarks
moved to **PracIPR** (Sai, 2026-11-02; IDG-1-009 closed by gap1 P1-05: no IP route, screen or feed left in PracAudit), and the
DSC register is kept in **PracROC** (gap1 P1-05 decision D1, Sai to confirm; contract "DSC register (P1-05)" below).

## Ports (from `PORTS.md` blocks)

| App | Docker web | Vite dev | API | DB |
|---|---|---|---|---|
| PracHub (slot 9) | 5930 | 5931 | 8930 | 6931 |
| PracAudit (slot 7) | 5732 | 5731 | 8730 | 6731 |
| PracHRMS (slot 8) | 5840 | 5841 | 8840 | 6831 |
| PracClientPortal (slot 8) | 5850 | 5851 | 8850 | 6841 |
| PracDraftDesk (slot 8) | 5860 | 5861 | 8860 | 6851 |
| PracTrade (slot 7) | 5792 | 5791 | 8790 | 6791 |
| PracLabour (slot 8) | 5870 | 5871 | 8870 | 6861 |
| PracIBC (slot 8) | 5880 | 5881 | 8880 | 6871 |
| PracSEBI (slot 8) | 5890 | 5891 | 8890 | 6881 |
| PracFrontDesk (slot 9) | 5952 | 5951 | 8950 | 6951 |
| PracBridge (slot 4) | 5452 | 5451 | 8450 | 6451 |
| PracFinancials (slot 4) | 5462 | 5461 | 8460 | 6461 |
| PracCMA (slot 4) | 5472 | 5471 | 8470 | 6471 |
| PracAcademy (slot 5) | 5552 | 5551 | 8550 | 6551 |
| PracExpenses (slot 4) | 5482 | 5481 | 8480 | 6481 |

All bound to 127.0.0.1. Vite dev uses `strictPort` and proxies `/api` to the API port.

## Stack (HARD RULES, see repo-root CLAUDE.md)

- Backend: Python 3.13, FastAPI, SQLAlchemy 2 (sync, `Mapped[]` style), Pydantic v2, **Alembic from day one**,
  PostgreSQL 16 (SQLite only in tests), pytest. Own backend, own database per app. No Go, no Node backend.
- Frontend: Vite + React 19 + TypeScript + react-router + Ant Design 6 + TanStack Query + React Hook Form + Zod.
  (UI kit matches praclegal and the retired PracCA so legacy screens port over; log as a decision.)
- Containers: `docker-compose.yml` with postgres, migrate, api, web; secrets in git-ignored `.env.docker`
  (template `docker.env.example`).
- Primary keys: UUID (v4). Timestamps: timezone-aware UTC (`timestamptz`), serialised ISO-8601 with `Z`.
- Money: `NUMERIC(18,2)` INR. Financial year April-March, written `2026-27`.
- Indian identifier formats validated server-side: PAN `AAAAA9999A`, GSTIN (15), TAN `AAAA99999A`, CIN (21),
  LLPIN `AAA-9999`, DIN/DPIN (8 digits), Aadhaar stored masked only (last 4) unless a spec says otherwise.

## Authentication and access

- PracAuth only (no local login mode in new apps). Hosted sign-in at `https://auth.db2.in`; MFA through Prac2FA.
- Access = PracAuth grant `app:<app_key>:<level>`, levels `admin | manager | member | viewer` (PracAuth spec 09).
  No grant = 403 `app_access_denied`. Users are linked just in time by `pracauth_user_id`.
- PracClientPortal: client users live in a **separate PracAuth tenant** (proposed slug `pracsphere-clients`);
  each client user is linked to one or more `party_id`s with a portal role (`owner | member | viewer`).
- Service-to-service calls: open question for PracAuth (client-credentials tokens). Interim: per-caller service key
  in header `X-Prac-Service-Key`, stored hashed, scoped to named endpoints. Record in open questions. Details as built: "Service keys" below.

## Cross-app contracts (owned by PracHub; every app spec must reference them)

1. **Party master** (PracHub). One record per legal person: individual (resident/NRI/foreign), HUF, sole
   proprietorship, partnership firm (registered/unregistered), LLP, company (private, public, OPC, Section 8, Nidhi,
   producer, foreign), trust, society, co-operative society, AOP/BOI, government body / local authority.
   Identifiers by type (PAN, GSTIN, TAN, CIN, LLPIN, DIN/DPIN, registration numbers). Relationships between parties
   (director_of, partner_in, designated_partner_of, trustee_of, karta_of, member_of_huf, proprietor_of,
   authorised_signatory_of, shareholder_of, group/family). Roles per tenant (client, vendor, counterparty, opposite
   party, contact, employee-link). "Client" is a role, not a type. Other apps store `party_id` plus a cached
   display snapshot (name, type, primary identifier) and never create parties locally; they create through the
   Hub API. Hub emits `party.created|updated|merged` events; on merge, apps re-point `metadata.merged_id` to
   `metadata.survivor_id` (the event's `party_id` is the survivor). Hub webhooks `POST <app>/api/events/party`
   with the app's own key in `X-Prac-Service-Key` (the app accepts it with scope `events`). Exception:
   PracClientPortal subscribes at `/api/events/inbound`, because it receives other apps' events for client
   notifications as well as `party.*`. When the survivor is already linked to another local record, an app keeps both
   records, unlinks the merged one and audits the conflict; it never merges business records automatically.
   Repeat deliveries must be harmless.
2. **Activity events**. Every app writes its own local audit table in the same transaction as the change (as
   PracVault does) and also an `outbox` row; a background sender POSTs to Hub `POST /api/events/ingest` with
   retry. Event fields: `event_id` (uuid), `occurred_at`, `app_key`, `tenant_id`, `actor {user_id, name, kind:
   staff|client|system}`, `action` (`entity.verb`), `entity {type, id, label}`, `party_id` (optional), `summary`,
   `ip`, `metadata` (json). Hub's feed is for search and display; PracAuth's hash-chained log stays the security
   audit source of truth. The sender uses a PracHub service key with scope `events:write`; Hub rejects events
   whose `app_key` differs from the key's app. The batch body is `{"events": [...]}` (1 to 500).
3. **App manifest**. Every app serves `GET /api/manifest` (public): `manifest_version` (1, required), `app_key`,
   `name`, `description`, `icon`,
   `web_url`, `api_url`, `health_url`, `version`, `levels`, `nav` entries, `portal_feeds` it offers, and
   optionally `mcp` (contract 9). Hub
   registers apps from manifests and polls `/api/health` for status.
4. **Entitlements**. Hub stores tenant subscriptions (app, plan, seats, valid_from/to, trial) and **writes the
   PracAuth grants**; it never duplicates access checks. An app trusts the PracAuth grant only.
5. **Client portal feeds**. Apps that show data to clients expose read endpoints under `/api/portal/...` scoped by
   `party_id`, called only by the PracClientPortal backend with a service credential. Writes from clients (upload,
   ticket, payment) go through PracClientPortal to the owning app's API. Path
   `GET <app>/api/portal/parties/{party_id}/{feed}`; headers `X-Prac-Service-Key` (scope `portal`), `X-Prac-Tenant`
   (must be this firm), `X-Prac-On-Behalf-Of` (the client's PracAuth user id, for audit); response
   `{items: [...], next_cursor, generated_at}`, each item with `id`, `party_id`, `title`, `status`, `dates {}`,
   `links {}`. Only records a staff member marked client-visible, never staff notes. Feeds are off unless the app's
   `PORTAL_ENABLED` is set. A request without `X-Prac-Tenant` is refused (400 `tenant_required`), never answered for every tenant (gap1
   P1-03). Document requests to clients, from any app, are kept centrally in PracVault (`/api/service/.../document-requests`,
   scope `requests`; items are a file or a client confirmation; the requesting app gets a notice when the client answers). Feed names per app: PracClientPortal `spec/06-INTEGRATIONS.md` section 4.
6. **Documents**. Final client documents (signed deeds, audit reports, certificates, notices) are stored in PracVault through
   its API and referenced by `vault_document_id`. Apps file them with `POST /api/service/parties/{party_id}/documents`
   on PracVault (multipart, `Idempotency-Key` required), using their own service key with scope `documents` and
   `X-Prac-Tenant`. PracVault records the caller as `source_app`; an app may add versions to and read back only the
   documents it filed. The party must already be linked to a PracVault client (`no_client` 404 otherwise).
   `client_visible=true` shares it on the portal. Full reference: PracVault `docs/api-reference.md`. PracDraftDesk
   files approved drafts this way (`POST /api/drafts/{id}/file-to-vault`), PracAudit the signed copy of a deliverable
   (`POST /api/deliverables/{id}/document`). PracHRMS payslips stay in PracHRMS: they are private to the employee and
   payroll admins, and PracVault is the client document store. Do not build a second document store.
7. **Staff master**. PracHRMS owns employees. Other apps reference `employee_id` (and PracAuth user id) and never
   keep their own staff lists. PracHRMS serves its staff API to service keys with scope `staff`.
8. **Government-portal logins and the portal job queue** (decision D-25, `PracVault/docs/portal-jobs.md`). Owned by
   PracVault. pracAuto and PracAutoDex authenticate with per-person agent tokens (`X-Prac-Agent-Token: pva_...`,
   stored hashed, at most 30 days, revocable) that reach only `PracVault /api/agent/*`.
   **Two separate vaults (Sai, 2026-11-02), not to be merged:**
   - **PracVault = the PracSphere vault**: portal logins and the portal job queue for the PracSphere business apps,
     pracAuto and PracAutoDex (this contract).
   - **PracSIVault = the pracSI vault** (`pracSI/PracSIVault`): credentials, personal data and office secrets
     for PracAgent and the pracSI apps (pracBrowser, pracAgentChromeEX, pracMDOCR), used through single-use leases
     (`pracSI/SUITE-CONTRACTS.md` s4).
   The two do not read, sync or copy each other's secrets. No other app stores portal passwords.
9. **MCP tools for AI agents** (2026-11-02; detail in `pracSI/pracMCP/docs/mcp-contract.md`). An app that offers
   work to AI agents serves `POST /api/mcp` (MCP Streamable HTTP, stateless, JSON responses) and adds
   `"mcp": {"url": "/api/mcp", "transport": "streamable-http"}` to its manifest. Auth is the person's PracAuth token,
   checked as for the web app (no service keys). Each tool declares `annotations.readOnlyHint`, for writes
   `destructiveHint: false`, and `_meta` `pracsphere/data_class` and `pracsphere/min_level`. Business logic stays in
   the app's services; human steps (captcha, OTP, DSC, submit, payment) are never tools. Agents reach the tools
   through **pracMCP** (`pracSI/pracMCP`), which filters by data class and writes and logs every call. Use the SDK
   `pracSI/pracMCP/sdk/prac_mcp` (vendor it into `app/vendor/prac_mcp/`). Built 2026-11-02 (all read-only except pracROC `act`): pracROC (4 curated
   tools plus its operational connector engine: capabilities, read, act, receipts), pracworkos, pracBrowser,
   PracGST, PracTax, PracVault (metadata only), pracfinance, PracHub, PracDraftDesk, PracHRMS (no pay or personal
   data), PracAudit, PracIPR, PracTDS, PracFEMA, PracLicenses, PracSupport, Praclead, praclegal, PracSync, PracDevOps
   (status only, manager+); added 2026-11-03 (read-only): PracClientPortal (staff side only, client tokens refused), pracAI,
   pracMDOCR, pracAiSync, pracAgentChromeEX. Not given tools: PracAuth, Prac2FA, PracWebTools, pracAuto,
   PracAutoDex; PracSIVault has bridge-only tools. The tool list per app is in `pracSI/pracMCP/docs/tools-by-app.md`.
10. **Engagement master and service catalogue** (PracHub; gap1 P1-01, 2026-11-04; PracHub decisions D-24 to D-29).
   One agreed piece of client work = one **engagement** in PracHub, next to the party master. It holds the party,
   the services (from the firm's **service catalogue**), scope, fee terms and amount (`NUMERIC(18,2)` INR), billing
   mode (`one_off | retainer | milestone`), owner and reviewer (PracAuth people; optional PracHRMS `employee_id`,
   contract 7), dates, status (`draft | active | on_hold | completed | cancelled`, a free field) and the client
   authorisation evidence as a PracVault `vault_document_id` (contract 6). Its setup is a Rule 3 checklist (scope
   agreed, fee agreed, client authorisation, owner assigned, reviewer approval; any order; the only locks are the item's
   own evidence and maker-checker on the reviewer approval).
   - **Stable ids, referenced and never copied.** `party_id` = PracHub `parties.id` (contract 1). `engagement_id` =
     PracHub `engagements.id` (UUID; human reference `ENG-<year>-<nnnn>`, display only). `job_id` = pracworkos
     `office_jobs.id` (UUID). Apps store these ids on their own records and read the details from the owner's API; they
     never keep their own copy of scope, fees, the checklist or the service list.
   - **Service catalogue.** `GET /api/services` on PracHub: `code` (unique per firm), `name`, `owning_app` (app_key
     that does the work), `checklist_template_ref` (code of the checklist or workflow template **in the owning app**;
     PracHub does not hold templates), `default_fee` (the firm's own price, not a statutory value), `recurrence`
     (`one_off | monthly | quarterly | half_yearly | annual`), `sac_code`, `active`. Services are deactivated, never
     deleted.
   - **Registering app records (links).** An app that creates work, documents or invoices for an engagement registers
     each record with `POST <hub>/api/engagement-links`, body `{engagement_id, app_key, record_type, record_id, kind?,
     label, status, url}`, using its own PracHub service key with scope `engagements:write` and `X-Prac-Tenant`.
     `app_key` must be the key's own app (403 `app_key_mismatch`). `record_id` is a string (UUID, str36 or integer ids
     all fit). `kind` (`work | document | invoice`) defaults from `record_type` (`invoice`, `receipt`, `credit_note`,
     `debit_note`, `proforma` = invoice; `document`, `vault_document`, `certificate`, `deed`, `report` = document; else
     work). Idempotent on `(tenant, app_key, record_type, record_id)`: 201 the first time, 200 afterwards (label,
     status and url refreshed, so send it again when the record's status changes); the same record under another
     engagement is 409 `link_conflict` (one record belongs to one engagement). `DELETE /api/engagement-links/{id}`
     removes the app's own link.
   - **Look-ups.** `GET /api/engagements/{engagement_id}` (full record), `GET /api/parties/{party_id}/engagements` (by
     party, merged parties included) and `GET /api/engagement-links?app_key=&record_id=[&record_type=]` (which engagement
     a record belongs to). Read scope `engagements:read`.
   - **Access.** People need a real `app:prachub:<level>` grant (viewer reads, member creates, edits and ticks, manager
     edits the catalogue); another app's grant alone is not enough (unlike parties). Service keys act as member at most
     and never tick the checklist or edit the catalogue. Every query is scoped to the tenant.
   - **Events.** PracHub emits `service.created|updated` and `engagement.created|updated|checklist_updated|linked|
     unlinked` (contract 2 format, `entity.type=engagement`, `party_id` set). On a party merge PracHub moves the merged
     party's engagements to the survivor itself; apps only re-point their own `party_id` (contract 1).
   - **MCP** (contract 9): `find_engagements` (internal), `get_engagement` (client_confidential), `list_services`
     (internal), read-only.
   - **Lifecycle: lead → engagement → job → invoice** (gap1 P1-02, 2026-11-04). Data flow, not an enforced order (Rule 3):
     every call carries `X-Prac-Service-Key`, `X-Prac-Tenant` and, for writes, an `Idempotency-Key`; replays never duplicate.
     1. **Deal won** (Praclead, a sales pipeline): Praclead matches the PracHub party (the lead's linked party, else an exact
        GSTIN/CIN/PAN lookup; no blind creation, `needs_party` otherwise) and calls PracHub `POST /api/lifecycle/deal-won`
        (`engagements:write`): a **draft** engagement with the matched catalogue services and the deal's value as fee, and the
        deal linked (`praclead/opportunity`). Idempotent on the deal; failures stay on the deal (`engagement_handoffs`) and are retried.
     2. **Start work** (PracHub `POST /api/engagements/{id}/start-work`, a person with PracHub member access): per engagement
        service, pracworkos `POST /api/int/engagement-jobs` (scope `engagements`) creates the job (`job_id`) from the service's
        template when pracworkos owns it, plus a "Raise invoice (billing)" item; per service owned by `pracroc`, pracROC
        `POST /api/int/engagement-work-orders` creates the event-filing work order (playbook = `checklist_template_ref`).
        Both idempotent on (engagement, service code). PracHub registers them as links and records each call in its
        `engagement_handoffs` (failures visible on the engagement; pressing Start work again retries).
     3. **Billing request**: the pracworkos billing item ticked (or the job completed), or the pracROC work order closed, sends
        pracfinance `POST /api/int/billing-requests` (scope `billing`, `Idempotency-Key` `<engagement_id>:<service_code>`).
        pracfinance keeps **one request per (engagement, service)**, reads fee terms from PracHub (service fee override →
        service default fee → engagement fee when it has one service), finds the billing customer by `party_id` and creates a
        **draft** invoice (reference = engagement reference), then registers it with `POST /api/engagement-links`
        (`pracfinance/invoice`). Outcomes `invoice_drafted | needs_customer | needs_fee | failed` are kept and retried. Invoice
        approval stays maker-checker in pracfinance (P0-02: the submitter cannot approve).
     4. **Chain**: PracHub `GET /api/engagements/{id}/chain` reads the job, work order and billing state live from each app
        (`GET /api/int/engagement-jobs/{job_id}`, `GET /api/int/engagement-work-orders/{id}`,
        `GET /api/int/billing-requests?engagement_id=`); an unreachable app shows as such.
     Keys: Praclead and pracfinance hold PracHub keys with `engagements:read|write`; pracworkos and pracROC accept caller
     `prachub` scope `engagements`; pracfinance accepts callers `pracworkos`, `pracroc` and `prachub` scope `billing`. PracHub
     settings `PRACWORKOS_URL|_SERVICE_KEY`, `PRACROC_URL|_SERVICE_KEY`, `PRACFINANCE_URL|_SERVICE_KEY`; pracworkos and
     pracROC `PRACFINANCE_URL`, `PRACFINANCE_SERVICE_KEY`.
   - **Periods and work lines** (gap1 P2-05): `POST /api/int/engagement-jobs` and `POST /api/int/billing-requests` take an optional `period`
     (contract 14 format; '' = one-off / standing job). pracworkos keeps one job and pracfinance one request and draft invoice per
     (engagement, service, period); `Idempotency-Key` `<engagement_id>:<service_code>[:<period>]`. People add period jobs in pracworkos; each is
     registered as an engagement link with pracworkos's own key. A billing request from a practice-template job carries `work: {time_lines:
     [{item_ref, label, minutes}], include_fixed_fee, unapproved_minutes}` (approved billable time only; pracworkos waits while such time is
     unapproved); pracfinance prices time lines with PracHub's engagement hourly rate (contract 17).
   - **Adoption**: Praclead, pracworkos, pracROC and pracfinance (P1-02, built on branch `gap1/p1-02`, pending deploy);
     P1-03 portal; P1-04, P1-06, P1-09, P2-05, P2-08 to follow. Full API: PracHub `spec/04-API-SURFACE.md` sections 7-8 and
     `spec/06-INTEGRATIONS.md` sections 9-10.
11. **Communications (gap1 P1-06)** (PracHub; decisions D-C1 to D-C11, `PracHub/docs/communications.md`). Every outbound
   client e-mail, SMS and WhatsApp goes through PracHub. Apps hold no SMTP, SMS or WhatsApp provider code or credentials.
   - **Send.** `POST <hub>/api/comms/messages` with the app's own PracHub service key, scope `messages:send`, and
     `X-Prac-Tenant`. Body `{channel: email|sms|whatsapp, template_code, variables{}, party_id?, engagement_id?, to?,
     source_app?, source_record_type, source_record_id, attachments: [{vault_document_id, name}], sensitive?,
     idempotency_key?, requested_by?}`. `source_app`, when sent, must be the key's app (403 `app_key_mismatch`).
     `to` defaults to the party's primary contact for the channel. Answers: 201 queued; 200 the earlier message for a
     repeated `(app, idempotency_key)`; 409 refused with `{code, message, message_id}`, code one of `template_not_found`,
     `template_not_approved`, `missing_variables`, `channel_not_configured`, `no_recipient_address`, `opted_out`,
     `no_whatsapp_opt_in`, `test_mode_recipient_not_allowed` (the refused message is stored and shows on the timeline).
     A refusal is final for that message (do not retry it); 5xx / unreachable may be retried.
   - **Templates.** Only an approved template version is sent; a PracHub manager other than the author approves it
     (maker-checker). Text is plain with `{{name}}` placeholders. Apps that compose their own text use an approved wrapper
     template (`{{subject}}` / `{{body}}`): `PORTAL-NOTIFICATION`, `WORKOS-NOTIFICATION(-SMS/-WA)`, `ROC-ACCOUNT-MAIL`,
     `FIN-NOTIFICATION`. `GET /api/comms/templates` with the key lists the approved ones (code, channel, variables).
   - **Consent and test mode.** PracHub checks consent per party (or address) and channel before queueing: e-mail and SMS
     unless opted out, WhatsApp only with an opt-in. Apps may record consent with `PUT /api/comms/consents`. Test mode
     (on until Sai configures a provider) refuses every recipient not on the allow-list.
   - **Status and timeline.** `queued | sent | delivered | failed | bounced | refused | received`. Apps read back their own
     messages with `GET /api/comms/messages?source_record_id=` (scope `messages:read` or `messages:send`). People see the
     correspondence timeline per party (`GET /api/parties/{pid}/messages`) and engagement (`GET /api/engagements/{eid}/messages`).
   - **Sender and secrets.** PracHub sets the e-mail sender (`mail@db2.in`). One-time links are sent with `sensitive=true`:
     PracHub withholds the text once sent. Attachments are PracVault references (contract 6).
   - **Providers.** Behind an adapter in PracHub (`none` = not configured, refused, never faked; `outbox` = development sink).
     Provider callbacks `POST /api/comms/provider/status|inbound` need the scope `comms:provider`.
   - **Adoption (gap1 P1-06):** PracClientPortal (worker e-mail), pracworkos (automation e-mail/SMS/WhatsApp, invitations,
     office-client messages API), pracROC (account mail), pracfinance (Pulse report e-mails), PracGST ("Message client").
     Not moved: Praclead marketing campaigns to prospects (D-C10). Prac2FA's MSG91 OTP is a credential factor, not
     correspondence. In-app notifications are a separate concern (gap1 P1-04).

12. **Notice register and staff notifications (P1-04)** (PracHub; gap1 P1-04, 2026-11-04; PracHub decisions D-30 to D-35;
   the coordinator may renumber this contract at merge). One shared **notice register** in PracHub lists every authority
   notice of the firm (GST, income tax, TDS, ROC/MCA, RBI/FEMA, labour, court, other): party, engagement, act, section or
   form, kind (`notice | scrutiny | assessment | demand | recovery | appeal | litigation`), reference, issue / received /
   reply-due / hearing / order dates, outcome, demand and amounts paid and stayed (INR), appeal level and limitation date,
   stage (`received | reply_filed | hearing | order | appeal_filed | recovery | closed`: recorded status, never a lock,
   Rule 3), owning app and record link (a praclegal matter id and link for court litigation), assignee.
   - **The app owns the notice.** The notice is kept and worked (reply, hearing, appeal) in its app; PracHub never edits
     it. After each commit that creates or changes a notice the app sends the whole notice with
     `PUT <hub>/api/notices/sources/{app_key}/{record_type}/{record_id}` (its own PracHub service key with scope
     `notices:write`, `X-Prac-Tenant`); `app_key` must be the key's own app (403 `app_key_mismatch`). 201 the first time,
     200 afterwards with `result` `updated | unchanged | stale`; a body with an older `source_updated_at` than stored is
     ignored. `DELETE` on the same path marks the entry removed. `party_id` must be a party of the firm (422
     `unknown_party`; merged parties resolve to the survivor). Apps re-push every notice hourly, so a failed push is
     repaired within one sync. Working notes are never sent.
   - **Reads.** `GET /api/notices` (filters authority, kind, stage, owning app, assignee, party, engagement, `due_within`
     days, `overdue`), `GET /api/notices/{id}`, `GET /api/notices/sources/{app_key}/{record_type}/{record_id}`, read scope
     `notices:read`. People need a real `app:prachub:<level>` grant (viewer reads; member records manual entries for
     authorities whose app keeps no notices, owning app `prachub`). In PracHub only the engagement link of an app-owned
     entry can change (409 `owned_by_app` otherwise). Every query is scoped to the tenant.
   - **Staff notifications.** PracHub turns register due dates (reply due while no reply is filed, hearings, appeal
     limitation) and engagement end dates into in-app notifications (bell, `GET /api/notifications`) and a daily e-mail
     digest for the firm's own staff, with per-user settings (in-app, digest, lead days, scope). The digest is sent only
     when PracHub's `NOTIFY_SMTP_*` settings are set (test mode: `NOTIFY_EMAIL_ALLOWLIST`). Notifications never go to
     clients; client correspondence is the communications service (P1-06).
   - **Events.** PracHub emits `notice.registered | updated | removed | created` (contract 2 format, `entity.type=notice`,
     `party_id` set, no reference number in label or summary). On a party merge PracHub moves the merged party's notices to
     the survivor itself.
   - **Built in** PracGST (`gst_notice`), PracTax (`notice`) and PracAudit (`notice`, its ROC/MCA, RBI, labour and other
     regulatory notices). PracLabour (`inspection`, gap1 P3-02: labour inspections and notices of the establishments it serves, authority
     `labour`, internal notes never sent; PracAudit's labour notices overlap it, module.md section 9). pracROC keeps no authority notices (ROC/MCA notices stay in PracAudit); pracworkos legal
     notices are a personal area and are not sent. Full API: PracHub `spec/04-API-SURFACE.md` section 8 and
     `spec/06-INTEGRATIONS.md` section 10.
13. **Data governance: retention, purge, legal holds, consent, deletion requests (P1-09)** (gap1 P1-09, 2026-11-04;
   number to be confirmed at merge; PracHub decisions D-P109-1 to D-P109-7). PracHub owns legal holds, the consent
   register, deletion requests, access reviews and the contract monitor; every app that holds client or personal data
   owns its own retention classes and purge.
   - **Retention endpoint** on each app: `GET <app>/api/governance/retention`, with `X-Prac-Service-Key` (scope
     `governance`, held by PracHub) and `X-Prac-Tenant`, or a person with the app's manager level. Answer `{app_key,
     generated_at, purge_enabled, holds_checked, classes: [{key, label, entity, basis, period_days, period_text, source,
     verified, erasable_on_request, total, due, held}]}`. Counts only, never names or identifiers. Every period cites its
     source (Act/rule, or "firm policy") and stays `verified: false` until a professional signs it off.
   - **Purge endpoint**: `POST <app>/api/governance/purge`, same service key or a person with the app's admin level. Body
     `{dry_run: true, class_key?, party_id?, subject_email?, request_ref?, confirm: false}`; **dry run is the default**.
     Answer `{app_key, dry_run, executed, purge_enabled, holds_checked, mode: "retention"|"subject", classes: [{key, due,
     held, deletable, deleted, retained, retained_until, sample: [record ids]}], totals: {due, held, deletable, deleted,
     retained}, notes: [...]}`. Subject mode (`party_id` or `subject_email`) covers only that person's records: classes
     with `erasable_on_request` are deletable at once, others only when due, and the rest are reported as `retained`
     (kept by law, with the date they may go). An app that cannot match an e-mail ignores it and says so in `notes`.
   - **Execution gates (fail closed)**: `GOVERNANCE_PURGE_ENABLED=true` in the app's environment (default off; 409
     `purge_disabled`), `confirm: true` (400 `confirm_required`), and the app read PracHub's holds in this run (503
     `holds_unavailable`). Every run, dry or not, writes the app's own audit row (counts only). Nothing is scheduled; a
     person enables and runs purges after review. CLI in each app: dry run unless `--apply`, same gates (command per app
     in its `docs/runbook.md`).
   - **Legal holds** (PracHub): `GET <hub>/api/governance/holds/active?app_key=<own key>` with the app's PracHub service
     key (scope `governance:read`) and `X-Prac-Tenant`. Answer `{app_key, frozen, party_ids, records: [{record_type,
     record_id}], holds: [{id, reference, scope}]}`. Hold scopes: `party` (merged parties included), `engagement`
     (PracHub expands it to the records that app linked to the engagement, contract 10), `record` (one app record, such as
     a praclegal matter) and `app` (freezes every deletion in that app). An app never deletes a held record and never
     caches holds between runs. PracVault's own per-document hold still applies.
   - **Consent register** (PracHub): `GET <hub>/api/governance/consents/check?party_id=&purpose=&channel=` (scope
     `governance:read`, or a PracHub person) answers `{allowed, consent_id, status, given_on}`. Consent is recorded per
     party, purpose, channel (`email | sms | whatsapp | phone | post | portal`), date and evidence (a note and/or a
     PracVault `vault_document_id`, contract 6). Withdrawals are kept, never deleted. PracCommunications (P1-06) checks it
     before sending.
   - **Deletion (data-subject) requests** (PracHub): a request log; per-app dry runs through the purge endpoint; approval by
     a PracHub admin who is not the requester (maker-checker; needs a dry run first); execution only after approval,
     through each app's purge endpoint with `confirm: true`. Every per-app answer is stored as a governance run. A subject
     e-mail is stored encrypted and shown masked.
   - **Access reviews** (PracHub): PracHub snapshots every person's app grants from PracAuth (read-only admin API); a
     PracHub admin records `keep` or `remove` per grant (never on their own grants); the removal itself is done in
     PracAuth by an admin and only recorded in PracHub. No automatic revocation.
   - **Contract monitor** (PracHub worker every 15 minutes, and "Check now"): per registered app, `GET /api/manifest`,
     `/api/health`, the search URL when the manifest declares `search`, and `GET /api/governance/retention` when PracHub
     holds that app's `governance` key. Failures show red on the PracHub Governance console.
   - **Built** (gap1 P1-09): PracAudit, PracIPR, PracTDS, PracFEMA, PracLicenses, Praclead, pracSphere (site API),
     PracSupport, PracVault. Also PracLabour (gap1 P3-02: wage months, exited workers, closed inspections, finished checklists). Also PracIBC (gap1 P3-04: ended engagements, finished checklists). Also PracSEBI (gap1 P3-05: closed grievances, filed disclosures, RPTs, finished checklists; its SDD, SDD access log and insiders are never purged, PIT Reg 3(6)). Full API: PracHub `docs/api-reference.md`, section "Governance".

14. **Compliance engine: statutory rules and due dates (gap1 P1-07)** (PracHub, 2026-11-04; PracHub decisions D-P107-1 to D-P107-8;
   number assigned at merge). PracHub holds the **versioned statutory rules** (code, Act, form, frequency, due-date formula,
   applicability, citation, effective from/to, `unverified | verified` with who and when) and the **notified extensions**
   (circular reference, rules, periods, new date, optional GST states). Rules and extensions are platform-wide (the law is
   the same for every firm); only a platform administrator drafts, publishes, applies or withdraws them, or records that a
   named professional verified one. Seeded rules are `unverified`; every date from them carries `verified: false` and a
   warning, and apps must show that, never present such a date as final.
   - **Periods**: `YYYY-MM` (monthly), `YYYY-YY-Qn` (quarterly, Q1 = April-June), `YYYY-YY-Hn`, `YYYY-YY` (annual or
     event). The rule version used is the one in force on the period's last day. No holiday shift unless a rule says
     `next_working_day` (weekends only).
   - **Consumer feed**: `GET <hub>/api/compliance/due-dates?fy=&rule_codes=A,B&state=` (service key scope
     `compliance:read`, `X-Prac-Tenant`) returns every period of the FY: `{rule_code, rule_version, period,
     statutory_due_date, due_date, extension {reference, new_due_date, verified} | null, verified, warning, citation}`;
     `GET /api/compliance/resolve?rule_code=&period=&state=&event_date=` returns one. Apps keep their own applicability
     and keep their local date table **as fallback only**: when the engine is not configured, not reachable or has no
     rule, the app uses its local date and says so (`due_source: "local"` plus a warning). Built in PracGST (return
     tracker generation), PracTax (calendar), PracTDS (statements), PracFEMA (FLA, APR), pracROC (FY-based annual filings,
     and engine extensions for AGM-based ones), PracTrade (gap1 P3-03: `TRADE-*` rules, seed `compliance_seed_p303_trade.json`,
     migration `0008_p303_trade_rules`; the `event` basis also takes calendar `months`, e.g. `{"basis": "event", "event":
     "authorisation_date", "months": 18}`). PracLabour (gap1 P3-02: `LAB-*` rules, seed `compliance_seed_p302_labour.json`,
     migration `0013_p302_labour_rules`; CLRA returns use the `event` basis with the half-year or calendar-year end as the event). PracIBC (gap1 P3-04: `IBC-*` rules, seed `compliance_seed_p304_ibc.json`, migration `0014_p304_ibc_rules`; applicability stays in the app, so the rules use `registrations: ["IBC_ENGAGEMENT"]`, held by no party, and never reach a generic client calendar). PracSEBI (gap1 P3-05: `SEBI-*` rules, seed `compliance_seed_p305_sebi.json`, migration `0014_p305_sebi_rules`; rules counted in working or trading days carry an early calendar date, because the engine has no working-day basis). PracLicenses keeps its licence-validity dates (not a statutory calendar).
   - **Client calendar**: `GET /api/compliance/parties/{party_id}/calendar?fy=` evaluates applicability from the party
     master (entity type, sub type, active identifiers, GST state) plus the party's compliance facts
     (`PUT /api/compliance/parties/{party_id}/profile`); an unknown fact gives "needs input", never a silent "not applicable".
   - **Obligation links and re-dating**: an app ties a record to one obligation with
     `POST /api/compliance/obligation-links` `{party_id, rule_code, period, app_key, record_type, record_id, label, url}`
     (scope `compliance:write`, own `app_key` only; idempotent on `(tenant, app_key, record_type, record_id)`). Before a
     rule version is published or an extension applied or withdrawn, PracHub shows the **impact report**
     (`GET .../extensions/{id}/impact`, `GET .../rules/{code}/versions/{v}/impact`: parties and linked records with old and
     new dates). On the change it stores the new date on each changed link and emits **`compliance.due_date_changed`**
     (contract 2 format; `metadata`: `app_key, record_type, record_id, rule_code, period, old_due_date, new_due_date,
     reason, reference, note`). Apps subscribe with a PracHub webhook (`event_types: ["compliance.due_date_changed"]`)
     and act on their own records only, never silently: pracworkos `POST /api/events/compliance` (scope `events`)
     re-dates the linked office job and adds an internal note (completed or cancelled jobs get the note only).
   - **Access**: people need a PracHub grant (viewer reads; member edits facts and links); service keys
     `compliance:read` / `compliance:write` act as member at most. Full API: PracHub `docs/api-reference.md` (compliance).

15. **Federated search** (gap1 P1-08, 2026-11-04; PracHub decisions D-P108-1 to D-P108-4). Search across apps is
   **federated, never indexed**: PracHub keeps no copy of other apps' records. Each app answers for itself with the
   person's own token, so the owning app's grant, firm, assignment and visibility rules decide what is returned.
   - **Per app:** `GET /api/search?q=&types=&limit=` with `Authorization: Bearer <person's PracAuth token>` (no service
     keys). `q` 2 to 100 characters; `types` an optional comma list of this app's types; `limit` 1 to 20 (default 5) items
     **per type**. No token 401; no `app:<key>:*` grant 403 (`app_access_denied`); bad input 422. Answer 200:
     `{"app_key", "query", "types": [<every type this app can answer>], "items": [{"type", "id", "title", "snippet",
     "url", "updated_at"}], "truncated": <bool>}`. `id` is a string; `url` is the record's path in the app's own web UI
     (starts with `/`, never `//` or a full URL); `updated_at` ISO-8601 UTC or null; `snippet` at most 200 characters.
   - **What may be returned:** only records the person can open in that app's screens, by the same rule the screens use.
     Never notes, fees, confidentiality flags, staff assignments, file contents, passwords, tokens or keys. PAN, Aadhaar
     and DIN are masked to the last 4 characters (a full identifier may still be typed as the query). pracworkos never
     returns private or legal-confidential jobs (or tasks on them) through search.
   - **Manifest** (contract 3): `"search": {"url": "/api/search", "types": [...]}`. PracHub asks only apps that declare it.
   - **PracHub** `GET /api/federated-search?q=&apps=&types=&limit=` (any app grant): asks, in parallel, every enabled app
     that declares `search` and for which the person holds a grant (platform admins: all), plus its own party master
     (`GET /api/search` on PracHub answers type `party`). Each app has its own timeout (`SEARCH_APP_TIMEOUT_S`, default 4
     s). Per app it returns `status`: `ok`, `timeout` or `error` (shown as "not answered"), `denied` (the app refused the
     person). It **fails closed per app**: an error, a non-JSON answer, a different `app_key` or an item that breaks the
     shape drops that app's items, never the whole answer. Links are `web_url + url` from the app's manifest. The base
     address of an app's API is its `manifest_url` without `/api/manifest`.
   - **Audit:** PracHub writes one `audit_logs` row per query (`search.query`): who, when, the query with PAN- and
     Aadhaar-like values masked, the apps asked and each one's status and hit count. Results are never stored and the row
     is not sent to the activity feed.
   - **Built** (gap1 P1-08): PracHub (federation, UI), pracROC, PracGST, PracTax, PracVault, pracworkos, PracAudit,
     praclegal; PracIBC (gap1 P3-04: types `engagement`, `claim`); PracFinancials (types `company`, `working_file`, 2026-11-16). Other apps add the route and the manifest key when they adopt it.

## Ownership contracts (gap1 P1-05, 2026-11-04; the coordinator numbers them at merge)

16. **Party 360 feed (gap1 P2-08)** (2026-11-04; PracHub decisions D-P208-5 to D-P208-7; number assigned at merge). PracHub's
   client 360 page reads each app's records for one client **live, with the person's own token**; PracHub keeps no copy.
   - **Per app:** `GET /api/party-360/{party_id}?limit=` with `Authorization: Bearer <person's PracAuth token>` (no service
     keys). `party_id` is the PracHub party (contract 1); `limit` 1 to 50 (default 10) items per section. No token 401; no
     `app:<key>:*` grant 403. A party the app does not know answers 200 with empty sections (never 404). Answer
     `{"app_key", "party_id", "generated_at", "sections": [{"key", "title", "items": [{"type", "id", "title", "status",
     "date", "amount", "snippet", "url"}], "count", "truncated", "totals": {<key>: <string or number>}}]}`. `url` is the
     record's path in the app's own web UI (starts with `/`, never `//` or a full URL); `amount` a decimal string (INR).
   - **What may be returned:** only what the person can open in that app's screens, by the same rule (as contract 15).
     Never notes, fees of other clients, confidentiality flags, file contents, bank details, passwords, tokens or keys;
     PAN, Aadhaar and DIN masked to the last 4. pracworkos never returns private or legal-confidential jobs (PW-P108-1).
   - **Manifest** (contract 3): `"party_360": {"url": "/api/party-360/{party_id}", "sections": [...]}`.
   - **PracHub** `GET /api/parties/{pid}/360` (any app grant opens a party, D-14): its own panels (profile, identifiers
     masked, related parties and groups, and with a PracHub grant engagements, due dates, notices, correspondence; a notice
     owned by another app only for people holding that app's grant) plus every enabled app that declares `party_360` and for
     which the person holds a grant, asked in parallel with a per-app timeout (`CLIENT360_APP_TIMEOUT_S`, default 4 s), each
     failing closed on its own. Per-app status `ok | timeout | error | denied | not_offered | no_grant`; apps without a grant
     are never asked. One `audit_logs` row `client360.view` per view (apps and statuses, never content).
   - **Built** (gap1 P2-08): PracVault (`documents`), pracworkos (`jobs`), pracfinance (`invoices`, with outstanding and
     overdue totals). PracBills (`sales`, `purchases`: the invoices of the client's own books for the
     current financial year, 2026-11-13). PracFinancials (`statements`: working files by year with the final PAT, 2026-11-16).
     Other apps add the route and the manifest key when they adopt it.

17. **Staff availability feed and time billing (gap1 P2-05)** (2026-11-04; pracworkos decisions D-P205-1 to D-P205-8; number assigned at
   merge). Timesheets, effort budgets and capacity live in **pracworkos**; PracHRMS stays the owner of staff, leave and holidays (contract 7)
   and consumes approved hours later (P2-06).
   - **Engagement hourly rates** (PracHub, part of the engagement's fee terms, contract 10): `GET <hub>/api/engagements/{id}/rates` (PracHub
     viewer, or service key `engagements:read`) answers `{engagement_id, reference, currency: "INR", hourly_rate, services: [{code, name,
     hourly_rate, effective_rate}], updated_at, updated_by}`; effective rate = the service's own rate, else the engagement rate, else null.
     `PUT` the same path (a person with PracHub member access; service keys 403 `person_required`) sets or clears them. Apps never keep a copy.
   - **Staff availability feed** (served by **PracHRMS** since gap1 P2-06; PracHRMS decision D-P206-3): `GET <hrms>/api/int/availability?tenant=&from=
     &to=` with a service key holding scope `staff` and `X-Prac-Tenant` (when both `tenant` and the header are sent they must agree, else 403
     `tenant_mismatch`; neither = 400 `tenant_required`; at most 92 days, else 422 `range_too_long`). A leave day is 8 h x the fraction counted
     on the request; a mandatory holiday of the work-location calendar is 8 h and is listed once as `holiday` (never also as leave); weekly offs
     are not listed. Answer `{items: [{employee_id, pracauth_user_id, date, hours, kind:
     leave|holiday}]}`: approved leave (half days as 4 h) and holidays of the employee's calendar, no reasons, no leave types, no balances.
     Consumers must say when the feed is not available and never assume "no leave" silently: pracworkos's capacity board shows
     "Leave and holidays not loaded from PracHRMS: <reason>" on every row and computes without leave.
   - **Hours for PracHRMS** (defined and built by gap1 P2-06): approved weekly timesheets in pracworkos (`pw_timesheets` APPROVED, entries
     `jobs_time_entries` APPROVED) are the source of worked hours; PracHRMS reads them, pracworkos never writes into PracHRMS.
     `GET <workos>/api/int/hrms/work-hours?from=&to=` (pracworkos service key scope `hrms`, `X-Prac-Tenant` = the firm, at most 92 days)
     answers `{from, to, items: [{pracauth_user_id, date, approved_minutes, submitted_minutes, billable_approved_minutes}]}` (submitted =
     on a submitted sheet not yet approved; no job, client or description). `GET <workos>/api/int/hrms/capacity-load?from=&weeks=` answers
     `{from, weeks, items: [{pracauth_user_id, week_start, load_minutes}]}` (remaining budgeted work, as the P2-05 board; `week_start: null`
     = no due date). PracHRMS shows the hours beside attendance and leave (flags) and as payroll inputs, never changing pay (D-P206-2), and
     works out available hours from its own data for its capacity summary by team (department) and skill (designation).
   - **Maker-checker**: a timesheet is approved by an organization administrator who is not its owner; approved time is locked.

18. **DSC register (P1-05).** PracROC owns the firm's one DSC register (metadata and custody only: never a key, PIN or
   password). Other apps read it, never copy it: `GET <pracroc>/api/int/dsc-register?party_id=&expiring_within=&include_inactive=`
   and `GET .../dsc-register/{dsc_id}` with `X-Prac-Service-Key` (scope `dsc`; caller `pracaudit`) and `X-Prac-Tenant` (the
   firm). Items carry holder name and party, linked companies and their parties, class, provider, token and certificate
   serial last four, dates, `expiry_level` (`expired|7d|15d|30d|ok|unknown`), status, renewal status, custody, PracROC link;
   never PAN, DIN, e-mail or mobile. PracAudit's DSC screen, calendar, portal `dsc` feed, MCP `dsc_expiring` and the risk
   `expired_dsc` signal read it; its write routes answer 410 `dsc_moved`; an unreadable PracROC is shown as such
   (`dsc_source_not_configured | dsc_source_unreachable`), never invented. DSC expiry reminders are PracROC's. PracAudit's
   old rows move with `PracAudit/backend/tools/export_dsc_for_pracroc.py` then `pracROC/backend/scripts/import_dsc_from_pracaudit.py`
   (dry run by default, idempotent on `source_ref`; Sai runs it on live). Detail: `pracROC/docs/integration/dsc-register-and-billing-requests.md`.

19. **Invoices are PracFinance's (P1-05).** No app other than PracFinance creates, issues or settles an invoice. pracROC's
   invoice write routes answer 410 `billing_moved` and its old invoices are read-only history; pracROC raises billing
   requests (contract 10 "Lifecycle" step 3) from Billing > Billing Requests at any time, not only when a work order closes
   (`GET/POST /api/v1/billing/requests`, staff; 422 `no_engagement` for work not started from a PracHub engagement).

20. **Support ticket <-> job link (P1-05).** PracSupport owns tickets and their lifecycle; pracworkos owns jobs and theirs.
   The link copies neither lifecycle: PracSupport keeps `ticket_job_links` and calls pracworkos
   `PUT|DELETE|GET /api/int/support-links/{ticket_number}` (service key scope `support`, caller `pracsupport`, `X-Prac-Tenant`)
   with the ticket's number, title, status and link; pracworkos keeps `support_ticket_links` and answers the job's title,
   status, link and checklist `done/total`. Each side shows the other's status with an "as of" time: PracSupport refreshes
   the job live when the ticket is opened (unreachable / not configured shown as such) and re-pushes ticket status every
   15 minutes; pracworkos shows the status PracSupport last pushed (staff route `GET /api/v1/jobs/{job_id}/support-links`,
   P0-03 visibility rule). pracworkos's own generated "Service Tickets" module duplicates PracSupport's ticket lifecycle and
   is to be retired (needs Sai). Detail: `pracworkos/docs/api/93-support-ticket-links-api.md`, PracSupport `spec/04-API-SURFACE.md`.

21. **GST and books of record (P1-05).**
   - **Statutory GST belongs to PracGST**: returns (GSTR-1, 3B, 9/9C), reconciliation with GSTR-2B for filing, notices,
     interest and late fee. Books apps supply data and never prepare a return of their own.
   - **Books-side GST stays with the books**: tax on an invoice or bill (pracfinance `modules/tax/gst_engine.py`), tax
     workpapers tying control accounts, e-invoice IRN / e-way bill generated with the document (PracSync).
   - **Marked for removal (plan, not yet removed):** pracfinance AutoMate GST (`app/modules/automate/gst/`: GSTR-1, 2B match,
     3B working paper, ITC) and PracSync `api/gstr1.py`, `api/gstr3b.py`, `api/gst_json.py` (return summaries and return JSON).
     Plan: (1) PracGST pulls outward and inward register data from the books system named for the party (below) through a
     read-only books API (P2-01); (2) the duplicate screens show "Prepared in PracGST" and link there; (3) the routes and
     tables are removed once PracGST covers the same period (decision with Sai; both are "not ready / preview" today).
   - **Books of record per company**: PracHub holds `books_system` per party (`pracfinance` | `tally`, or not set) at
     `GET|PUT /api/parties/{party_id}/books-system` (read: viewer or service scope `parties:read`; change: PracHub manager;
     audited, event `party.books_system_changed`; table `party_books_settings`, migration `0008_p105_books_system`).
     pracfinance links a legal entity to its party (`legal_entities.hub_party_id`, `books_system`, migration
     `192_p105_books_system.sql`) and **refuses ledger posting for a company marked `tally`** (409 with the reason);
     PracSync links a Tally company to its party (`core.companies.hub_party_id`, `books_system`, migration `20261104_p105_37`)
     and **refuses Tally write-back for a company marked `pracfinance`** (400 with the reason, nothing reaches Tally). Each
     app keeps the value it last read from PracHub (refresh on link or on demand), so posting never waits on PracHub; a
     company with no setting behaves as before. PracGST and reports read books data from the system the setting names
     (PracGST: P2-01).
   - PracFinance owns the firm's own internal accounting; PracBridge is the Tally bridge for clients whose books are in Tally
     (PracSync held that role until it was retired on 2026-11-15; its code is in `legacy/PracSync`).

22. **Labour-compliance feed (gap1 P2-06)** (2026-11-04; PracHRMS decisions D-P206-7, D-P206-8). PracHRMS
   owns the HR-side labour data; **PracLabour** (gap1 P3-02) owns statutory labour returns, renewals and the returns calendar and reads this
   feed. PracHRMS never files anything.
   - Auth: `X-Prac-Service-Key` with scope `labour` (an entry in PracHRMS `SERVICE_KEYS`); `tenant` query parameter and/or `X-Prac-Tenant`
     (must agree; neither = 400 `tenant_required`). Another firm's rows are never returned. Every call writes an audit row `labour_feed.read`
     (caller, rows, whether identifiers were revealed).
   - `GET <hrms>/api/int/labour/establishments`: `{items: [{id, name, state_code, address, pf_establishment_code, esi_employer_code,
     pt_registration_no, lwf_registration_no, se_registration_no, is_active, work_locations: [{id, name, state_code}]}]}`: the firm's own
     registrations per premises; an employee's establishment is that of their work location.
   - `GET <hrms>/api/int/labour/employees?as_of=` (default today): employees employed that day: `employee_id, employee_code, name, gender,
     status, employment_type, date_of_joining, date_of_exit, establishment_id, work_location, state_code, identifiers: {uan, esi_ip_number,
     pf_number, masked}, pf_opted_out, esi_override, disability, wages: {structure_from, gross, pf_wages, esi_wages, pt_wages, components:
     [{code, name, kind, monthly, in_pf_wages, in_esi_wages, in_pt_wages}]}` (monthly amounts of the salary structure in force).
   - `GET <hrms>/api/int/labour/wages?month=YYYY-MM`: from **locked or paid** payroll runs only (a draft or calculated run is never reported):
     `employee_id, employee_code, name, establishment_id, run_id, run_type, run_status, paid_days, lop_days (NCP days), gross, pf_wages,
     esi_wages, pt_wages, esi_covered, pt_state, pf_employee, vpf, pf_employer_eps, pf_employer_epf, pf_edli, pf_admin, esi_employee,
     esi_employer, pt, lwf_employee, lwf_employer, identifiers`.
   - **Masking**: UAN, ESI IP and PF numbers are masked (`XXXX...1234`, `masked: true`) unless the call sends `reveal=identifiers` **and** the
     key also holds scope `labour_identifiers` (else 403 `scope_denied`). Never sent: PAN, Aadhaar, bank, contact, address or family data.
   - Statutory rates are PracHRMS rate-table data (verified by four-eyes); the feed reports amounts already computed in locked runs and
     computes nothing new.
   - **Consumer built** (gap1 P3-02): PracLabour reads the feed for establishments it marks `source = prachrms` with scope `labour` only
     (never `reveal=identifiers`); it never stores the roster, keeps a masked snapshot of a month's wages and reconciles the amounts.
     The ECR / ESI files of the firm's own payroll stay PracHRMS's. Licence and registration renewals (S&E, factory, CLRA) stay in
     PracLicenses; "renewals" above means PracLabour's return checklists, not licences (PracLabour decision D-L09).

## Contract 23: counter postings (PracFrontDesk to pracfinance; built 2026-11-06, Sai's decisions)

PracFrontDesk (front desk) keeps the firm's money counter: collections with acknowledgement slips, order costs, admin
expenses, per-employee petty-cash floats, cash handovers, bank deposits, refund / discount / credit-note requests. Every
entry is approved (maker-checker) in PracFrontDesk before it leaves.
- **Invoices**: invoice requests use contract 10 step 3 (billing requests, caller `pracfrontdesk`, scope `billing`) and
  carry `release: {approved_by, approved_at, source_app, maker, quoted_amount?}`. **The Team Lead's approval releases the
  invoice** (Sai): pracfinance approves and issues it without a second approval, only for callers in
  `PRACFINANCE_BILLING_RELEASE_CALLERS`, only for invoices drafted from the caller's own request, never over an approval
  rejected in pracfinance (`release.status=skipped`), and never when maker = approver.
- **Everything else**: `POST <pracfinance>/api/int/counter-postings` (service key scope `counter`, `Idempotency-Key` = entry
  id; 202 new, 200 repeat, 409 `idempotency_conflict`) and `GET .../counter-postings/{entry_id}` for the status
  (`needs_mapping | waiting_original | ready | posted | needs_action | recorded | rejected`). Per company pracfinance runs
  **`auto`** (posts the journal when every account is mapped) or **`review`** (an accountant approves one by one; Sai).
  Accounts are mapped per kind / category / mode in PracLedger "Front desk postings", with one petty-cash ledger per float
  holder; control accounts are refused except PracBank / PracCash money accounts. Reversals mirror the original journal
  and cannot exceed it. Detail: `PracFrontDesk/spec/06-INTEGRATIONS.md`, pracfinance `docs/operations/PLATFORM-INTEGRATION.md`
  section 10; company setting `PRACFINANCE_FRONTDESK_LEGAL_ENTITY_ID`; migration `193_p23_frontdesk_counter_postings`.

## Contract 24: books feed (PracBills to PracGST, PracTDS, PracTax; built 2026-11-13, Sai)

PracBills keeps a client business's books. The compliance apps keep their own databases and **pull** what they need from
PracBills over HTTP; nothing is written back and no app reads another app's database. This is the read-only books API of
contract 21 for businesses whose books are in PracBills.
- **Feed (PracBills, `app/routers/sync.py`)**: `GET /api/sync/businesses` (id, name, GSTIN, PAN, TAN, `hub_party_id`);
  `GET /api/sync/businesses/{id}/gst-register?from=&to=` (or `fy=`; `direction=outward|inward`): final and cancelled sale
  invoices, purchase bills, credit / debit notes and expenses that carry GST, with lines and the GSTR-1 table;
  `.../payments-out?from=&to=`: purchase bills, expenses and advances to vendors (amount without GST, payee, PAN);
  `.../books-summary?fy=`: turnover, cost of goods sold, expenses, other income, net profit, receipts in cash against bank
  and digital modes. Amounts are in rupees. Drafts are never sent. Every item has a stable `source_id` and an `updated_at`
  that changes with every edit; a cancelled document is sent with `status: "cancelled"`.
- **Auth**: the caller's own key at PracBills, scope `books`, with `X-Prac-Tenant` (400 `tenant_required` without it), in
  the caller's `PRACBILLS_SERVICE_KEY`; `PRACBILLS_URL` is `http://pracbills-api:8000`. With no key set, the signed-in
  person's own PracAuth token is passed on and PracBills applies that person's access (viewer or above).
- **PracGST** (`/api/books-sync/*`, tables `books_links`, `books_sync_items`, Alembic `0014_books_sync`): a taxpayer is
  linked to the PracBills business with the same GSTIN; a sync copies a period's documents into `invoices` through the
  normal invoice checks. Repeat syncs are harmless; an edited document is updated, a cancelled one marked cancelled; a
  period whose GSTR-1 (sales) or GSTR-3B (purchases) is filed is never changed and the document is listed for an
  amendment; a document PracGST cannot take is listed with the reason and fixed in PracBills. An invoice typed in PracGST
  with the same number and party is adopted and takes the books' values. Purchases and expenses with no HSN in the books
  are kept under HSN 9997.
- **PracTDS** (`/api/tds/books/*`, tables `books_links`, `books_payments`, Alembic `0004_books_sync`): a deductor is
  linked to the business with the same TAN; a sync copies the payments of a year or quarter. Nothing is deducted
  automatically: a person turns a payment into a deduction (section and rate) or marks it "no TDS" with the reason; the
  payee's total for the year is shown. Only the last 4 characters of the PAN are kept. A payment edited or removed in the
  books after it was decided keeps the decision and shows what changed.
- **PracTax** (`/api/books-sync/*`, tables `books_links`, `books_summaries`, Alembic `0007_books`): a client is linked to
  the business with the same PAN; a sync copies one financial year's figures and reports what moved since the last copy.
  PracTax does not change a computation on its own.
- PracDevOps: PracGST, PracTDS and PracTax list `PracBills` in `needs` so it is started when they are used.
- **PracFinancials** serves the same `/api/sync/businesses` and `books-summary` routes from a company's final statements; PracTax
  links a client to one source (`books_links.source_app` `pracbills` | `pracfinancials`). PracBills also serves
  `/api/sync/businesses/{id}/trial-balance` to PracFinancials (contract 27).
- Not built yet: PracBills businesses whose books are marked `tally` / `pracfinance` in PracHub (contract 21) are not
  checked; scheduled (unattended) sync; the same feed from pracfinance and PracSync.

## Contract 25: client sync (PracHub with PracGST, PracTDS, PracTax, PracBills; built 2026-11-13, Sai)

PracHub keeps each client once (contract 1). Every app keeps its own record of the client in its own database and only
points to the party. PracHub's **Client sync** page sets the two side by side, live, and can link a record or add the
client to an app. Nothing is copied into PracHub and no app reads another app's database.
- **Per app** (the person's own PracAuth token, as contracts 15 and 16; the app's own levels apply):
  `GET /api/client-sync` answers `{"app_key", "kind", "needs", "can_create", "items": [{"id", "name", "gstin", "pan", "tan",
  "cin", "party_id", "active", "url"}]}`. `kind` names the app's client record; `needs` is the identifier the app works on
  (`gstin`, `tan`, `pan`, or `""` when it needs none). `POST /api/client-sync/link` `{id, party_id}` links the record to a
  party (`party_id: null` unlinks; refused where a record must always have a party). `POST /api/client-sync/create`
  `{party_id, name, entity_type, gstin, pan, tan, cin, state_code, email, phone}` adds the client from the party and links
  it (422 `identifier_required` without the identifier the app needs; 409 when it already exists). Both answer the item.
- **Manifest** (contract 3): `"client_sync": {"url": "/api/client-sync", "kind": "<record>", "needs": "<identifier>"}`.
- **Built**: PracGST (taxpayer, GSTIN; one per GSTIN of the party), PracTDS (deductor, TAN; always linked, can only be moved
  to another party), PracTax (assessee, PAN; individuals, HUFs, firms / LLPs and companies), PracBills (business, no
  identifier needed; needs the state from a GSTIN or the party's address), PracFinancials (company, no identifier needed, 2026-11-16).
- **PracHub** `GET /api/client-sync` (viewer): every party with the client role, and any party an app's record points to,
  against every enabled app that declares `client_sync` and for which the person holds a grant (apps without a grant are
  never asked; per-app timeout, each failing on its own). State per client and app: `linked`, `to_link` (the app holds a
  record with the party's GSTIN / TAN / PAN that points to no party), `missing` (the party has the identifier the app needs
  and the app has no record), `optional`, `not_needed`, `unknown`. A linked record lists differences (PAN differs; GSTIN or
  TAN not on the party). Records that match no party are listed as unmatched. Identifiers leave PracHub masked to the last
  4 characters. `POST /api/client-sync/link` and `POST /api/client-sync/add` (member) send the action to the app with the
  person's token; `add` takes the name, type and identifiers from PracHub's own record, never from the browser. One audit
  row per view and per action (apps and counts, never identifiers).
- Not built yet: adding a party to PracHub from an unmatched record (add the party by hand, then link); the other apps
  (pracROC, PracVault, PracAudit, praclegal, pracfinance, PracPayroll and the rest) do not offer the feed yet; pushing a
  change of name or identifier from PracHub into an app's own fields (apps refresh the party snapshot on `party.updated`).

## Contract 26: Tally bridge (PracBridge to PracFinance, PracBills, PracGST; PracBridge side built 2026-11-15, Sai)

PracBridge's desktop agent syncs Tally on client and staff PCs into PracBridge (synced data) and writes approved entries
back. Other apps never talk to a PC or to Tally; they use PracBridge's service API with a key PracBridge issues
(`cd D:\pracspherev3\PracBridge\backend; .\.venv\Scripts\python -m app.service_auth new <app> records outbox`):
- **Read** (scope `records`): `GET /api/service/companies?tenant_id=` (subscribed companies, GSTIN, `party_id`, last sync);
  `GET /api/service/companies/{id}/records?tenant_id=&record_type=&since=&names=` (groups, ledgers, stock masters, vouchers
  as Tally holds them; `deleted` rows included so the reader can remove them; `names` checks which ledgers exist).
- **Write** (scope `outbox`): `POST /api/service/outbox?tenant_id=` with `object_type` `voucher` (balanced Dr/Cr lines),
  `invoice` (items with GST), `ledger` (with GST details), `group`, `stock_group`, `unit` or `stock_item`, and a
  `source_ref` (idempotent). The write waits in PracBridge as `pending_approval`; a PracBridge manager approves it
  (maker-checker; no app writes to a client's Tally on its own). Poll `GET /api/service/outbox/{id}?tenant_id=` for
  `pushed` and Tally's `master_id`, or `failed` with Tally's message.
- PracBridge never re-sends a write the PC took without reporting; a person checks Tally and retries.
- PracSync is retired (Sai, 2026-11-15); its Tally gateway is not carried on. Consumers: PracBills (on: Accountant > Tally bridge,
  `PracBills/backend/app/services/pracbridge.py`), PracFinance (built, off until PracFinance is deployed:
  `pracfinance/.../integrations/pracbridge`, `PRACBRIDGE_ENABLED=false`), PracFinancials (read only: the trial balance, contract 27),
  PracGST (not yet).
  Detail: `PracBridge/spec/06-INTEGRATIONS.md`, `PracBridge/spec/05-SYNC-AND-WRITE-RULES.md`.

## Contract 27: PracFinancials and the apps around the statements (built 2026-11-16, Sai: "integrate this to other apps")

PracFinancials prepares a company's Schedule III statements per financial year. It reads what other apps hold, offers its
final statements to the apps that file or tax them, and keeps only ids of other apps' records. Every read is a preview a person
applies (and then saves a version or a page); nothing is copied silently. Keys are this app's own key at the other app, with
`X-Prac-Tenant`; an app with no URL is shown as "not connected", never faked.
- **Reads (PracFinancials calls):** PracBridge `GET /api/service/companies` and `.../records` (scope `records`, contract 26) for
  the trial balance from Tally (opening balances plus vouchers up to the year end; earlier P&L into "Profit and loss brought
  forward"); PracBills `GET /api/sync/businesses/{id}/trial-balance?from=&to=` (scope `books`, contract 24, new) and
  `GET /api/sync/businesses/{id}/fixed-asset-schedule?fy=` (the fixed-asset register's schedule by class for the Schedules page, 2026-11-16); PracGST
  `GET /api/sync/fy-summary?gstin=&fy=` (scope `returns`, new: GSTR-1 and 3B taxable value, 2B and 3B ITC, returns filed; working
  figures, not the portal's) for the GST reco; PracTax `GET /api/sync/26as?pan=&fy=` (scope `ais`, new: TDS / TCS rows of the
  latest 26AS import of AY fy+1) for the 26AS reco; pracROC `GET /api/int/companies?cin=&party_id=` (scope `companies`, new:
  registered office, directors with DIN, capital, members, AOC-4 / MGT-7 / ADT-1 filings; never a person's PAN, e-mail or phone).
  Since 2026-11-20 (RULE 7) the office also comes as `registered_address`, the parts in PracHub's address names (`line1`, `line2`,
  `locality`, `city`, `district`, `state_code`, `state`, `pincode`, `country`, `kind`, `is_primary`); PracFinancials reads only
  the parts. `registered_office` (printed lines) stays for older readers and is not to be parsed.
- **Writes (PracFinancials calls):** PracVault `POST /api/service/parties/{party_id}/documents` (contract 6, doc type `Audit
  Report`, folder `Financial statements`, `Idempotency-Key` `pracfinancials:<file>:v<n>`): the final version's Excel workbook,
  once per final version, by a manager; PracHub `POST /api/engagement-links` (contract 10, `record_type=working_file`, re-sent on
  every status change). Party link and merge as contract 1 (`POST /api/events/party`: `party.updated`, `party.merged`).
- **Feeds (other apps call PracFinancials):** `GET /api/sync/businesses` and `/api/sync/businesses/{id}/books-summary?fy=` (scope
  `books`, the contract-24 shape plus `statements`: version, PBT, tax, PAT, total income, the computation lines) for PracTax;
  `GET /api/sync/companies?cin=&party_id=` and `/api/sync/companies/{id}/statements?fy=` (scope `statements`, the AOC-4 items and
  totals) for pracROC. Only final versions are sent (409 `no_final_version`). PracHub contracts 15, 16 and 25 are served too
  (types `company`, `working_file`; section `statements`; client kind `company`, needs no identifier).
- **Consumers built:** PracTax books sync takes `source=pracfinancials` (`PRACFINANCIALS_URL`, `_SERVICE_KEY`; the link keeps its
  source); pracROC's annual-filing workspace shows the final statements and `POST /api/v1/annual-filings/{id}/financial-statements/import`
  writes them into its Balance Sheet and P&L (catalogue lines, re-import refused once approved or audited there).
- PracDevOps: PracFinancials `needs` PracBills, PracGST, PracTax and pracROC; PracTax and pracROC `need` PracFinancials.

## Contract 28: PracCMA and the statements around it (built 2026-11-16, Sai: "integrate it to other apps", chose statements in)

PracCMA prepares CMA data for bank loans. Its actual years come from the client's final statements and its company details
from the company master, each as a preview a person applies; it keeps only ids of other apps' records. Keys are PracCMA's own
key at the other app, with `X-Prac-Tenant`; an app with no URL is shown as "not connected", never faked.
- **Reads (PracCMA calls):** PracFinancials `GET /api/sync/companies?party_id=|cin=` and `/api/sync/companies/{id}/statements?fy=`
  (scope `statements`, contract 27; a person's own token also works, viewer there). The statements feed gained two additive
  fields for this: `ledgers` (the book ledgers mapped to each Schedule III line, before PracFinancials's own entries, so they
  need not add up to the line) and `prior` (the comparative column of the final statements, `available` false in a first year).
  pracROC `GET /api/int/companies?cin=&party_id=` (scope `companies`, contract 27's company master): name, entity type,
  registered office.
- **Mapping:** `PracCMA/backend/app/cma/statements_map.py`, one place: a default CMA row per Schedule III line, ledger names
  split a line within its own amount (GST / TDS payable to statutory liabilities, cash credit to the applicant bank, director
  loans to unsecured loans...), depreciation added back to the gross block, inventories split by ledger with opening stock =
  closing + change. Every rupee lands on one row, so PBT, PAT and the balance sheet equal the statements'; PracCMA's engine
  checks this in the preview. A year with no final version of its own comes from the next year's comparative column.
- **Writes:** none in other apps. In PracCMA a member applies chosen years (the year's whole column is replaced) and the source
  (company id, FY, final version number and fingerprint) is kept on the report (`cma_reports.imports`), with the audit log and
  an activity event (`cma_report.statements_imported`). Company details are applied through PracCMA's own company form.
- Not built (not chosen 2026-11-16): CMA exports filed in PracVault (contract 6), PracHub engagement links, search and client 360
  (contracts 10, 15, 16), billing requests (contract 10 step 3).
- PracDevOps: PracCMA `needs` PracFinancials and pracROC. Keys: `deploy-praccma-links.ps1` (repo root).

## Contract 29: expense claims (PracExpenses to PracFinance; built 2026-11-16, Sai: "build as separate app on pracsphere root"; dormant since PracFinance was retired the same day)

PracExpenses (the standalone app) keeps expense claims; PracFinance keeps the books and pays. They meet on the reimbursement
endpoint PracHRMS already uses, so PracFinance has one queue for staff claims (Payables > HRMS reimbursements).

- **Send** (PracExpenses -> PracFinance): a manager posts an approved, employee-paid expense: `POST <pracfinance>/api/int/reimbursements`,
  `X-Prac-Service-Key` = PracExpenses' key at PracFinance (PracFinance `SERVICE_KEYS` entry `pracexpenses:<sha256>:hrms`), `X-Prac-Tenant`,
  `Idempotency-Key` = the expense id (a repeat is harmless). Body as PracHRMS's: `source: "pracexpenses"`, `claim_id` (expense id),
  `employee_id`, `employee_code`, `title` ("EXP/2026/0001 Client lunch"), `entity` (PracExpenses setting "Company name in PracFinance",
  mapped by `PRACFINANCE_HRMS_ENTITY_MAP`, else `PRACFINANCE_HRMS_LEGAL_ENTITY_ID`), `total`, one line `{spent_on, amount, gst_amount,
  description: "<category> / <ledger>: <title>"}`. Answer `{finance_ref, status, id}`; the expense becomes `posted` with the finance ref.
  PracFinance never pays by itself: an accountant records the payment there.
- **Paid** (PracFinance -> PracExpenses): when the accountant pays it, PracFinance's callback outbox sends
  `POST <pracexpenses>/api/int/finance/claims/{expense id}/paid` `{finance_ref, amount, paid_on, reference}` with its key at PracExpenses
  (PracExpenses `SERVICE_KEYS` entry `pracfinance:<sha256>:finance`; PracFinance settings `PRACFINANCE_EXPENSES_URL`,
  `PRACFINANCE_EXPENSES_SERVICE_KEY`). The callback is routed by the posting's caller: `pracexpenses` here, anything else to PracHRMS as
  before. The amount must equal the expense total; a repeat changes nothing; the expense becomes `paid` (paid via PracFinance).
- **Not sent**: company-paid expenses (paid on approval; they reach the books from the card or bank statement in PracFinance), drafts,
  submitted or refused ones. Without `FINANCE_URL` / `FINANCE_SERVICE_KEY` PracExpenses is not linked and records payments itself (Pay).
- Verified 2026-11-16 on PostgreSQL with both APIs running: sent (202, `pending_payment`), paid in PracFinance, callback 200, shown Paid.

## Folder layout to create for each app (all apps identical)

```
<App>/
  README.md  CLAUDE.md  AGENT.md
  ai-context/00-project-summary.md 01-architecture-map.md 02-domain-glossary.md 03-status-and-known-gaps.md 04-decisions-log.md
  spec/00-SPEC-INDEX.md 01-PRODUCT-OVERVIEW.md 02-FUNCTIONAL-REQUIREMENTS.md 03-DATA-MODEL.md 04-API-SURFACE.md
       05-<APP-SPECIFIC-RULES>.md 06-INTEGRATIONS.md 07-NON-FUNCTIONAL.md 08-ACCEPTANCE-CRITERIA.md 09-OPEN-QUESTIONS.md
  docs/architecture.md setup.md authentication.md data-model.md api-reference.md runbook.md testing.md
  backend/app/routers/.gitkeep  backend/app/services/.gitkeep  backend/app/models/.gitkeep  backend/alembic/versions/.gitkeep  backend/tests/.gitkeep
  frontend/src/pages/.gitkeep  frontend/src/components/.gitkeep  frontend/src/api/.gitkeep  frontend/public/.gitkeep
```

No code, no package.json, no requirements.txt yet: this is the documentation scaffold. Status of every
requirement is **PL** (Planned). Docs under `docs/` describe the intended design and say "planned" where nothing
is built.

## Writing conventions (copy from PracVault/praclegal)

- Spec index: RFC 2119 language, requirement ID prefixes per module, status labels B/P/PL, mandatory invariants.
- Functional requirements as tables `| ID | Requirement | Status |`.
- CLAUDE.md sections: scope root, ports and processes, commands (planned), layout, conventions, gotchas, then the
  exact `## HARD RULE: Stack (from repo root)` block (below). AGENT.md: scope and boundaries, layout, rules,
  verify before finishing, do not touch, then the same hard-rule block.
- Windows paths in docs (`D:\pracspherev3\<App>`), PowerShell commands.
- Agents must not commit, push or change git state unless Sai asks; no autostart or scheduled tasks; stop servers.
- Plain, direct English; no marketing language.

Hard-rule block to end CLAUDE.md and AGENT.md with (replace `<App>`):

```
## HARD RULE: Stack (from repo root)

- This app (`<App>`) must have its own Python (FastAPI) backend and its own database. Never add Go, Node, or Next.js API code.
- Its frontend must be Vite (React + TypeScript). Never add Next.js or another frontend framework.
- Go is allowed only in `PracAuth` and `Prac2FA`. These are hard rules; if a task cannot be done within them, stop and ask Sai.
- Full rules: `../CLAUDE.md` at the repo root.
```

## Service keys (interim, until PracAuth issues client-credentials tokens)

- **Calling PracHub**: a key from PracHub's `service_clients`, scopes `parties:read`, `parties:write`,
  `events:write`, `search:read`, `engagements:read`, `engagements:write` (contract 10), `messages:send`, `messages:read`,
  `comms:provider` (contract 11, P1-06), `notices:read`, `notices:write` (contract 12, P1-04), `governance:read` (contract 13,
  P1-09), `compliance:read`, `compliance:write` (contract 14, P1-07). A key not bound to one firm must send `X-Prac-Tenant`, or PracHub answers 400
  `tenant_required`; every app sends it (the event's own `tenant_id`, else `PRACAUTH_TENANT_ID`, else the slug).
- **Calling another app**: `X-Prac-Service-Key`, checked against that app's `SERVICE_KEYS`, stored as hashes:
  `<caller>:<sha256 hex of key>:<scope>|<scope>;<caller2>:...` (entries separated by `;`). Make one with
  `python -m app.service_auth new <caller> <scope>`. Scopes in use: `events` (PracHub webhooks), `portal`
  payroll journals and reimbursements), `engagements` (pracworkos and pracROC receiving PracHub "Start work", contract 10),
  `billing` (PracFinance receiving billing requests, contract 10), `books` (PracBills books feed read by PracGST, PracTDS and PracTax, contract 24).
  (PracClientPortal feeds), `governance` (PracHub retention and purge calls, contract 13, P1-09), `staff` (PracHRMS staff API and availability feed, contracts 7 and 17), `labour` and `labour_identifiers` (PracHRMS labour-compliance feed, contract "Labour-compliance feed (gap1 P2-06)"), `hrms` (pracworkos receiving PracHRMS reads of approved hours and capacity load, contract 17), `finance` (PracHRMS and PracExpenses claims paid by PracFinance, contract 29), `hrms` (PracFinance receiving PracHRMS
- Keys and their hashes live only in the git-ignored `.env.docker`.

## Implementation status (2026-10-28, evening)

| App | 1 Party link | 1 Webhook | 2 Events | 3 Manifest | 5 Portal feeds | 6 Files to PracVault |
|---|---|---|---|---|---|---|
| PracHub | owner | sends | receives | yes | n/a | n/a |
| PracDraftDesk | yes | yes | yes | yes | yes | yes |
| PracClientPortal | yes | yes | yes | yes | n/a | n/a (uploads via the vault feed) |
| PracAudit | yes | yes | yes | yes | yes | yes |
| PracHRMS | yes | yes | yes | yes | n/a | n/a (payslips stay in PracHRMS) |
| PracTax | yes | yes | yes | yes | yes | no |
| PracVault | yes | yes | yes | yes | yes | owner |
| PracSupport | yes | yes | yes | yes | yes | no |
| PracGST | yes (several GSTINs per party) | yes | yes | yes | yes | yes (return acknowledgements) |
| pracROC | yes (companies/LLPs) | yes | yes | yes | yes (filings, calendar) | no |
| pracfinance (retired 2026-11-16) | yes (billing customers, several per party) | yes | yes | yes | yes (invoices, receipts) | no |
| pracworkos | yes (office clients) | yes | yes | yes | n/a | n/a |
| praclegal | yes (client_party_links table) | yes | yes | yes | yes (matters) | no |
| Praclead | yes (converted leads) | yes | yes | yes | n/a | n/a |
| PracSync (retired 2026-11-15) | no (Tally companies have no identifier yet) | no | yes | yes | n/a | n/a |
| PracWebTools | n/a (no sign-in or tenancy) | n/a | no | yes | n/a | n/a |
| PracLicenses | yes (licence holders) | yes | yes | yes | yes (licences) | no (certificate PracVault id recorded on the licence) |
| PracTDS, PracFEMA, PracIPR | yes | yes | yes | yes | yes (gap1 P1-03: TDS statements, FEMA filings, trademarks and IP matters, calendars; party shared by staff) | no |

Order agreed with Sai: PracTax, PracGST, PracVault, pracROC, then the rest. Every client-portal source in
PracClientPortal `spec/06-INTEGRATIONS.md` section 4 now has a feed. Staff linking (and, where the app has it, portal-sharing)
screens exist in pracROC, pracfinance, pracworkos and Praclead. praclegal stays API only until its frontend moves to
Vite (Sai, 2026-10-28: no new screens in the Next.js frontend).

Contract 10 (engagements, 2026-11-04): PracHub is the owner and serves the API. Lifecycle adoption (gap1 P1-02, branch
`gap1/p1-02`, pending deploy): Praclead (deal won), pracworkos (jobs, billing item), pracROC (work orders, close), pracfinance
(billing requests, draft invoices, invoice links). P1-03 (2026-11-04): PracVault registers
document requests that carry an `engagement_id` (`record_type=document_request`).

Ownership contracts 18-21 (gap1 P1-05, branch `gap1/p1-05`, pending deploy): DSC register in pracROC (PracAudit reads it),
invoices only in pracfinance (pracROC billing requests), PracSupport ticket <-> pracworkos job link, GST and books of record
(PracHub setting; pracfinance and PracSync guards).
