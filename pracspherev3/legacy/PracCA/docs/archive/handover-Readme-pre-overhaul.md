# Archived handover (pre docs overhaul)

> Frozen copy of the former root Readme.md before the Aug 2026 restructure. Prefer the live `docs/` tree.

---

# Pracsphere — Project Handover Document

> **Last scanned:** 31 July 2026 — Audits Phase 1–2 core + prior Jul work retained; **tools hub catalog activation** (~**125 active** tools across 14 categories in `toolsRegistry.ts`): PDF basic ops + duplex/scan/PDF-A, banking (HDFC/ICICI/Axis + universal), accounting/TDS/payroll/registrations/legal/compliance helpers, Nivah GST workspace, conversions router (`ocr/image-to-text`, Word→PDF, `convert`, court-filing optimise, `bank-statements/extract`); pybackend routers: `pdf_basic_tools`, `conversions`, `income_tax`, `document_pack`. Deep docs: [PracWebTools/README.md](PracWebTools/README.md). Distinct from system **Audit Logs**. Shortcut **G then 3**. **Purpose:** Complete reference for developers and AI assistants. **Extended detail:** [aboutProjectDetailed.md](aboutProjectDetailed.md).

---

## 0. AI briefing (load this first)

Use this section when briefing Claude (or any assistant) about the repo. The rest of this file is the long handover (APIs, tables, screens).

### One-line definition

**Pracsphere** is an India-focused **practice-management CRM** for CA / tax / CS / professional-services firms: clients, compliance work, audit engagements, billing, HRMS, documents, mail/chat, client portal, and internal PDF/GST/bank tools.

### How the system is split

| Piece | Path | Role | Default port |
|-------|------|------|--------------|
| **Go API** | `backend/` | Source of truth for CRM, HRMS, billing, portal, system admin | `8000` / `8080` |
| **Staff CRM** | `frontend/` | Main product UI (React 19 + Ant Design + Vite) | `5173` |
| **Client Portal** | `clientPortal/` | Client-facing SPA | `5174` |
| **Tools hub** | `PracWebTools/toolsFrontend` + `PracWebTools/pybackend` | Standalone practice tools (~125 active: PDF/OCR/GST/banking/TDS/payroll/legal/…) + Tauri desktop | `4000` + `8100` |
| **Cockpit** | `cockpit/` | Server/admin desktop (Tauri) | Vite / Tauri |
| **Desktop CRM** | `frontend/src-tauri/` | Thin Tauri shell over staff CRM (remote Go API) | N/A |
| **Staff mobile** | `mobileapps/pracca/` | Expo staff companion (attendance, expenses, tasks) — path must stay lowercase `pracca` | Expo / EAS |

The Go API can **proxy** selected tools via `internal/toolproxy` → `TOOLS_API_URL` (default `http://localhost:8100`). The Tools UI can also run **standalone** (Vite proxies `/api/tools` → pybackend).

### Who uses it

| Actor | How they sign in |
|-------|------------------|
| Firm staff | JWT in staff CRM (`users` / `org_users`) |
| Firm clients | Portal JWT (`client_portal_access`) |
| Platform / cockpit admins | JWT + localhost / cockpit flags for `/api/system/*`, `/api/cockpit/*` |

Multi-tenant: almost everything is scoped by **`organisation_id`**.

### Product domains (what the CRM does)

1. **Clients & compliance** — master data, GSTIN lookup, 360 view, agreements, manager portfolio  
2. **Work** — operations, tasks (list/board/dashboard), checklists, services/SOPs, automation rules  
3. **Audits** — auditor master, appointments, audit engagements, teams, milestones, programs, working papers, findings, sign-off, deliverables (Phase 1-2 core); distinct from system Audit Logs  
4. **Billing** — invoices, payments, ledger, CN/DN, aging, fee quotes, receipts  
5. **HRMS** — employees, attendance, leave, payroll, **My Expense** (`/expenses`)  
6. **Docs & comms** — vault (+ vault PDF OCR), mail client, internal chat, notifications  
7. **Portal** — client uploads, tickets, invoice view/pay  
8. **Admin** — org settings, RBAC permissions, security center, license, import/export, backups  
9. **Tools** — ~125 catalog tools (PDF/OCR/Word/spreadsheet/GST/IT/TDS/banking/accounting/compliance/payroll/registrations/legal/utilities); Phoenix + Nivah GSTR-1; SBI + HDFC/ICICI/Axis statements; PDF OCR→DOCX + basic PDF ops  

### Local run (minimal)

```bash
# Terminal A — Go API
cd backend && go run ./cmd/api

# Terminal B — Staff CRM
cd frontend && pnpm install && pnpm dev   # http://localhost:5173

# Optional — Tools (both required together)
cd PracWebTools/pybackend && .venv\Scripts\activate && python run.py   # :8100
cd PracWebTools/toolsFrontend && pnpm install && pnpm dev              # :4000
```

Staff CRM needs `VITE_DEV_API_PROXY` / Vite proxy aimed at the Go `APP_PORT`. Tools need **both** Vite `:4000` and FastAPI `:8100` or extract APIs return proxy `ECONNREFUSED` / browser 500.

### Recent work Claude should know (Jul 2026)

| Area | What changed |
|------|----------------|
| **Audits (Phase 1–2 core)** | Professional audit-engagement CRM at `/audits/*` — **not** system Audit Logs. Backend `internal/audits/` + migrations `192`–`198` (auditors, appointments, engagements, teams/milestones, **programs/procedures snapshots**, **working papers** vault-linked + lock/unlock, **findings** + carry-forward, engagement review notes, **sign-off board**, **deliverables** via DraftDesk/Approvals, **explicit portal publish**). Client Profile → **Auditors**; Client Operations → **Audits**; Client 360 `audits` slice. Board-resolution wizard on appointments. Security hardening: PUT cannot close engagements; procedure/WP paths bind to `auditId`; locked WP reopen only via unlock; `publish_portal` only for portal publish. Remaining roadmap: calendar, analytics, settings. |
| **Board meetings + DraftDesk** | Auditor board resolutions reuse `board_meetings` + DraftDesk templates (`194`). List/query fix: cast integer `draft_id` as `::TEXT` in SELECTs (COALESCE with `''` previously 500’d the resolution wizard). |
| **Staff mobile (`pracca`)** | Expo app relocated `mobile/` → `mobileapps/pracca/` (keep **lowercase** path for EAS). v1: login/org switch, attendance punch, My Expense, tasks, clients (read), notifications poll. See `mobileapps/pracca/README.md`. |
| **My Expense grid** | `/expenses/new` — spreadsheet entry via `react-datasheet-grid` (copy/paste, range fill, 50 starter rows). Columns include type, subcategory (+ add), date, title, amount, paid by, client, matter, task, service, description, attachment; per-row delete/insert. Submit only rows with amount > 0. Form entry remains at `/expenses/add`. |
| **Expense persistence** | Claim fields: `subcategory`, `paid_by`, `matter_id`, `task_id`, `service_id`; settings list `expenseSubcategories`; migrations `189`–`191`. |
| **Tools frontend revamp** | `PracWebTools/toolsFrontend` — unified tool registry, AppShell (header/sidebar/mobile nav), spreadsheet workspace; Jobs UI local metadata. Phoenix/Tally GSTR-1 full rates + POS tax split. Details: [PracWebTools/README.md](PracWebTools/README.md). |
| **Tools catalog activation (31 Jul)** | Registry ~**125 active** across 14 categories (was Coming Soon / Backend Needed stubs). New/expanded: PDF merge–redact–PDF/A via `pdf_basic_tools`; HDFC/ICICI/Axis + universal bank extractors; accounting (invoice extract, Tally XML); TDS (return validator, challan matcher, Form 16/16A prep); payroll (salary register, PF ECR, ESI); registrations (GST/PAN/Udyam/DSC); legal notice + court-filing PDF optimiser; MCA master data; Nivah GST workspace; image OCR / Word→PDF / file convert. |
| **Tools pybackend conversions** | Router `conversions.py` + `bank_statement_extractors.py`: `POST /api/tools/ocr/image-to-text`, `/word/docx-to-pdf`, `/convert`, `/pdf-tools/court-filing-optimise`, `/bank-statements/extract`. Also `income_tax`, `document_pack`, full `pdf_basic_tools` suite. |
| **Tools Vite host / branding** | Dev server allows reverse-proxy Host `tools.db2.in` (`server.allowedHosts` — Vite 6 otherwise returns 403) and CORS origins for `tools.db2.in` + localhost `:4000`. Favicons: `public/favicon.ico` + `public/favicon.svg` (wired in `index.html`). |
| **Backend ops** | `.env.example` cleaned; assorted repository/SQL stability fixes (seeds, SLA, webassets, workflows). Restart API after Audits/board-meetings code changes — `go run` does not hot-reload. |
| **PracLegal (sibling)** | Petitions / writ-part workspace, running-index editor upgrades, advocates workspace pages under `praclegal/` — only when the task targets PracLegal. |

### Mental model for code changes

- **Staff CRM feature** → usually `frontend/src/pages|api|config` + `backend/internal/<domain>` + migration under `backend/platform/db/migrations/`.  
- **Permissions** → `permpkg.Protect` / `ProtectAny` on routes; keys like `hrms.expenses.view`.  
- **Audits vs Audit Logs** → `audits.*` / `/audits` / `internal/audits` = professional engagements; `auditlogs.*` / `/audit-logs` / `internal/auditlogs` = system activity trail. Do not merge or rename.  
- **Tools-only PDF/GST/banking** → `PracWebTools/pybackend` + `PracWebTools/toolsFrontend` (~125 registry tools); CRM embedding uses `toolproxy` for a subset (OCR, SBI, GSTR-1, invoice extract).  
- **Do not confuse** with sibling apps in the monorepo (`praclegal/`, `pracAuto/`, `mobileapps/pracca/`) unless the task says so.  
- **Staff mobile** → `mobileapps/pracca/` only (not legacy `mobile/`).

### Where to dig next in this document

| Need | Section |
|------|---------|
| Folder map | §2 |
| Backend modules & routes | §3, §5 |
| Frontend shell / shortcuts | §4 |
| Request/response samples | §6 |
| Screens | §7 |
| Database / migrations | §8 |
| Deploy / performance | §15 |

### Quick stack reference

| Component | Stack | Port (default) |
|-----------|-------|----------------|
| **Backend** (`backend/`) | Go 1.26, `net/http`, PostgreSQL (`pgxpool`), JWT, SQL migrations | `8000` (`.env.example`) / `8080` (code fallback) |
| **Staff CRM** (`frontend/`) | React 19, TypeScript, Vite, React Router, Ant Design | `5173` |
| **Desktop CRM** (`frontend/src-tauri/`) | Tauri 2 (Rust) — thin shell over staff CRM | N/A |
| **Client Portal** (`clientPortal/`) | React + Vite (public-facing SPA) | `5174` |
| **Server Cockpit** (`cockpit/`) | React + Vite + Tauri 2 (admin desktop UI) | Vite dev |
| **Tools** (`PracWebTools/`) | FastAPI pybackend + Vite tools frontend | `8100` / `4000` |

---

## 1. Project Overview

### What this project is

**Pracsphere** is a practice-management CRM platform aimed at **Chartered Accountants, tax consultants, company secretaries, and professional services firms** in India. It combines client lifecycle management, compliance workflows, billing, HRMS, intellectual property tracking, document vault, integrated mail client (IMAP/SMTP), client portal, and internal document-processing tools (PDF OCR, GST, bank statements).

### Main purpose

- Manage **organisations** (CA firms / practices) and their **staff users**
- Maintain rich **client master data** (company/individual, GST, banking, compliance, documents)
- Run **operations**, **tasks**, **checklists**, **services**, and **billing**
- Use an integrated **mail client** (IMAP/SMTP accounts, inbox, compose, CRM linking, shared mailboxes)
- Provide a **client portal** for clients to upload documents, view tasks, and pay invoices
- Offer **HRMS** (attendance, leave, payroll, expenses) for firm employees
- Support **server administration** via Cockpit and `/api/system/*` APIs (license, logs, metrics, backups)
- Log office **visitors** with check-in and check-out at `/visitors`

### Business use case

Firms use Pracsphere to:

1. Onboard clients and track statutory compliances (GST, ROC, income tax, etc.)
2. Assign work to team members and track progress via operations/tasks/checklists
3. Raise invoices, record payments, and maintain client ledgers
4. Let clients self-serve via the portal (documents, checklists, support tickets)
5. Process bulk GST invoices and bank statements using internal tools

### Type of users / admins

| User type | Access | Auth |
|-----------|--------|------|
| **Platform user** | `users` table — signup/login to staff CRM | JWT (`Authorization: Bearer`) |
| **Org member** | `org_users` — role per organisation (`owner`, `admin`, `member`, etc.) | JWT + org-scoped permissions |
| **Cockpit admin** | `cockpit_admins` — server management UI | JWT + localhost + cockpit admin flag |
| **System admin** | Bootstrap via `/api/system/users/bootstrap-admin` | JWT + localhost for `/api/system/*` |
| **Portal client** | `client_portal_access` — external client login | Portal JWT (separate from staff JWT) |
| **HRMS employee** | Linked via `hrms_employees.org_user_id` | Staff JWT + HRMS routes |

### Current status

| Area | Status |
|------|--------|
| Core CRM (clients, orgs, operations, checklists) | **Implemented** |
| Billing (invoices, ledger, payments, CN/DN, aging, recurring, GST preview) | **Implemented** — migration `101_billing_enterprise.sql`; aging, recurring scheduler, receipt vouchers, **receipt list** (create + view drawer), payment follow-ups, invoice approval submit, invoice list CSV/XLSX/PDF export, **formatted tax invoice preview** (print / per-invoice PDF / share toolbar), **opening balance voucher** (preview + PDF / print / share), **fee quote builder** (`140_fee_quotes.sql`) |
| HRMS module | **Implemented** (large API surface) |
| **Attendance Control Center** | **Implemented (UI)** / **Partial (backend data)** — `/dashboard/attendance` tabbed workspace (`My Attendance` for all; `Team Attendance`, `Approvals`, `Monthly Summary` for HR admin/manager). 12-card KPI row, command bar, punch panel (4 work modes incl. **Field**), notice board v2 (pin/delete), calendar grid (P/A/L/HD/WO/H/WFH), payroll impact, today's table (15 cols + timeline drawer + regularize), shift/dept breakdown, live punch feed, exceptions, regularisation approve/reject, location compliance, policy snapshot, monthly summary (11 cols), pattern alerts. **16 stub handlers** + notice pin/delete in `handlers_attendance_ext.go`; live data from existing `attendance/dashboard`, punch-in/out, notices, holidays, leaves/upcoming. Frontend: `EmployeeAttendancePage.tsx`, `attendance-control-center.css` (`acc` namespace), `api/hrms/attendanceDashboard.ts`. No frontend mock data. |
| **My Expense (employee claims)** | **Implemented** — top-level navbar + app-shell tree at `/expenses` (Expense Book, **Add** `/expenses/add`, **Add (Grid)** `/expenses/new` spreadsheet, policies, reimbursements, reports); claim fields include subcategory, paid_by, matter/task/service links (migrations `189`–`191`); legacy `/hrms/expenses` redirects; HRMS APIs under `.../hrms/expenses` |
| Client portal (backend + SPA) | **Implemented** — `/api/portal/*` backend; public SPA in `clientPortal/`; staff admin at `/client-portal/*` |
| IP / trademark module | **Implemented** |
| Document vault (S3-backed) | **Implemented** — vault CRUD + **one-click PDF OCR** from vault (`103_document_ocr.sql`; Go API → `toolproxy` → pybackend; attach as `Generated/OCR` document) |
| Permissions / RBAC | **Implemented** — org-scoped `permpkg.Protect` on CRM modules; migration `076`; see `backend/docs/permission-audit.md` |
| Audit logs | **Implemented** — staff `audit_logs` + portal `portal_audit_logs`; filter/export APIs; see `backend/docs/audit-coverage.md`. **Not** the Audits engagement module |
| Tools (practice hub) | **Implemented** in `PracWebTools/` (FastAPI + Vite app shell + Tauri desktop) — ~**125 active** catalog tools; Phoenix + Nivah GSTR-1; SBI + HDFC/ICICI/Axis statements; PDF OCR + basic PDF ops (`pdf_basic_tools`); conversions / court-filing / image OCR; TDS/payroll/registrations/legal/compliance helpers (many frontend-only); Jobs UI local metadata. Deep: [PracWebTools/README.md](PracWebTools/README.md) |
| Desktop Tauri CRM | **Implemented** — connects to remote Go API; NSIS installer `Pracsphere_0.1.0_x64-setup.exe` |
| **Application shell (Office-style chrome)** | **Implemented** — `components/app-shell/`, SAP transaction config in `config/prac-gui/` + `config/sap-gui/` |
| CRM Tools launcher (`/tools/*`) | **Implemented** — PDF OCR, GSTR-1, SBI extractor, invoice extractor, **Import/Export Center** (`/tools/import`, `/tools/export`); pybackend via `toolproxy` |
| Client groups & tags UI | **Implemented** — `/clients/groups`, `/clients/tags` |
| System admin UI (`/system/*`) | **Implemented** — status, metrics (live + history chart), logs, database, **enterprise disaster recovery** (`/system/backups`), license |
| Email / SMS / WhatsApp hub | **Implemented** — message logs, templates, provider settings, test send, WhatsApp campaigns; Twilio/SMTP optional (dev log-only without credentials) |
| **Mail client** (IMAP/SMTP inbox) | **Implemented** — `internal/mailclient/`, `/communication/mail/*`, migrations `072`–`073`; header-first sync, CRM links, shared inboxes |
| **Internal chat** (team messaging) | **Implemented** — `internal/chat/`, `/communication/chat`, `/api/organisations/{orgId}/chat/*`, migrations `086`–`087`; direct/group/entity-linked threads, attachments, unread counts, in-app notifications, SSE realtime + polling fallback |
| **Reports** (8 primary categories + custom builder) | **Implemented** — preset categories with filters/export/print; advanced builder at `/reports/builder` with saved/scheduled reports (`102_report_builder.sql`; `reports.view` / `reports.export` / `reports.manage`) |
| **Visitor register** | **Implemented** — `/visitors`, `office_visitors` table, check-in/out API |
| **System metrics history** | **Implemented** — migration `083`, scheduler, `GET /api/system/metrics/history`, chart on `/system/metrics` |
| GST lookup on clients | **Implemented** — `GET .../clients/gstin-lookup` (external URL via env) |
| Bank statement / PDF extraction in main API | **Implemented (proxy)** — `internal/toolproxy` forwards to `PracWebTools/pybackend`; vault PDF OCR via `internal/documents/ocr_*` (persisted jobs + generated files) |
| **Service catalog & SOP builder** | **Implemented** — catalog dashboard, structured SOP steps, required documents, default checklist/workflow/billing mappings (`104_service_catalog_builder.sql`, `173_service_code_unique.sql`; permissions `services.view/create/update/delete`) |
| **Organisation settings (enterprise config center)** | **Implemented** — FY/timezone/currency, branding (logo upload + CRM/portal theming), invoice/document numbering (billing uses org prefix), module toggles, working days, notification defaults (`105_organisation_settings.sql`; `settings.view` / `settings.manage`) |
| Employees data model | **Resolved** — no separate `employees` table; canonical store is `hrms_employees` (migration `048`); `workflow_templates` in migration `075` |
| **Support desk** (staff + portal tickets) | **Implemented** — `113_support_desk.sql`, `/support/*`, org APIs `.../support-tickets/*`; permissions `support.view` / `support.reply` / `support.manage` |
| **Data retention & archival** | **Implemented** — `114_retention_module.sql`, `/settings/retention`, `/settings/retention/jobs`; **Partial:** restore fidelity via JSON snapshots (conflicts skipped) |
| **License / subscription enforcement** | **Partial** — `115_subscription_licensing.sql`, usage dashboard `/settings/license`, plan catalog `GET/PUT /api/system/license/plans`; module gates on HRMS/billing/AI; user/client/document limits in services |
| **Task automation rules** | **Implemented** — event + scheduled triggers, actions (task/notification/reminder/workflow), rule builder, test runs, execution log (`106_automation_rules.sql`; permissions `automation.view` / `automation.manage`) |
| **Enterprise disaster recovery** | **Implemented** — backup history, schedules, retention, manual backup (reason required), restore wizard with health gate + confirmation phrase, authenticated download (`107_system_backup_enterprise.sql`; `/system/backups`, system admin + localhost) |
| **SLA module** | **Implemented** — policies, assignments, timers, breaches, dashboard/reports, notifications (`110_sla_module.sql`; `/sla/*`; permissions `sla.view` / `sla.manage`; portal ticket SLA visibility) |
| **AI assistant** | **Implemented** — provider abstraction, mock mode default, prompt templates, action logs, assistant panel (`111_ai_module.sql`; `/settings/ai/*`; permissions `ai.view` / `ai.manage` / `ai.use`; no hardcoded OpenAI/Anthropic) |
| **Security center** | **Implemented** — dashboard, login activity, sessions, failed logins, password policy, permission history, API activity summary (`109_security_center.sql`; `/security/*`; permissions `security.view` / `security.manage`). **Partial enforcement:** 2FA foundation only; session revoke and password policy stored but not enforced at login |
| **Import / export center** | **Implemented** — 7 import types, 8 export types, dry-run preview, duplicate detection, error reports (`108_import_export_center.sql`; `/tools/import`, `/tools/export`; permissions `importexport.view` / `.import` / `.export`) |
| **Mobile / PWA readiness** | **Partial** — staff + portal PWA manifests / shell bars; native staff app at `mobileapps/pracca/` (v1.0.0 release-prepared). See [MOBILE.md](MOBILE.md) + `mobileapps/pracca/README.md` |
| **Keyboard shortcuts** | **Implemented** — `keyboardShortcuts.ts`, `KeyboardShortcutsModal`, `/settings/keyboard-shortcuts`, user bindings migration `097` |
| **Performance optimizations** | **Partial** — migrations `112`/`175` performance indexes, chat batch enrichment, mail/billing UX fixes, lazy routes, message-log server cap; report builder and message-log pagination still open (see §15.1) |
| **Client 360** | **Implemented** — permission-filtered aggregate API + `/clients/:id/360` dashboard (profile, compliance, tasks, operations, documents, billing, mail, chat, portal, support, timeline) |
| **Employee 360** | **Implemented** — permission-filtered HRMS aggregate + `/hrms/employees/:id/360` (attendance, leave, tasks, timesheets, expenses, payroll, operations, activity; canonical `hrms_employees`) |
| **Client agreements** | **Implemented** — engagement letters, retainership, renewals (`139_client_agreements.sql`; `/agreements`, `/agreements/renewals`; permissions `agreements.view` / `agreements.manage`) |
| **Audits (engagements)** | **Implemented (Phase 1–2 core)** — through working papers, findings/observations, engagement review notes + configurable sign-off, deliverables (DraftDesk + Approvals), explicit portal publish (`192`–`198`). Remaining roadmap: calendar, analytics, settings |
| **Manager portfolio** | **Implemented** — relationship-manager client portfolio grid (`GET .../clients/managers/portfolio`; `/clients/managers/portfolio`; filters by manager, branch, service, status) |
| **Public marketing site** | **Implemented** — unauthenticated landing at `/`, `/features`, `/pricing`, `/contact` (`components/public/landing/`, `PublicLayout`); auth at `/login`, `/request-access`, forgot/reset password |
| **Testing & QA** | **Implemented** — Go unit tests (85+ `_test.go` files), Vitest + Testing Library (32 frontend tests), CI in `.github/workflows/go.yml`; guide: [TESTING.md](TESTING.md) |
| **Production deployment** | **Implemented** — `ValidateForStartup()`, health/ready, auth rate limits (`TRUST_PROXY`), Docker/Nginx samples, `.env.production.example`, `HARDENING.md`; guide: [deploy/production/README.md](deploy/production/README.md) (§15.3) |
| **Task dashboard drill-downs** | **Implemented** — live metrics at `/dashboard/task` and `/tasks`; KPI/status/aging/priority/assignment/user tiles navigate to filtered task lists; hero view switcher (dashboard / board / list); list API supports `assignment`, `aging_bucket`, `is_chargeable` filters |
| **Task board (Kanban)** | **Implemented** — `GET .../tasks/board` at `/tasks/board`; columns `todo` / `in_progress` / `review`; subtasks, dependencies, attachments (`120_tasks_professional_board.sql`) |

---

## 2. Full Project Structure

```text
pracspherev3/
├── backend/                    # Go REST API (main CRM backend)
│   ├── cmd/api/                # Entry point: go run ./cmd/api
│   ├── internal/               # Domain modules (user, clients, billing, hrms, mailclient, …)
│   ├── platform/               # Shared infra (auth, db, cors, s3, middleware, mail)
│   ├── routes/routes.go        # Central route registration
│   ├── logs/                   # API log files (LOG_DIR)
│   ├── uploads/                # Local file uploads (clients, documents)
│   └── backups/                # DB backups (BACKUP_DIR) — created at runtime
├── frontend/                   # Staff CRM SPA (+ Tauri desktop wrapper)
│   ├── src/                    # React application
│   │   ├── components/app-shell/  # Office-style application shell (menu bar, ribbon, nav pane, status bar)
│   │   ├── components/sap-gui/    # Legacy SAP GUI primitives (parallel; not used by main shell)
│   │   ├── config/sap-gui/        # Departments, transaction codes, toolbar actions, route registry
│   │   ├── config/prac-gui/       # Re-exports sap-gui route helpers for app shell
│   │   ├── context/app-shell/      # AppShellContext (status, ribbon overrides, nav state)
│   │   ├── hooks/app-shell/        # useAppShell*, useAppShellClients, useAppShellMail, …
│   │   ├── pages/communication/mail/  # Mail client UI (inbox, compose, accounts, CRM links)
│   │   ├── pages/communication/chat/  # Full chat page (sidebar, threads, new conversation)
│   │   ├── components/chat/           # QuickChatWidget, ChatPopup, composer, bubbles, attachments
│   │   ├── context/chat/              # ChatProvider, polling + SSE realtime
│   │   ├── hooks/chat/                # useChat, useChatPolling, useChatRealtime, useEntityChatThread
│   │   ├── pages/employee-dashboard/  # Attendance Control Center (`/dashboard/attendance`), timesheet/sales/task tabs
│   │   │   ├── EmployeeAttendancePage.tsx
│   │   │   ├── attendance-control-center.css   # CSS namespace `acc`
│   │   │   └── components/                     # AttendanceCommandBar, TodayAttendanceTableV2, AttendanceTimelineDrawer, …
│   │   ├── pages/audits/            # Professional audit engagements (Phase 1–2 core)
│   │   ├── pages/visitors/          # Office visitor register
│   │   ├── api/audits.ts            # Audits engagement API client
│   │   ├── api/chat.ts              # Chat REST + attachment download
│   │   ├── api/mailClient.ts      # Mail client API client
│   │   ├── api/visitors.ts        # Visitor register API client
│   │   └── scripts/               # audit-route-console.mjs, generate-route-inventory.mjs
│   └── src-tauri/              # Tauri 2 desktop app (Windows installer)
├── clientPortal/               # Public client portal SPA
├── mobileapps/
│   └── pracca/                 # Expo staff mobile (lowercase path required for EAS) — see mobileapps/pracca/README.md
├── cockpit/                    # Server Cockpit admin UI (localhost)
├── PracWebTools/
│   ├── pybackend/              # FastAPI — PDF/OCR, GSTR-1, bank statements, conversions, income-tax
│   ├── toolsFrontend/          # Tools UI + app shell + ~125-tool registry (port 4000) + Tauri
│   ├── README.md               # Tools deep-dive (routes, APIs, desktop)
│   └── DESKTOP_BUILD.md        # WiX MSI / NSIS packaging
├── deploy/
│   ├── client-portal/          # Portal-only Nginx + DEPLOYMENT.md
│   ├── production/             # Docker Compose, HARDENING.md, README.md
│   └── nginx/                  # pracsphere.conf.example, proxy-params.conf
├── .env.production.example     # Root production env template (copy → backend/.env)
├── packaging/                  # Packaging scripts/assets
├── scripts/                    # build-desktop.ps1, etc.
├── testdata/                   # Sample documents for manual testing
├── .github/workflows/          # CI (go build/test, frontend build)
└── README.md                   # This file
```

### Root-level files

| File / folder | Purpose |
|---------------|---------|
| `README.md` | Project handover (this document) |
| `aboutProjectDetailed.md` | Extended handover — AppShell deep-dive, keyboard shortcuts, mail client scaffold |
| `.gitignore` | Git ignore rules |
| `package-lock.json` | Root lockfile (minimal) |
| `dist/` | Build artifacts (if present) |

### Backend folder purpose

| Path | Purpose |
|------|---------|
| `cmd/api/main.go` | HTTP server entry — loads config, DB, S3, registers routes, starts schedulers |
| `cmd/seedtasks/main.go` | Dev seed — inserts sample tasks for first organisation |
| `cmd/genlicense/main.go` | Dev utility — generates HMAC-signed license keys (`LICENSE_HMAC_SECRET` in `.env`) |
| `internal/<module>/` | One package per domain: entity, dto, repository, service, handler, routes |
| `platform/auth/` | JWT middleware, portal JWT, permission helpers |
| `platform/config/` | Environment variable accessors |
| `platform/db/` | PostgreSQL pool, migration runner |
| `platform/db/migrations/` | 114 SQL migrations (`001`–`115`; no `085`) |
| `platform/middleware/` | Request logging (`statusRecorder` forwards `http.Flusher` for SSE), panic recovery |
| `platform/s3/` | AWS S3 client for document storage |
| `platform/httputil/` | Standard JSON response envelope |
| `routes/routes.go` | Wires all module `Register*Routes` functions |

### Frontend folder purpose

| Path | Purpose |
|------|---------|
| `src/main.tsx` | React entry |
| `src/App.tsx` | Router provider, auth wrapper |
| `src/config/routes.tsx` | All route definitions; `implementedPaths` Set marks real pages vs `PlaceholderPage` |
| `src/config/navigation.ts` | Sidebar modules and sub-nav (legacy AppShell) |
| `src/config/sap-gui/departments.ts` | SAP GUI department tree (25 top-level departments, ~149 nav paths; Organisations nested under Settings) |
| `src/config/implementedRoutes.ts` | `isRouteImplemented()` — delegates to `sap-gui/implementedRoutes.ts` (command palette disabled states) |
| `src/config/sap-gui/implementedRoutes.ts` | `isShellRouteImplemented()` — shell route registry |
| `src/config/sap-gui/placeholderRoutes.ts` | Auto-wires SAP nav paths missing from `routes.tsx` |
| `src/config/toolsApp.ts` | CRM → tools frontend deep-link map (`VITE_TOOLS_APP_URL`) |
| `src/config/routePaths.ts` | Canonical path constants (`ROUTES.*`) |
| `src/api/` | HTTP clients per backend module |
| `src/pages/` | Screen components by domain |
| `src/components/` | Shared UI (layout, ui, common) |
| `src/context/AuthContext.tsx` | Session state |
| `src/hooks/` | `useOrganisation`, permission hooks, etc. |
| `src/types/` | TypeScript interfaces |
| `src-tauri/` | Desktop app (Rust + `tauri.conf.json`) |

---

## 3. Backend Scaffold

| Item | Location |
|------|----------|
| **Framework** | Go 1.26, standard library `net/http` with Go 1.22+ method+path `ServeMux` |
| **Entry file** | `backend/cmd/api/main.go` |
| **App initialization** | `main.go` → `config.Load()`, `auth.Init()`, `db.PostgresConnect()`, `s3.Connect()`, `routes.SetupRoutes()` |
| **Routes** | `backend/routes/routes.go` + `backend/internal/*/routes.go` |
| **Handlers** | `backend/internal/*/handler.go` (and sub-packages e.g. `clientportal/handlers/`) |
| **Services** | `backend/internal/*/service.go` |
| **Models / entities** | `backend/internal/*/entity.go`, `dto.go` |
| **Repositories** | `backend/internal/*/repository.go` — all SQL via `db.Pool` (`pgxpool`) |
| **Database** | `backend/platform/db/postgres.go`, migrations in `platform/db/migrations/` |
| **Middleware** | `backend/platform/middleware/` (logging, recovery), `platform/auth/` (JWT), `platform/cors/` |
| **Utilities** | `backend/platform/httputil/`, `crypto/`, `mail/`, `sms/`, `phone/`, `metrics/`, `logfile/` |
| **Config / env** | `backend/platform/config/config.go`, `backend/.env.example` |
| **Logs** | `backend/logs/` (default `LOG_DIR=./logs`) |
| **Uploads** | `backend/uploads/` — local client photos, wizard documents |
| **Temp / output** | S3 bucket for vault documents; draft exports generated on-the-fly |
| **Backups** | `backend/backups/` (default `BACKUP_DIR=./backups`) |

### Domain modules (registered in `routes/routes.go`)

`user`, `organisation`, `orgusers`, `orgsettings`, `permissions`, `clients`, `clientgroups`, `clienttags`, `enquiries`, `checklists`, `checklistassignments`, `operations`, `dashboard`, `workflows`, `services`, `servicecategories`, `ip`, `documents`, `compliance`, `tasks`, `teams`, `calendar`, `meetings`, `communication`, `chat`, `mailclient`, `billing`, `employees`, `hrms`, `reports`, `approvals`, `audits`, `auditlogs`, `notifications`, `clientportal`, `masterdata`, `search`, `shortcuts`, `visitors`, `drafts`, `toolproxy`, `automation`, `importexport`, `security`, `sla`, `retention`, `licensing`, `ai`, `cockpit`, `system`

> **Note:** `internal/leads/routes.go` exists but is **not registered** — leads are served via `enquiries` module (paths under `/enquiries` and legacy `/leads`).

---

## 4. Frontend Scaffold

| Item | Location |
|------|----------|
| **Framework** | React 19 + TypeScript + Vite 8 |
| **Entry file** | `frontend/src/main.tsx` |
| **Routes / pages** | `frontend/src/config/routes.tsx`, `frontend/src/pages/**` |
| **Components** | `frontend/src/components/` (`layout/`, `ui/`, `common/`, `settings/`) |
| **Layouts** | `AppShell`, `SettingsLayout`, `BillingLayout`, `HRMSLayout`, `TasksLayout`, `EmployeeDashboardLayout` |
| **API client** | `frontend/src/api/*.ts` — uses `platformFetch.ts` for Tauri vs browser |
| **Hooks** | `frontend/src/hooks/` |
| **Store / state** | `frontend/src/context/AuthContext.tsx` (no Redux); org selection via hooks |
| **Types** | `frontend/src/types/` |
| **Assets** | `frontend/src/assets/` |
| **Styles** | `frontend/src/App.css`, module CSS files, Ant Design |
| **Tauri** | `frontend/src-tauri/` — desktop wrapper, `capabilities/default.json`, NSIS installer |

### App shell (protected routes)

Authenticated CRM routes render inside [`components/layout/AppShell.tsx`](frontend/src/components/layout/AppShell.tsx), which wraps [`ApplicationShell`](frontend/src/components/app-shell/shell/ApplicationShell.tsx) with providers (auth, document tabs, command palette, keyboard shortcuts).

**Chrome stack (top → bottom):** Menu Bar + QAT → Go To Bar → Document Header → Ribbon → Module Tab Bar → Document Tabs → Navigation Pane + Document Area → Status Bar → **Quick Chat** bubble (when `communication.chat.view`).

Legacy [`TopMenuBar.tsx`](frontend/src/components/layout/TopMenuBar.tsx) pieces (quick create, quick-nav) are reused inside the AppShell QAT. Primary department navigation comes from `config/sap-gui/departments.ts` via **Navigation Pane**; `config/navigation.ts` feeds the command palette and legacy hints.

Unimplemented child routes render `PlaceholderPage` ("Coming soon") unless listed in `implementedPaths` in `routes.tsx`. SAP GUI nav paths not yet wired are auto-registered via `toSapGuiPlaceholderRouteObjects()` in `config/sap-gui/placeholderRoutes.ts`.

Settings sub-routes not in `settingsImplementedPaths` render `SettingsPlaceholderPage`.

### Application shell (Office-style chrome)

The staff CRM uses an **Office-style application shell** (`components/app-shell/`) over the same React routes. Code identifiers use the neutral `AppShell` namespace; docs and `aria-label`s use Microsoft Office terminology.

| Office term | Component | Path |
|-----------|-----------|------|
| Application Shell | `ApplicationShell` | `components/app-shell/shell/ApplicationShell.tsx` |
| Menu Bar | `MenuBar` | `components/app-shell/shell/MenuBar.tsx` |
| Quick Access Toolbar | `QuickAccessToolbar` | `components/app-shell/shell/QuickAccessToolbar.tsx` |
| Go To Bar | `GoToBar` | `components/app-shell/command/GoToBar.tsx` — SAP `/N` transaction entry styled like Tell Me / Name Box |
| Document Header | `DocumentHeader` | `components/app-shell/shell/DocumentHeader.tsx` |
| Ribbon | `Ribbon` | `components/app-shell/toolbar/Ribbon.tsx` |
| Document Tabs | `DocumentTabs` | `components/layout/DocumentTabs.tsx` |
| Module Tab Bar | `ModuleTabBar` | `components/layout/ModuleTabBar.tsx` |
| Navigation Pane | `NavigationPane` | `components/app-shell/navigation/NavigationPane.tsx` |
| Document Area | `<main className="app-shell-main">` | Main route content |
| Status Bar | `StatusBar` | `components/app-shell/status/StatusBar.tsx` — always-visible panes (message, org, user, env, API, route, shortcuts) |

| Layer | Path | Purpose |
|-------|------|---------|
| Context | `context/app-shell/AppShellContext.tsx` | Status message, ribbon overrides, nav collapse, page handlers |
| Hooks | `hooks/app-shell/` | `useAppShell`, `useAppShellClients`, `useAppShellMail`, … |
| SAP config | `config/sap-gui/`, `config/prac-gui/` | Departments, transaction codes, toolbar actions (unchanged folder names) |
| Styles | `components/app-shell/shell/app-shell.css` | Shell chrome (`app-shell-*` classes) |
| Layout entry | `components/layout/AppShell.tsx` | Wires `ApplicationShell` + `ModuleTabBar` + document tabs |

**27 SAP GUI departments:** dashboard, clients, enquiries, operations, billing, tasks, **expenses** (My Expense), hrms, documents, draftDesk, checklists, services, compliance, ip, calendar, meetings, communication, clientPortal, approvals, reports, **audits** (professional engagements), auditLogs (system activity), notifications, masterData, settings, system, tools.

**Organisations navigation:** Not a top-level department. Nested under **Settings → Organisations** in `config/sap-gui/departments.ts`. Org transaction codes (`ORG`, `NORG`, etc.) use `departmentId: 'settings'`. Screen breadcrumbs: `Settings → Organisations → …`.

**Mail transaction codes (Communication dept):** `MAIL` / `INBOX` → inbox, `SENT`, `DRAFTS`, `COMPOSE` (F5), `MAILACC` / `COMACC` → accounts, `MAILRULE` / `COMRUL` → rules, `COMLOG` → audit logs. See `config/sap-gui/transactionCodes.ts`.

**Audits transaction codes (Audits dept, prefix `ENGA`):** `AUDDASH`, `AUDLIST`, `AUDNEW`, `AUDPLAN`, `AUDACT`, `AUDINFO`, `AUDREV`, `AUDCOMP`, `AUDITOR`, `AUDAPT`, `AUDTEAM`, `AUDWP`, `AUDFIND`, `ENGA`. **`AUDIT` remains Staff Audit Logs** (auditLogs dept). Shortcut **G then 3** → `/audits/dashboard` (G+A = Calendar, G+L = Audit Logs).

**Chat transaction codes (Communication dept):** `CHAT`, `MSG`, `DM` → `/communication/chat` (Go To bar / SAP transaction entry). Nav item **Chat** under Communication requires `communication.chat.view`.

**Route audit script:** `frontend/scripts/audit-route-console.mjs` — Puppeteer login + visits all SAP GUI nav paths, reports console errors. Regenerate route inventory: `cd frontend && node scripts/generate-route-inventory.mjs > scripts/route-inventory.json`.

**CRM tools integration:** `/tools/*` pages run inside AppShell and call authenticated Go proxy routes (`internal/toolproxy` → `TOOLS_API_URL`, default `http://localhost:8100`). External launcher fallback: `ToolExternalFallback` + `VITE_TOOLS_APP_URL` (default `http://localhost:4000`).

### Frontend UI Navigation System

Authenticated routes only (`AppShell.tsx`). Public marketing pages (`/`, `/features`, `/pricing`, `/contact`) and auth screens (`/login`, `/request-access`, etc.) use `PublicLayout` and do not include this system.

#### Top Menu Bar

Located at [`frontend/src/components/layout/TopMenuBar.tsx`](frontend/src/components/layout/TopMenuBar.tsx) (re-exported as `Topbar` for compatibility). Provides:

- Module title and breadcrumbs (from `config/navigation.ts`)
- Global search trigger (opens command palette)
- Command palette button (Ctrl/Cmd+K)
- Quick create dropdown (Alt+N)
- Top-bar quick-nav icons
- Organisation selector, notifications, help (?), user profile, logout
- Desktop/Tauri server health indicator

#### Command Palette

[`frontend/src/components/command/CommandPalette.tsx`](frontend/src/components/command/CommandPalette.tsx) — VS Code / Spotlight-style overlay.

- **Open:** Ctrl/Cmd+K, Ctrl/Cmd+/, search button, or command button in the top bar
- **Sources:** `config/navigation.ts`, `config/quickCreateActions.ts`, `commandItems.ts`
- **Features:** filter by title/keywords/module, arrow keys, Enter to execute, Escape to close
- Shortcut labels shown per command where defined

#### Keyboard Shortcuts

Single source of truth:

| File | Purpose |
|------|---------|
| [`keyboardShortcuts.ts`](frontend/src/config/keyboardShortcuts.ts) | Registry (~150+ shortcuts, 25+ categories) |
| [`subNavShortcuts.ts`](frontend/src/config/subNavShortcuts.ts) | Tier-2 sub-navigation mnemonic table |
| [`shortcutActions.ts`](frontend/src/config/shortcutActions.ts) | Action → route mapping |
| [`useKeyboardShortcuts.ts`](frontend/src/hooks/useKeyboardShortcuts.ts) | Global key listener |
| [`ShortcutActionContext.tsx`](frontend/src/context/ShortcutActionContext.tsx) | Page + chrome handlers |
| [`ShortcutRegistrationContext.tsx`](frontend/src/context/ShortcutRegistrationContext.tsx) | Go To focus, sub-nav, quick-create refs |
| [`navShortcutHints.ts`](frontend/src/config/navShortcutHints.ts) | Sidebar + quick-nav tooltip hints |
| [`KeyboardShortcutsModal.tsx`](frontend/src/components/shortcuts/KeyboardShortcutsModal.tsx) | Searchable help modal (Shift+?) |

**Behavior:** Shortcuts are ignored while typing in inputs, textareas, selects, or Ant Design form controls — except **Ctrl+S** when the page registers a save handler. Escape closes command palette, quick create, shortcuts modal, and topmost Ant Design modal.

**Discoverability:** Sidebar nav items show `G then X` hints on hover. Status bar shows contextual shortcut for current route. Command palette shows sub-nav shortcut badges on child routes. Press **Shift+?** for searchable cheat sheet with getting-started panel.

##### Global

| Shortcut | Action |
|----------|--------|
| Ctrl/Cmd + K | Open command palette |
| Ctrl/Cmd + P | Open command palette (alias) |
| Ctrl/Cmd + / | Open command palette |
| Alt + N | Open quick create menu |
| / | Focus Go To transaction bar |
| Shift + ? | Show keyboard shortcuts help |
| Ctrl/Cmd + Shift + / | Show keyboard shortcuts help |
| Escape | Close active overlay |

##### Page actions

| Shortcut | Action |
|----------|--------|
| Ctrl/Cmd + S | Save (when page handler registered) |
| Ctrl/Cmd + F | Find / open command palette |
| F8 | Refresh current page |
| F5 | Primary "New" action for current department |
| Ctrl/Cmd + Shift + F | Toggle full screen |

##### Navigation — G then … (sidebar modules)

| Shortcut | Destination |
|----------|-------------|
| G then D | Dashboard |
| G then C | Clients |
| G then E | Enquiries / Leads |
| G then O | Operations |
| G then B | Billing |
| G then T | Tasks |
| G then H | HRMS |
| G then S | Settings |
| G then W | Workflows |
| G then K | Checklists |
| G then V | Services |
| G then I | IP |
| G then F | DraftDesk |
| G then G | Visitors |
| G then U | Documents |
| G then Y | Compliance / Filings |
| G then X | My Expense |
| G then P | Employees |
| G then A | Calendar |
| G then M | Communication |
| G then R | Reports |
| G then J | Approvals |
| G then L | Audit Logs |
| G then 3 | Audits (engagements) |
| G then Q | Client Portal |
| G then N | Notifications |
| G then Z | Master Data |
| G then 1 | Tools |
| G then 2 | System Cockpit |

##### Sub-navigation — Tier 2 (examples; full list in Shift+? modal)

| Prefix | Module | Example |
|--------|--------|---------|
| D then … | Dashboard | D→A Attendance, D→T Task |
| E then … | Enquiries | E→N New, E→F Follow-ups |
| H then … | HRMS | H→E Employees, H→P Payroll |
| U then … | Documents | U→V Vault, U→U Upload |
| M then … | Communication | M→I Inbox, M→W WhatsApp |
| J then … | Approvals | J→P Pending |
| (see modal) | All modules | 80+ sub-page bindings |

##### Quick Create — N then …

| Shortcut | Action |
|----------|--------|
| N then C | New Client |
| N then E | New Enquiry |
| N then T | New Task |
| N then I | New Invoice |
| N then D | New Document |
| N then F | New Draft |
| N then M | New Meeting |
| N then S | New Service |
| N then H | New Employee |
| N then O | Add Organisation |
| N then P | New Proforma |
| N then X | New Expense |
| N then U | Add User |

##### Billing — B then …

| Shortcut | Destination |
|----------|-------------|
| B then I | Invoices |
| B then P | Proforma |
| B then R | Receipt |
| B then L | Ledger |
| B then C | Challan |
| B then N | CN/DN |
| B then D | Billing dashboard |
| B then O | Opening balance |
| B then G | Outstanding aging |
| B then U | Recurring invoices |
| B then F | Payment follow-ups |
| B then A | Adjustment |

##### Tasks — T then …

| Shortcut | Destination |
|----------|-------------|
| T then M | My Tasks |
| T then E | Team Tasks |
| T then P | Pending Tasks |
| T then O | Overdue Tasks |
| T then C | Completed Tasks |
| T then A | Add Task |

##### Reports — R then …

| Shortcut | Destination |
|----------|-------------|
| R then B | Billing reports |
| R then T | Task reports |
| R then H | HRMS reports |
| R then E | Employee reports |
| R then L | Leads reports |
| R then C | Clients reports |
| R then F | Finance reports |

##### Tabs & overlays

| Shortcut | Action |
|----------|--------|
| Ctrl/Cmd + 1–9 | Jump to document tab by number |
| Alt + 1–9 | Switch module sub-tab |
| Alt + ← / → | Previous / next sub-tab |
| ↑ / ↓ / 1–9 / Enter | Navigate quick create menu (when open) |

##### Quick Nav — Alt + … (top bar icons)

| Shortcut | Destination |
|----------|-------------|
| Alt + W | WhatsApp |
| Alt + E | Email |
| Alt + C | Calendar |
| Alt + O | To-Do (My Tasks) |
| Alt + A | Action Center (Pending Approvals) |

##### App chrome — Ctrl/Cmd + Shift + …

| Shortcut | Action |
|----------|--------|
| Ctrl/Cmd + Shift + B | Toggle sidebar collapse |
| Ctrl/Cmd + Shift + L | Logout |
| Ctrl/Cmd + Shift + [ | Previous document tab |
| Ctrl/Cmd + Shift + ] | Next document tab |
| Ctrl/Cmd + Shift + W | Close active document tab |

#### Page Toolbar

Reusable header toolbar: [`frontend/src/components/toolbar/PageToolbar.tsx`](frontend/src/components/toolbar/PageToolbar.tsx).

Props: `title`, `subtitle`, `searchValue`, `onSearchChange`, `actions`, `secondaryActions`, `onRefresh`, `onExport`, `onImport`, `children`.

Used as a page header layer on: clients, enquiries, billing invoices, documents vault, tasks, operations, HRMS employees — without replacing module-specific filter toolbars.

#### Quick Create

Top-bar dropdown ([`QuickCreateMenu.tsx`](frontend/src/components/layout/QuickCreateMenu.tsx)) and sidebar **+ Create** menu share [`quickCreateActions.ts`](frontend/src/config/quickCreateActions.ts):

- New Client, New Enquiry, New Task, New Invoice, New Proforma, New Expense, Add User
- New Meeting, New Service, New Employee, New Draft (N then F), New Document (N then D)

Sidebar-only extras: Add Organisation (N then O), Assign Checklist *(when route is implemented)*.

#### Known TODOs

- **License gates** — extend `licensing.Protect` beyond HRMS/billing/AI where product requires module entitlements
- **Retention restore** — improve fidelity for complex entities; never auto-delete document files
- **Visitor register** — check-in/out not yet in `audit_logs`
- **SAP GUI roadmap (5)** — launchpad, meetings agenda/action items, scheduled alerts, portal audit view — see [`frontend/docs/route-inventory.md`](frontend/docs/route-inventory.md)

**RBAC status (verified 2026-06-30):** Backend org-scoped CRM routes use JWT + `permpkg.Protect` / `ProtectAny` / `RequireOrgMember` (or `licensing.Protect` where applicable). Frontend nav, quick create, command palette, ribbon, and API 403 toasts are wired. See [`backend/docs/permission-audit.md`](backend/docs/permission-audit.md).

---

## 5. All Backend API Routes

**Total registered routes: ~555** (scanned from all `**/routes.go` files; includes mail client, internal chat, communication hub, visitors, toolproxy).

### Auth legend

| Label | Meaning |
|-------|---------|
| **Public** | No authentication |
| **JWT** | `auth.RequireAuth` |
| **Permission: `key`** | JWT + org permission via `permpkg.Protect` |
| **Portal** | Portal JWT |
| **Portal public** | Public portal endpoint (login rate-limited) |
| **System** | Localhost + JWT (`/api/system/*`) |
| **System setup** | Localhost; JWT only after first admin |
| **Cockpit** | Localhost + JWT + cockpit admin |
| **Cockpit local** | Localhost only, no JWT |

### Standard response envelope

```json
{ "success": true, "message": "optional", "data": { } }
{ "success": false, "error": "human-readable message" }
```

HTTP codes: **400** invalid input · **401** unauthorized · **403** forbidden · **404** not found · **409** conflict · **500** internal error.

---

### 5.1 Health & Auth

| Method | Route | File | Auth | Purpose | Status |
|--------|-------|------|------|---------|--------|
| GET | `/health` | `routes/routes.go` | Public | Root health check | Implemented |
| POST | `/api/auth/login` | `internal/user/routes.go` | Public | Login → JWT | Implemented |
| POST | `/api/auth/forgot-password` | `internal/user/routes.go` | Public | Request password reset email | Implemented |
| POST | `/api/auth/reset-password` | `internal/user/routes.go` | Public | Reset password with token | Implemented |
| GET | `/api/auth/me` | `internal/user/routes.go` | JWT | Current user profile | Implemented |

**Note:** `Signup` service exists (`internal/user/service.go`) but **no** `POST /api/auth/signup` route is registered in `user/routes.go` (Jul 2026). Staff onboarding UI uses `/request-access` (local form). Enable signup via route + `ALLOW_PUBLIC_SIGNUP` when product requires it.

---

### 5.2 Organisations & Users

| Method | Route | File | Auth | Purpose | Status |
|--------|-------|------|------|---------|--------|
| POST | `/api/organisations` | `internal/organisation/routes.go` | Permission: `organisations.create` | Create organisation | Implemented |
| GET | `/api/organisations` | `internal/organisation/routes.go` | Permission: `organisations.view` | List organisations | Implemented |
| GET | `/api/organisations/{id}` | `internal/organisation/routes.go` | Permission: `organisations.view` | Get organisation | Implemented |
| PUT | `/api/organisations/{id}` | `internal/organisation/routes.go` | Permission: `organisations.update` | Update organisation | Implemented |
| DELETE | `/api/organisations/{id}` | `internal/organisation/routes.go` | Permission: `organisations.delete` | Delete organisation | Implemented |
| GET | `/api/organisations/{orgId}/users` | `internal/orgusers/routes.go` | Permission: `settings.view` | List org users | Implemented |
| POST | `/api/organisations/{orgId}/users` | `internal/orgusers/routes.go` | Permission: `settings.manage` | Add org user | Implemented |
| PATCH | `/api/organisations/{orgId}/users/{orgUserId}/role` | `internal/orgusers/routes.go` | Permission: `settings.manage` | Update role | Implemented |
| PATCH | `/api/organisations/{orgId}/users/{orgUserId}/status` | `internal/orgusers/routes.go` | Permission: `settings.manage` | Update status | Implemented |
| DELETE | `/api/organisations/{orgId}/users/{orgUserId}` | `internal/orgusers/routes.go` | Permission: `settings.manage` | Remove user | Implemented |
| GET | `/api/organisations/{orgId}/permissions` | `internal/permissions/routes.go` | Permission: `settings.view` | Permission matrix | Implemented |
| GET | `/api/organisations/{orgId}/permissions/me` | `internal/permissions/routes.go` | JWT | My permissions | Implemented |
| PUT | `/api/organisations/{orgId}/permissions/roles/{role}` | `internal/permissions/routes.go` | Permission: `settings.manage` | Update role permissions | Implemented |
| GET | `/api/organisations/{orgId}/users/me/team-members` | `internal/teams/routes.go` | JWT | My team members | Implemented |

#### Organisation settings — enterprise configuration center

**Status:** **Implemented** — org-scoped configuration hub backed by `organisation_settings` (migration `105`) plus phase 1–3 settings APIs in `internal/orgsettings/`. Verified: `go build ./...`, `pnpm typecheck`.

**Core firm profile** (legal entity CRUD) remains in `internal/organisation/` (`PUT /api/organisations/{id}`). **Enterprise settings** live under `/api/organisations/{orgId}/settings/*`.

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET/PUT | `.../settings` | `settings.view` / `settings.manage` | Aggregate: FY, timezone, date format, currency, email defaults, **working days**, **notification defaults** |
| GET/PUT | `.../settings/branding` | view / manage | Logo URL, primary/secondary/accent colors, invoice header/footer, portal welcome/color |
| POST/GET | `.../settings/branding/logo` | manage / view | Upload org logo (multipart) + serve (`uploads/organisations/{orgId}/`) |
| GET/PUT | `.../settings/numbering` | view / manage | Invoice + document prefix/sequence; conflict check vs issued invoices |
| GET/PUT | `.../settings/modules` | view / manage | CRM module enable/disable map (12 modules) |

**Schema (`organisation_settings`):** typed columns for FY (`financial_year_start_month`), `timezone`, `date_format`, `currency`, `invoice_prefix`, `invoice_next_number`, `document_prefix`, `document_next_number`, email defaults; JSONB for `branding`, `working_days`, `enabled_modules`, `notification_defaults`.

**Consumers:** Billing `NextInvoiceNumber` uses org prefix + atomic counter from `organisation_settings` (proforma/quotation still use `PF` prefix). SLA timer reads `working_days`. CRM shell applies branding via `useOrgBranding` (CSS vars + topbar logo). Portal loads `GET /api/portal/branding` (+ `GET /api/portal/branding/logo` for uploaded logos).

**Audit:** `settings_organisation`, `settings_branding`, `settings_numbering`, `settings_modules` entity types; per-module enable/disable logged separately.

**Frontend:** Tabbed cluster under `/settings/organisation-settings`, `/settings/branding`, `/settings/numbering`, `/settings/modules`, `/settings/working-days` — API client `frontend/src/api/organisationSettings.ts`.

**Also in `orgsettings`:** Phase 1 (`077`) branches/branding legacy table, directors, departments; Phase 2 (`078`) document types, SLA, approval flows; Phase 3 (`079`) portal/billing/security/integrations — see §18.4.

**Limitations:** Module toggles stored + audited but not route-gated (licensing is separate). Notification defaults not yet consumed by senders. Financial year not wired to compliance modules. Document numbering has no vault consumer yet. Branding stored in three places (`organisation_settings.branding`, `org_branding`, `portal_branding_settings`) — kept in sync on update.

---

### 5.3 Clients (41 routes)

Base file: `internal/clients/routes.go`

| Method | Route | Auth | Purpose |
|--------|-------|------|---------|
| POST | `/api/organisations/{orgId}/clients` | `clients.create` | Create client |
| GET | `/api/organisations/{orgId}/clients` | `clients.view` | List clients |
| GET | `/api/organisations/{orgId}/clients/gstin-lookup` | `clients.view` | GSTIN lookup (query: `gstin`) |
| GET | `/api/organisations/{orgId}/clients/{clientId}` | `clients.view` | Get client |
| PUT | `/api/organisations/{orgId}/clients/{clientId}` | `clients.update` | Update client |
| PATCH | `/api/organisations/{orgId}/clients/{clientId}/status` | `clients.update` | Update status |
| GET/PUT | `.../clients/{clientId}/tags` | view/update | Client tags |
| POST/GET/PUT/DELETE | `.../addresses`, `.../contacts`, `.../banking`, `.../compliance` | CRUD perms | Sub-resources |
| GET/PUT | `.../managers` | view/update | Relationship managers |
| GET/POST/PUT/DELETE | `.../owners` | CRUD | Related persons |
| GET/POST/PUT/DELETE | `.../signatories` | CRUD | Signatories |
| GET/PUT | `.../login-details` | view/update | Govt portal credentials (encrypted) |
| POST | `.../photo` | `clients.update` | Upload photo (multipart) |
| GET/POST/DELETE | `.../wizard-documents` | CRUD | Onboarding documents |
| GET | `.../clients/{clientId}/360` | `clients.view` | **Client 360** aggregate (module sections filtered by user permissions) |
| GET | `.../clients/managers/workload` | `clients.view` | Per-manager client counts (+ optional billing totals when `billing.view`) |
| GET | `.../clients/managers/portfolio` | `clients.view` or `reports.view` | Paginated manager portfolio (filters: `manager_id`, `status`, `branch_id`, `service_id`) |

#### Client 360 aggregate

**Status:** **Implemented** — single API returns permission-filtered client intelligence. Verified: `go test ./internal/clients/... -run Client360`, `pnpm typecheck`.

| Method | Route | Gate | Purpose |
|--------|-------|------|---------|
| GET | `.../clients/{clientId}/360` | `clients.view` | Consolidated dashboard payload |

**Always returned:** `profile`, `summary` counts (only for modules user can see), `visibility` flags, merged `timeline`.

**Module sections (omitted when user lacks permission):**

| Section | Permission required |
|---------|---------------------|
| Compliance | `compliance.view` (filings counts need same) |
| Tasks | `tasks.view` |
| Operations | `operations.view` |
| Documents | `documents.view` |
| Billing | `billing.view` |
| Mail | `communication.mail.view` |
| Chat | `communication.chat.view` |
| Portal | `clientportal.view` or `clientportal.manage` |
| Support tickets | `support.view` / `support.reply` / `support.manage` |
| Audit timeline entries | `auditlogs.view` (portal events still appear when portal visible) |

**Backend files:** `client360_entity.go`, `client360_repository.go`, `client360_service.go`, `client360_handler.go`, `client360_service_test.go`.

**Frontend:** `Client360Page.tsx` at `/clients/:clientId/360`; **Client 360** button on `ClientDetailPage`. Summary cards, module widgets, restricted-section placeholders, quick actions (task, upload, invoice, email, chat, checklist). API: `getClient360()` in `frontend/src/api/clients.ts`.

#### Manager portfolio

**Status:** **Implemented** — paginated grid of clients with primary manager, team, branch, assigned services, and optional receivables.

| Method | Route | Gate | Purpose |
|--------|-------|------|---------|
| GET | `.../clients/managers/portfolio` | `clients.view` or `reports.view` | Portfolio list (`page`, `limit`, `manager_id`, `status`, `branch_id`, `service_id`) |
| GET | `.../clients/managers/workload` | `clients.view` | Manager workload summary (`manager_id` optional) |

**Backend files:** `managers_handler.go`, `managers_repository.go`, `managers_dto.go`.

**Frontend:** `ManagerPortfolioPage.tsx` at `/clients/managers/portfolio`; API `listManagerPortfolio()` in `frontend/src/api/clients.ts`.

#### Client agreements (migration `139_client_agreements.sql`)

**Status:** **Implemented** — engagement letters, retainership, scope-of-work tracking, renewal pipeline, version history, linked services.

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../agreements` | `agreements.view` | List agreements (filters: `client_id`, `agreement_type`, `status`, `renewal_due_only`, `search`) |
| POST | `.../agreements` | `agreements.manage` | Create agreement |
| GET | `.../agreements/{id}` | `agreements.view` | Agreement detail (services, versions) |
| PUT | `.../agreements/{id}` | `agreements.manage` | Update agreement |
| PATCH | `.../agreements/{id}/status` | `agreements.manage` | Status transition |
| POST | `.../agreements/{id}/versions` | `agreements.manage` | Record version/amendment |
| GET | `.../agreements/renewals` | `agreements.view` | Renewal pipeline |

**Tables:** `client_agreements`, `agreement_versions`, `agreement_services`, `agreement_renewals`.

**Backend files:** `internal/agreements/` (`routes.go`, `repository.go`, `handler.go`, `service.go`).

**Frontend:** `AgreementsPage.tsx` (`/agreements`), `AgreementDetailPage.tsx`, `AgreementRenewalsPage.tsx` (`/agreements/renewals`); API `frontend/src/api/agreements.ts`.

#### Audits — professional engagements (migrations `192`–`198`)

**Status:** **Implemented (Phase 1–2 core)** — auditor master, appointments, engagements, team, milestones, vault document links, programs/procedures (stable engagement snapshots), working papers (prepare/review/lock/unlock, cross-refs), findings (+ carry-forward), engagement review notes, configurable sign-off board, deliverables (DraftDesk + Approvals), explicit client-portal publish, dashboard KPIs, Client Profile/Operations + Client 360 integration. **Distinct from system Audit Logs** (`/audit-logs`, `auditlogs.*`, `internal/auditlogs`).

**Naming (do not merge):**

| Concern | Audits (engagements) | Audit Logs (system) |
|---------|----------------------|---------------------|
| Paths | `/audits` | `/audit-logs` |
| Perms | `audits.*` | `auditlogs.*` |
| Backend | `internal/audits` | `internal/auditlogs` |
| Dept / prefix | `audits` / `ENGA` | `auditLogs` / `AUD` |
| Pages | `pages/audits/` | `pages/audit/` |
| T-code `AUDIT` | — | Staff Audit Logs (unchanged) |

**Reference numbering:** `AUD/{FY}/{00001}` via `audit_reference_sequences` (org + financial year).

**Permissions:** `audits.view`, `audits.create`, `audits.update`, `audits.delete`, `audits.manage_auditors`, `audits.manage_appointments`, `audits.manage_team`, `audits.manage_programs`, `audits.manage_working_papers`, `audits.manage_findings`, `audits.manage_deliverables`, `audits.publish_portal`, `audits.prepare`, `audits.review`, `audits.approve`, `audits.close`, `audits.export`, `audits.generate_resolutions`.

| Method | Route | Permission (ProtectAny) | Purpose |
|--------|-------|-------------------------|---------|
| GET | `.../audits/dashboard` | `audits.view` | Engagement KPIs |
| GET/POST | `.../audits` | view / create | List / create engagements |
| GET/PUT | `.../audits/{auditId}` | view / update | Engagement detail / update (PUT does **not** change lifecycle status) |
| PATCH | `.../audits/{auditId}/status` | update \| review \| approve \| close | Status transition (close requires mandatory sign-offs) |
| GET | `.../audits/{auditId}/timeline` | `audits.view` | Status history |
| GET/POST | `.../audits/{auditId}/team` | view / manage_team | Team members |
| PUT/DELETE | `.../audits/{auditId}/team/{memberId}` | `audits.manage_team` | Update / remove member |
| GET/POST | `.../audits/{auditId}/milestones` | view / update | Milestones |
| PATCH | `.../audits/{auditId}/milestones/{milestoneId}` | `audits.update` | Update milestone |
| POST/DELETE | `.../audits/{auditId}/documents[/{linkId}]` | `audits.update` | Link / unlink vault docs |
| GET/POST | `.../audits/{auditId}/programs…` | view / manage_programs | Engagement program snapshot assign/list |
| PUT/PATCH | `.../audits/{auditId}/procedures/{procedureId}…` | prepare / review | Procedure update / status (path `auditId` must match) |
| GET/POST/PUT/PATCH | `.../audits/{auditId}/working-papers…` | view / manage_working_papers / prepare / review / approve | WP CRUD, evidence, status, unlock, cross-refs, review notes |
| GET/POST/PUT/PATCH | `.../audits/{auditId}/findings…` | view / manage_findings | Findings, responses, evidence, carry-forward |
| GET/POST | `.../audits/{auditId}/review-notes`, `.../signoffs` | view / review / approve | Engagement review notes + sign-off board |
| GET/POST | `.../audits/{auditId}/deliverables…`, `.../portal-publications` | view / manage_deliverables / **publish_portal** | Deliverables + explicit portal publish |
| GET/POST | `.../auditors` | view / manage_auditors | Auditor master |
| GET/PUT/PATCH | `.../auditors/{auditorId}` | view / manage_auditors | Detail / update / status |
| GET/POST/PUT/DELETE | `.../auditors/{auditorId}/contacts…` | view / manage_auditors | Contacts |
| GET/POST | `.../audit-appointments` | view / manage_appointments | Appointments |
| GET/PUT/PATCH | `.../audit-appointments/{id}` | view / manage_appointments (+ approve on status) | Detail / update / status |
| POST | `.../audit-appointments/{id}/board-resolutions…` | generate_resolutions | DraftDesk board-resolution wizard APIs |
| GET | `.../clients/{clientId}/auditors` | `audits.view` | Client-scoped auditors |
| GET | `.../clients/{clientId}/audit-appointments` | `audits.view` | Client-scoped appointments |
| GET | `.../clients/{clientId}/audits` | `audits.view` | Client-scoped engagements |

**Tables (core):** `audit_reference_sequences`, `audit_auditors`, `audit_auditor_contacts`, `audit_appointments`, `audit_engagements`, `audit_engagement_team_members`, `audit_engagement_milestones`, `audit_document_links`, `audit_status_history`, plus programs/WP/findings/sign-off/deliverables/portal tables from `195`–`198`, and appointment resolution links from `194`.

**Backend files:** `internal/audits/` (`routes.go`, `handler.go`, `service.go`, `phase2_*`, `wp_*`, `program_*`, `resolution_*`, repositories, validation). Audit trail module constant `ModuleAudits = "audits"` in `internal/audit/constants.go`.

**Frontend:** `pages/audits/` — dashboard, engagements (status buckets + workspace tabs: Overview / Team / Milestones / Documents / Program / Working Papers / Findings / Review & Sign-off / Deliverables / Timeline), auditors, appointments (+ board-resolution wizard), teams, programs, working papers, findings, reviews, deliverables; API `frontend/src/api/audits.ts`; types `frontend/src/types/audits.ts`. Client tabs: `ClientAuditorsTab`, `ClientOperationsAuditsTab`. Shell: department `audits` (`ENGA`), T-codes `AUDDASH`/`AUDLIST`/`AUDNEW`/…/`AUDWP`/`AUDFIND`, shortcut **G then 3** → `/audits/dashboard`.

**Phase 2 remaining (roadmap placeholders):** `/audits/calendar`, `/audits/analytics`, `/audits/settings`. **Shipped:** programs, working papers, findings, review & sign-off, deliverables.

---

### 5.4 Documents & Uploads

Base file: `internal/documents/routes.go`

| Method | Route | Auth | Purpose |
|--------|-------|------|---------|
| GET/POST | `/api/organisations/{orgId}/documents` | `documents.*` | Vault documents |
| GET/PUT/DELETE | `.../documents/{documentId}` | `documents.*` | Document CRUD |
| POST | `.../documents/{documentId}/file` | `documents.update` | Replace file (multipart) |
| GET | `.../documents/{documentId}/download` | `documents.view` | Stream download |
| GET | `.../documents/{documentId}/download-url` | `documents.view` | Presigned S3 URL |
| GET/POST | `.../document-folders` | `documents.*` | Folder tree |
| GET/POST/... | `.../clients/{clientId}/documents` | `documents.*` | Client-scoped documents |

#### Document vault PDF OCR (migration `103_document_ocr.sql`)

**Status:** **Implemented** — one-click OCR from vault PDFs; all traffic via Go API (pybackend URL never exposed to browser). Verified: `go test ./internal/documents/...`, `pnpm typecheck`.

**Tables:** `document_processing_jobs` (local job mirror + upstream ID), `document_generated_files` (persisted DOCX linked to source document).

**Storage approach:** On first download or attach, DOCX is fetched from pybackend once via `toolproxy` and saved to org storage (local or S3). **Attach** creates a new vault document (`Category: Generated/OCR`) plus `document_versions` v1, linked via `document_generated_files.output_document_id` — source PDF version history is not modified.

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| POST | `.../documents/{documentId}/ocr-jobs` | `documents.update` | Start OCR (`mode`: `fast_ocr` \| `better_layout` \| `ai_enhanced`) |
| GET | `.../documents/{documentId}/ocr-jobs` | `documents.view` | OCR history for document (syncs in-progress jobs) |
| GET | `.../documents/ocr/jobs/{jobId}` | `documents.view` | Poll job status (canonical top-level path; avoids Go 1.22 mux conflict with `{documentId}/download-url`) |
| GET | `.../documents/ocr/jobs/{jobId}/download` | `documents.view` | Download DOCX (persists to `document_generated_files`) |
| POST | `.../documents/ocr/jobs/{jobId}/attach-result` | `documents.update` | Attach DOCX as new vault document |
| GET | `.../documents/generated-files/{fileId}/download` | `documents.view` | Download persisted generated file |

Legacy alias paths `/documents/ocr-jobs/{jobId}` (without `ocr/` segment) also work for poll/download/attach.

**Pipeline:** Vault PDF bytes → `toolproxy.StartPdfOCRFromBytes` → pybackend in-memory job → poll → download DOCX → optional attach. Max size: `TOOLS_MAX_UPLOAD_MB`. If pybackend is down: `503` with user-friendly message; vault UI does not crash.

**Audit:** `ocr_started`, `ocr_attached`, `download` on job/generated file; duplicate activity entries on source document (`EntityDocument`) for Activity tab.

**Frontend:** `DocumentOcrDrawer`, `DocumentOcrHistory` (OCR tab on detail drawer), OCR button on vault table — API `frontend/src/api/documentOcr.ts` (re-exported from `documents.ts`). Standalone hub OCR remains at `/tools/pdf-ocr` via `toolproxy` (separate path, no vault job records).

**Backend files:** `internal/documents/ocr_*.go`, `ocr_helpers_test.go`.

**Status:** Implemented (S3 when `AWS_S3_BUCKET` configured; local fallback in `uploads/`).

---

### 5.5 Billing (56 routes)

Base file: `internal/billing/routes.go` — scheduler in `internal/billing/scheduler.go` (`ProcessDueRecurringProfiles`, daily).

| Method | Route | Auth | Purpose |
|--------|-------|------|---------|
| POST/GET/PUT/DELETE | `.../invoices` | `billing.*` | Invoice CRUD |
| POST | `.../invoices/{invoiceId}/convert` | `billing.update` | Proforma → invoice |
| GET | `.../invoices/export` | `billing.view` / `reports.export` | Export CSV / XLSX / PDF (`format=csv` \| `xlsx` \| `pdf`; same list filters; up to 10k rows) |
| GET | `.../billing/dashboard` | `billing.view` | Billing dashboard |
| GET | `.../dashboard/sales` | JWT | Sales dashboard |
| GET | `.../billing/ledger` | `billing.view` | Client ledger |
| GET | `.../billing/ledger/export` | `billing.view` / `reports.export` | Ledger export |
| POST/GET | `.../payments` | `billing.*` | Payments |
| POST/GET/PATCH | `.../credit-notes`, `.../debit-notes` | `billing.*` | Credit/debit notes |
| POST/GET/PATCH | `.../opening-balances` | `billing.*` | Opening balances |
| GET | `.../opening-balances/export` | `billing.view` / `reports.export` | List XLSX export (`opening_number` filter optional) |
| GET | `.../opening-balances/{openingBalanceId}/preview` | `billing.view` | Opening balance voucher preview JSON |
| GET | `.../opening-balances/{openingBalanceId}/export` | `billing.view` / `reports.export` | Single opening balance PDF (`format=pdf`) |
| POST/GET/POST | `.../ledger-adjustments` | `billing.*` | Ledger adjustments |
| GET | `.../challans` | `billing.view` | Challans |
| GET/POST | `.../billing/reported-transactions` | `billing.*` | Reported transactions |
| GET | `.../billing/aging` | `billing.view` | Client outstanding aging (`?as_of=YYYY-MM-DD`) |
| GET | `.../billing/aging/export` | `billing.view` / `reports.export` | Aging CSV/XLSX export |
| GET | `.../billing/invoices/{invoiceId}/preview` | `billing.view` | GST-aware invoice preview (CGST/SGST/IGST split) |
| GET | `.../billing/invoices/{invoiceId}/export` | `billing.view` / `reports.export` | Single formatted tax invoice PDF (`format=pdf`) |
| POST | `.../billing/invoices/{invoiceId}/receipt` | `billing.create` | Receipt voucher generation |
| POST | `.../billing/invoices/{invoiceId}/submit-for-approval` | `billing.create` | Submit invoice to approvals inbox |
| GET/POST | `.../billing/recurring-profiles` | `billing.view` / `billing.create` | List / create recurring invoice profiles |
| PUT | `.../billing/recurring-profiles/{id}` | `billing.update` | Update recurring profile |
| PATCH | `.../billing/recurring-profiles/{id}/status` | `billing.update` | Pause / activate profile (`active` \| `paused`) |
| GET/POST | `.../billing/payment-followups` | `billing.view` / `billing.create` | List / schedule payment follow-ups |
| PATCH | `.../billing/payment-followups/{id}/status` | `billing.update` | Complete / cancel follow-up (`planned` \| `completed` \| `cancelled`) |
| GET | `.../billing/financial-controls` | `billing.view` | Pending discount approvals, write-offs, reversals |
| GET | `.../billing/write-offs`, `.../payment-reversals` | `billing.view` | Financial control lists |
| POST | `.../billing/invoices/{invoiceId}/discount-approval` | `billing.update` | Request discount approval |
| POST | `.../billing/invoices/{invoiceId}/write-off` | `billing.writeoff` | Request write-off |
| POST | `.../billing/payments/{paymentId}/reverse` | `billing.update` | Request payment reversal |
| POST | `.../billing/credit-notes/{id}/approval` | `billing.approve` / `approvals.approve` | Credit note approval |
| GET/POST | `.../billing/ledger-reconciliation` | `billing.view` / `billing.update` | Ledger reconciliation runs |
| GET/PATCH/POST | `.../billing/ledger-reconciliation/{id}`, `.../items/{itemId}/status`, `.../finalize` | `billing.*` | Reconciliation detail, item status, notes, finalize |
| GET/POST | `.../fee-quotes` | `billing.view` / `billing.create` | List / create fee quotes (estimates) |
| GET/PUT | `.../fee-quotes/{id}` | `billing.view` / `billing.update` | Get / update draft quote |
| PATCH | `.../fee-quotes/{id}/status` | `billing.update` | Status transitions + discount approval decision |
| POST | `.../fee-quotes/{id}/convert` | `billing.update` | Convert accepted quote → proforma or invoice |
| POST | `.../fee-quotes/{id}/send-email` | `billing.update` | Email quote to client (mail client integration) |

#### Fee quotes (migration `140_fee_quotes.sql`)

**Status:** **Implemented** — org-scoped fee quote / estimate builder separate from billing proforma/invoices (`fee_quotes`, `fee_quote_items`, `fee_quote_approvals`). Registered in `internal/feequotes/routes.go`.

| Table | Purpose |
|-------|---------|
| `fee_quotes` | Quote header (client, dates, status, totals, conversion link to `invoices`) |
| `fee_quote_items` | Service line items (optional `service_id`, SAC, qty, rate, discount, tax) |
| `fee_quote_approvals` | Discount approval workflow (links to `approval_requests` when threshold exceeded) |

**Statuses:** `draft` → `sent` → `accepted` \| `rejected` → `converted`. **Discount approval** auto-created when discount ≥ **10%** or **₹5000** (`DiscountApprovalPercentThreshold` / `DiscountApprovalAmountThreshold`).

**Frontend:** `FeeQuotesPage`, `FeeQuoteBuilderPage`, `FeeQuoteDetailPage` at `/billing/fee-quotes`, `/billing/fee-quotes/new`, `/billing/fee-quotes/:quoteId`; API `frontend/src/api/feeQuotes.ts`; line items use org **service catalog** (`useOrgServices` in `FeeQuoteItemsTable.tsx`). Nav: Billing → **Fee Quotes** (transaction code **BILLFQ**).

**July 2026 fixes:** (1) `GET .../fee-quotes` **500** — `quoteSelectBase` referenced non-existent `users.display_name`; creator name now `COALESCE(NULLIF(TRIM(u.username), ''), u.email, '')`; approval list uses same for requester/approver; (2) `POST .../fee-quotes` **500** after insert — `GetQuoteByID` scanned `timestamptz` `created_at`/`updated_at` into Go `string` fields; SQL now casts `::TEXT` (approvals query too). Verified: `go test ./internal/feequotes/...` (incl. `TestListQuotesLive`, `TestCreateQuoteLive`).

#### Billing enterprise (migration `101_billing_enterprise.sql`)

| Table | Purpose |
|-------|---------|
| `billing_recurring_profiles` | Recurring invoice schedules (frequency, amounts, `auto_submit_approval`) |
| `billing_payment_followups` | Payment reminder timeline per client/invoice |
| `billing_invoice_sequences` | Org-scoped invoice numbering (reserved; numbering still uses `MAX(invoice_number)` today) |
| `payments.invoice_id` | Links confirmed payments to invoices for aging |

**Aging buckets:** 0–30, 31–60, 61–90, 90+ days (days overdue from due date as of `as_of`, default today).

**Aging calculation:** `outstanding = max(0, invoice.total − sum(confirmed payments where payments.invoice_id = invoice.id))`. Includes only `invoice_type = 'invoice'` with status not in `paid|cancelled|draft|converted` and due on or before `as_of`.

**GST preview:** Taxable value = `amount − discount`; interstate (org vs client GST state codes) → IGST; intrastate → CGST/SGST 50/50 split; round-off = `total − (taxable + tax)`; amount in words via `amountInWordsINR`.

**Recurring scheduler:** Daily job generates invoices for due profiles; optional `auto_submit_approval` creates a reported transaction for the approvals module.

**Invoice numbering:** New invoices use `organisation_settings.invoice_prefix` + atomic `invoice_next_number` increment (configured at `PUT .../settings/numbering`). Proforma/quotation types still use hardcoded `PF` prefix.

**Audit:** Recurring profile creation, recurring invoice generation, and receipt voucher creation are recorded via `auditpkg.Record` (`ModuleBilling`).

**Frontend:** `BillingDashboardPage`, `BillingAgingPage`, `RecurringInvoicesPage`, `PaymentFollowupsPage`, `InvoiceListPage`, `ReceiptPage`, `LedgerPage`, `OpeningBalancePage`, `InvoicePreviewDrawer`, `OpeningBalancePreviewDrawer`, `ReceiptVoucherModal`, `CreateReceiptModal`, `ReceiptDetailDrawer` — API clients `frontend/src/api/billingDashboard.ts`, `billing.ts`, `payments.ts`, `ledger.ts`, `openingBalances.ts`; routes **`/billing/dashboard`**, `/billing/aging`, `/billing/recurring-invoices`, `/billing/payment-followups`, `/billing/invoices/*`, **`/billing/receipt`**, **`/billing/ledger`**, **`/billing/opening-balance`**; keyboard shortcuts **B→G**, **B→U**, **B→F**, **B→R**, **B→L**, **B→O**.

**Billing dashboard (`BillingDashboardPage.tsx`, `/billing/dashboard`):** FY-scoped estimated earnings, chart series, income summary, recent billing/receiving, service revenue, top outstanding clients — `GET .../billing/dashboard?from=&to=&fiscal_year_start=`. **July 2026:** dashboard SQL excludes **`draft`** and **`cancelled`** invoices from **Estimated Earnings**, chart, and `SumInvoices` totals (`dashboard.go`, `opening_balances.go`); **Recent Billing** panel lists issued invoices including **draft** (for visibility) via `RecentInvoices` (`invoice_type = 'invoice'`, excludes `cancelled` only). New invoices from **Create Invoice** now save as **`sent`** (was `draft`) so they appear in earnings immediately (`InvoicePage.tsx`). **Caveats:** metrics are scoped to **top-bar `orgId`** and selected **FY** — invoice **Branch** org must match top-bar org; proforma saves remain `draft` / `quotation` type and do not affect invoice dashboard totals.

**Invoice list (`InvoiceListPage.tsx`, `/billing/invoices/*`):** tabbed views (all / paid / pending / cancelled), filters (service, client, FY, branch), formatted tax invoice preview drawer, receipt voucher modal. **July 2026:** **Actions** column first (fixed left) with **View Invoice**; `InvoicePreviewDrawer` renders `InvoiceDocument` (shareable tax invoice layout) with toolbar — **Print** (iframe, invoice-only), **PDF** download (`GET .../billing/invoices/{id}/export?format=pdf` via `buildTaxInvoicePDF` in `invoice_preview_export.go`), **Excel** (list export filtered by invoice number), **Email** / **WhatsApp** (`invoiceDocumentActions.ts` + client contact lookup); list toolbar **Export PDF** still uses `GET .../invoices/export?format=pdf` (landscape table via `buildInvoicePDF` in `export.go`); antd 6 — `destroyOnHidden`, `App.useApp().message`. Verified: `go test ./internal/billing/... -run TestBuildTaxInvoicePDF`.

**Create invoice / proforma (`InvoicePage.tsx`, `ProformaPage.tsx`, `/billing/invoice/add`, `/billing/proforma/add`):** SAP-style section tabs via `BillingSectionTabBar` (`mode="create"` shows Header → Line Items → Tax → Payments → Notes → Attachments only). **July 2026:** client dropdown loads for selected **branch** org (not only topbar `orgId`); client load errors surfaced on field; line-item **Particular** uses org **service catalog** (`useOrgServices` / `hooks/useOrgServices.ts`) with SAC/price auto-fill from service master (replaces hardcoded service list); **Save & Next** validates current tab (`validateInvoiceFormTab`) and advances (`billingInvoiceTabNav.ts`); final **Save** creates invoice against branch org with **`status: 'sent'`** (counts on billing dashboard; pending list still includes `draft`/`sent`/`overdue`). Proforma create remains `status: 'draft'`, `invoice_type: 'quotation'`.

**Receipt list (`ReceiptPage.tsx`, `/billing/receipt`):** tabbed views (confirmed payments, cancelled, pending/approved approval queues), FY / client / branch filters, paginated table with totals. **July 2026:** toolbar **+** opens `CreateReceiptModal` (`POST .../payments` via `frontend/src/api/payments.ts`; gated on `billing.create`); row **View** opens `ReceiptDetailDrawer` (receipt number, status, client, branch, date, amount, discount, mode, reference, remarks — uses list row data, no extra GET); antd 6 — `CreateReceiptModal` / `ReceiptDetailDrawer` use `destroyOnHidden`; create success toast via `App.useApp().message`. **Note:** PDF/Excel toolbar buttons on this page remain placeholders.

**Client ledger (`LedgerPage.tsx`, `/billing/ledger`):** unified debit/credit view (opening balances, invoices, receipts, credit/debit notes, adjustments) with client / branch / FY filters, running balance, pagination, CSV/XLSX export (`GET .../billing/ledger/export`). **July 2026:** `GET .../billing/ledger` returned **500** (`could not determine data type of parameter $2`) — `fetchRawLedgerRows` passed unused `fiscal_year_start` as `$2` while SQL only used `$1`, `$3`–`$7`; fiscal year already applied via `applyFiscalYearDefaults` (`from`/`to`); removed orphan `$2` and renumbered placeholders in `ledgerUnionQuery`; `LedgerPage` uses `App.useApp().message` (not static `message`). Verified: `go test ./internal/billing/... -run TestListLedgerLive`.

**Opening balance list (`OpeningBalancePage.tsx`, `/billing/opening-balance`):** tabbed views (active / cancelled), client / branch filters, list XLSX export. **July 2026:** invoice-like **View** flow — **Actions** column first; `OpeningBalancePreviewDrawer` loads `GET .../opening-balances/{id}/preview`, renders `OpeningBalanceDocument` (voucher layout reusing `invoiceDocument.css`); toolbar — **Print** (`printOpeningBalanceDocument.tsx`), **PDF** (`GET .../opening-balances/{id}/export?format=pdf`), **Excel** (list export with `opening_number` filter), **Email** / **WhatsApp** (`openingBalanceDocumentActions.ts`); replaces basic view modal. Backend: `opening_balance_preview.go`, `opening_balance_preview_export.go`, `GetOpeningBalanceListItem`. Verified: `go test ./internal/billing/... -run TestBuildOpeningBalancePDF`.

---

### 5.6 Enquiries / Leads (22 routes)

Base file: `internal/enquiries/routes.go` — serves both `/enquiries` and legacy `/leads` paths.

| Method | Route | Purpose |
|--------|-------|---------|
| GET/POST | `.../enquiries` | List/create enquiry |
| GET/PUT/DELETE | `.../enquiries/{leadId}` | CRUD |
| PATCH | `.../enquiries/{leadId}/status` | Status update |
| POST | `.../enquiries/{leadId}/convert` | Convert to client |
| GET/POST | `.../enquiries/{leadId}/follow-ups` | Follow-ups |
| GET/POST | `.../enquiries/{leadId}/notes` | Notes |
| GET | `.../enquiries/pipeline` | Kanban pipeline (stages + cards; filters: `q`, `source`, `assigned_to`, probability/revenue/date range) |
| GET | `.../enquiries/analytics` | Pipeline analytics summary (`enquiries.view` or `reports.view`) |
| GET | `.../enquiries/lost-reasons` | Lost-reason breakdown (`enquiries.view` or `reports.view`) |
| PATCH | `.../enquiries/{leadId}/stage` | Move enquiry between pipeline stages |
| PATCH | `.../enquiries/{leadId}/score` | Update lead score |
| *(same patterns under `/leads`)* | | Legacy alias |

**Frontend:** `EnquiryDetailPage.tsx` — status pipeline, convert-to-client (`ConvertEnquiryModal.tsx`), mail/chat/notes tabs. **Sales pipeline:** `LeadPipelinePage.tsx` (kanban board, stage filters, overdue KPI). **Analytics:** `LeadAnalyticsPage.tsx` (conversion funnel, lost reasons, revenue metrics). **July 2026:** convert modal `destroyOnHidden`; post-convert onboarding prompt uses `App.useApp().modal.confirm` (not static `Modal.confirm`); pipeline page crash when empty columns returned `"items": null` — backend now emits `[]`; frontend normalizes `stage.items ?? []`; overdue `Statistic` uses `styles.content` not deprecated `valueStyle`; **Discussion** tab reload loop fixed (`participantUserIds` stable key in `useEntityChatThread`, `onUnreadChange` ref in `LinkedChatPanel`); embedded chat `Alert` `message`→`title`, `ChatHeader` participants row `<p>`→`<div>` (invalid `<div>` inside `<p>` hydration warning).

#### Entity notes (shared CRM panel)

**Status:** **Implemented** — org-scoped internal notes on clients, tasks, enquiries, and other entities via `EntityNotesPanel.tsx`.

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../notes` | `notes.view` | List by `entity_type` + `entity_id` (e.g. `enquiry`, `task`, `client`) |
| POST | `.../notes` | `notes.create` | Create note (`body`, `visibility`) |
| PUT | `.../notes/{noteId}` | `notes.update` | Update note |
| DELETE | `.../notes/{noteId}` | `notes.update` | Delete note |

**Backend:** `internal/notes/repository.go`, `routes.go`, `handler.go` — author display via `COALESCE(NULLIF(TRIM(u.username), ''), u.email, '')` (no `users.display_name`).

**July 2026 fixes:** (1) `GET .../notes` **500** — removed invalid `cu.display_name` / `uu.display_name` from list/get SQL; (2) `POST`/`PUT .../notes` **500** — `CreateNote`/`UpdateNote` no longer use `RETURNING` with joined `noteSelectColumns` (missing `FROM`/`JOIN`); insert/update returns `id` then reloads via `GetNoteByID`; (3) @mention user lookup — `ListOrgUsernames` joins `org_users` (not non-existent `organisation_users`); (4) `EntityNotesPanel` antd 6 — `List`→`Flex`, `Space direction`→`orientation`, `onDropdownVisibleChange`→`onOpenChange`. Verified: `go test ./internal/notes/...` (incl. `TestListNotesLive`, `TestCreateAndListNoteLive`).

---

### 5.7 Operations, Checklists, Tasks, Services

| Module | Routes | File | Auth |
|--------|--------|------|------|
| Operations | 7 | `internal/operations/routes.go` | `operations.*` permissions |
| Checklists | 9 | `internal/checklists/routes.go` | `checklists.*` |
| Checklist assignments | 5 | `internal/checklistassignments/routes.go` | JWT |
| Tasks | 9 | `internal/tasks/routes.go` | JWT |
| Services | 29 | `internal/services/routes.go` | `services.view/create/update/delete` — catalog, SOP steps, required docs, mappings, subtasks, wiki SOP |
| Service categories | 5 | `internal/servicecategories/routes.go` | Same `services.*` permissions |
| Workflows | 6 | `internal/workflows/routes.go` | JWT — `GET/POST/PUT/DELETE /api/organisations/{orgId}/workflow-templates`, `POST .../{templateId}/duplicate` |
| **Automation rules** | **10** | `internal/automation/routes.go` | `automation.view` / `automation.manage` — see §5.7 (Task automation rules) |
| **SLA monitoring** | **7** | `internal/sla/routes.go` | `sla.view` / `sla.manage` — see §5.19 (SLA and service delivery tracking) |
| **AI assistant** | **8** | `internal/ai/routes.go` | `ai.view` / `ai.manage` / `ai.use` — see §5.20 (AI Assistant foundation) |
| Dashboard | 1 | `internal/dashboard/routes.go` | JWT |

#### Task dashboard & list drill-downs

**Status:** **Implemented** — org-scoped task metrics dashboard backed by PostgreSQL aggregates (not mock data). Same UI at `/tasks` (module home) and `/dashboard/task` (employee dashboard tab via `EmployeeTaskTab`).

**Dashboard API**

| Method | Route | Permission | Query params | Purpose |
|--------|-------|------------|--------------|---------|
| GET | `.../tasks/dashboard` | `tasks.view` | `from`, `to` (FY window), `service_id` (optional), `assigned_to_user_id` (optional) | Aggregates: due buckets, chargeable split, status columns + previews, user summary, aging, priority, assignment counts, service pills |

**Scope:** Tasks in FY window — `due_date` between `from`/`to`, or `due_date` null with `created_at` in range. Active statuses exclude `completed` / `cancelled` for due/aging buckets.

**List API drill-down filters** (`GET .../tasks`) — used when dashboard tiles navigate to `/tasks/pending` or `/tasks/overdue`:

| Query param | Values | Matches dashboard widget |
|-------------|--------|--------------------------|
| `due` / `due_bucket` | `today`, `tomorrow`, `in_7_days`, `after_7_days` | Due-date KPI row |
| `overdue` + `range` | `overdue=true`, `range=up_to_7` \| `more_than_7` | Overdue KPI tiles |
| `priority` | `urgent`, `high`, `medium`, `low` | Priority count card |
| `assignment` | `unassigned`, `assigned` | Assignment summary cards / unassigned footer |
| `aging_bucket` | `more_than_60`, `days_31_60`, `days_15_30`, `days_7_14`, `less_than_7` | Pending aging card (by `created_at` age, active statuses) |
| `is_chargeable` | `true`, `false` | Chargeable / non-chargeable KPI tiles |
| `assigned_to` | user UUID | User summary row click |
| `status` | `todo`, `in_progress`, … | Status column “View all” / preview context |

**Frontend**

| Surface | Route | Components | Notes |
|---------|-------|------------|-------|
| Task dashboard | `/tasks`, `/dashboard/task` | `TaskDashboardPage.tsx`, `TaskDashboardHero`, KPI/status/aging widgets | Hero: view menu (dashboard/board/list), settings → templates, quick/full create |
| Task board | `/tasks/board` | `TaskBoardPage.tsx` | Kanban for `todo` / `in_progress` / `review` |
| Task lists | `/tasks/pending`, `/tasks/overdue`, `/tasks/my-tasks`, … | `TaskListPage.tsx` | Reads drill-down query params; filter chips in toolbar |
| Task detail | `/tasks/:id` | `TaskDetailPage.tsx` | Section tabs (details, assignment, comments, notes, discussion, …); edit form sync only when `<Form>` mounted (fixes antd `useForm` warning) |
| Quick add | Modal on dashboard | `QuickTaskAddModal.tsx` | `POST .../tasks`; “Other details” → `/tasks/add` |

**Backend files:** `internal/tasks/dashboard.go`, `dashboard_entity.go`, `dashboard_handler.go`, `filters.go` (assignment/aging/chargeable clauses); board: `board_repository.go`, `extensions_handler.go`.

**Navigation helper:** `frontend/src/pages/tasks/taskDashboardNavigation.ts` — builds filtered list URLs from dashboard widgets.

**Limitations:** Dashboard user dropdown filters metrics in-place (API refetch); report collapse tables are read-only (no export). Task board/list extensions (templates, recurring, subtasks) documented separately in `pages/tasks/`.

#### Task board (Kanban)

**Status:** **Implemented** — active tasks grouped by status for drag-style status moves from the board UI. Requires migration **`120_tasks_professional_board.sql`** (`task_subtasks`, `task_dependencies`, `task_attachments`).

| Method | Route | Permission | Query params | Purpose |
|--------|-------|------------|--------------|---------|
| GET | `.../tasks/board` | `tasks.view` | `assigned_to`, `priority`, `client_id`, `service_id`, `operation_id`, `due_from`, `due_to`, `q` | Kanban columns with enriched cards (assignee name, subtask/comment/attachment counts, overdue/due-soon/blocked flags) |

**Response:** `columns[]` with `status`, `label`, `count`, `items[]`; summary fields `total_active`, `overdue_count`, `due_soon_count`. Active tasks only (`status NOT IN ('completed','cancelled')`); max **500** cards.

**Assignee display name:** resolved via `COALESCE(NULLIF(TRIM(u.username), ''), u.email, '')` — the `users` table has **no** `display_name` column.

**Frontend:** `TaskBoardPage.tsx` — filters (assignee, priority, search), column cards, `TaskDetailDrawer.tsx` for quick view (subtasks, dependencies, attachments, comments via `TaskCommentsTimeline.tsx`; links to full `/tasks/:id`). Drawer lists and comment timeline use `Flex` + mapped rows (antd 6 deprecates `List`). **Dependency linking:** searchable `Select` populated from `listTasks` (excludes current task and already-linked tasks); no manual task ID entry.

**Backend files:** `internal/tasks/board_repository.go`, `extensions_service.go`, `extensions_handler.go` (`BoardHandler`), `extensions_entity.go` (`BoardResponse`, `BoardTaskCard`).

**Related board routes** (same migration): subtasks, dependencies (`POST` / `DELETE .../tasks/{taskId}/dependencies` — both require `tasks.update`, matching subtask delete), attachments, task templates, recurring rules — registered in `RegisterBoardRoutes`.

**July 2026 fixes:** (1) removed invalid `u.display_name` from board SQL; (2) aligned `rows.Scan` with `taskSelectColumns` to include `source_meeting_id` and `source_action_item_id` (missing columns caused **500** when tasks existed); (3) replaced deprecated antd `List` in `TaskDetailDrawer.tsx` with `Flex` (subtasks, dependencies, attachments); (4) replaced deprecated antd `List` in `TaskCommentsTimeline.tsx`; (5) `POST .../dependencies` no longer **500** on non-numeric `depends_on_task_id` — `validTaskID()` returns **400**; duplicate links map unique-constraint `23505` to **400**; (6) drawer dependency UI switched from raw ID input to task picker dropdown; (7) `DELETE .../dependencies/{id}` no longer **403** for users with `tasks.update` only — route permission aligned with `POST` (was incorrectly `tasks.delete`); (8) `TaskDetailPage.tsx` — defer `form.setFieldsValue` until edit form is mounted on Details/Assignment tabs. Verified: `go test ./internal/tasks/... -run 'TestListBoardLive|TestCreateDependency'`.

#### Service catalog & SOP builder

**Status:** **Implemented** — org-scoped service catalog with structured SOP steps, required-document mapping, and default checklist / workflow / billing-item links. Verified: `go build ./...`, `pnpm typecheck`.

Base files: `internal/services/routes.go`, `catalog_*.go`, `internal/servicecategories/routes.go`

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../services/catalog` | `services.view` | Catalog dashboard — services + category summaries; filters: `category_id`, `department`, `service_type`, `status`/`is_active`, `q` |
| GET/POST | `.../services` | `services.view` / `services.create` | List / create service |
| GET/PUT/DELETE | `.../services/{serviceId}` | `services.view` / `services.update` / `services.delete` | Service CRUD |
| GET | `.../services/{serviceId}/detail` | `services.view` | Full aggregate: pricing tiers, SOP steps, required docs, checklist/workflow/billing mappings |
| GET/POST/PUT/DELETE | `.../services/{serviceId}/sop-steps` (+ `reorder`, `{stepId}`) | `services.view` / `services.update` | Structured SOP builder steps |
| GET/POST | `.../services/{serviceId}/required-documents` | `services.view` / `services.update` | Required document list / create |
| PUT/DELETE | `.../services/{serviceId}/required-documents/{documentId}` | `services.update` | Update / delete required document |
| PUT | `.../services/{serviceId}/default-checklist` | `services.update` | Set or clear default checklist template (`checklist_template_id`; empty clears) |
| PUT | `.../services/{serviceId}/default-workflow` | `services.update` | Set or clear default workflow template |
| PUT | `.../services/{serviceId}/billing-mapping` | `services.update` | Map to org billing item (`billing_item_id`, `quantity`, `unit_price_override`; empty clears) |
| GET/POST/PUT/DELETE | `.../services/{serviceId}/subtasks` (+ `reorder`, `sync`, `{subtaskId}`) | `services.view` / `services.update` | Operational subtasks |
| GET/POST/DELETE | `.../services/{serviceId}/sop` (+ attachment download) | `services.view` / `services.update` | Legacy wiki-style SOP feed (separate from structured `sop-steps`) |
| GET/POST/PUT/DELETE | `.../service-categories` (+ `{categoryId}`) | `services.*` | Category CRUD (not duplicated in master-data categories) |

**Service model (`services` table):** `category_id`, `code`, `name`, `description`, `base_price`/`selling_price`, `tax_rate`, `estimated_duration_days`, `default_due_days`, `tat_days`, `service_type`, `department`, `is_active`, SAC/tax-group fields.

**Mappings (one default per service per type):**

| Table | Links to |
|-------|----------|
| `service_default_checklists` | `checklist_templates` |
| `service_workflow_mappings` | `workflow_templates` |
| `service_billing_mappings` | `org_master_data_items` (`item_type = 'billing_item'`) |

**Structured SOP:** `service_sop_steps` — `sort_order`, `title`, `description`, `estimated_hours`, `is_required`. Reorder via `PUT .../sop-steps/reorder` with `ordered_ids`.

**Required documents:** `service_required_documents` — `document_name`, `document_type`, `is_mandatory`, `sort_order`, `remarks`.

**Frontend:** `ServicesCatalogPage` (`/services/catalog`, `/services/pricing`), `ServiceDetailPage`, `ServiceSopBuilderPage`, `ServiceRequiredDocumentsPage`, `ServiceMappingsPage` — API client `frontend/src/api/services.ts`; category filters reuse `servicecategories` API (not master-data duplicate).

**Backend files:** `internal/services/catalog_entity.go`, `catalog_handler.go`, `catalog_service.go`, `catalog_repository.go`, `handler.go`, `service.go`, `repository.go`, `sop_*.go`, `subtask_*.go`.

**Limitations:** Legacy wiki SOP (`service_sop_entries`) coexists with structured steps; `service_pricing` tiers are read-only via `/detail` (no multi-tier CRUD API); manager/staff roles have `services.view` only (no create/update/delete).

#### Task automation rules

**Status:** **Implemented** — org-scoped rules that create tasks, assign users, send in-app notifications, create calendar reminders, add operation internal notes, or start workflow instances when CRM events occur. Verified: `go build ./...`, `go test ./internal/automation/...`, `pnpm typecheck`.

Base file: `internal/automation/routes.go` · Package: `internal/automation/`

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET/POST | `.../automation/rules` | `automation.view` / `automation.manage` | List / create rule |
| GET/PUT/DELETE | `.../automation/rules/{id}` | view / manage | Rule CRUD |
| PATCH | `.../automation/rules/{id}/status` | `automation.manage` | Enable / disable rule |
| POST | `.../automation/rules/{id}/test` | `automation.manage` | Dry-run with sample payload (logged as test run) |
| GET | `.../automation/runs` | `automation.view` | Execution log (`?rule_id=`, pagination) |
| GET | `.../automation/trigger-types` | `automation.view` | Supported trigger catalog |
| GET | `.../automation/action-types` | `automation.view` | Supported action catalog |

**Rule model (`automation_rules`):** `name`, `trigger_type`, `conditions` JSONB (key/value filters), `actions` JSONB (ordered action list), `is_active`, `created_by`.

**Triggers (8):**

| Trigger | Source |
|---------|--------|
| `client_created` | `clients/service.go` — `Dispatch` on create |
| `enquiry_converted` | `enquiries/service.go` — on convert to client |
| `checklist_assigned` | `checklistassignments/service.go` — on assign |
| `workflow_stage_completed` | `workflows/handler_instance.go` — on stage complete |
| `support_ticket_created` | `clientportal/service/ticket_service.go` — portal ticket create |
| `invoice_overdue` | Scheduler — invoices past due (last 30 days) |
| `document_expiring` | Scheduler — vault docs expiring within 30 days |
| `compliance_due_approaching` | Scheduler — filings due within 14 days |

Scheduled triggers run every **6 hours** via `automation.StartScheduler` in `cmd/api/main.go`.

**Actions (6):** `create_task`, `assign_user`, `send_notification`, `create_reminder`, `add_internal_note`, `start_workflow` (via `workflows.RegisterAutomationStarter()`).

Action titles/descriptions support **`{{field}}` templates** substituted from event payload (e.g. `{{client_name}}`, `{{client_id}}`, `{{entity_id}}`).

**Execution log (`automation_rule_runs`):** `status` (`success` / `failed` / `skipped`), `is_test`, `actions_executed` JSONB, `error_message`, trigger entity type/id.

**Safety:** Max **1** automation recursion depth (prevents loops); **5-minute dedupe** per rule + entity; max **10 actions** per rule; `Dispatch()` is async — failures logged, never block caller; action JSON validated on create/update.

**Audit:** rule created/updated/deleted, enabled/disabled, test run — module `automation`, entity `automation_rule`.

**Frontend:** `/settings/automation` (rule list), `/settings/automation/rules/new` and `/settings/automation/rules/:ruleId` (builder: trigger, conditions, actions, test modal), `/settings/automation/runs` (execution log) — API client `frontend/src/api/automation.ts`; nav in `settingsNavigation.ts`; permissions via `useCRMPermissions` (`canViewAutomation`, `canManageAutomation`).

**Backend files:** `entity.go`, `service.go`, `executor.go`, `hooks.go`, `scheduler.go`, `validation.go`, `repository.go`, `handler.go`, `routes.go`, `registry.go`, `audit.go`, `validation_test.go`.

**Limitations:** Conditions are flat key/value only (no AND/OR groups); `send_notification` is in-app only (not email/SMS); scheduled triggers re-fire on each scheduler pass unless dedupe window suppresses; `add_internal_note` requires `operation_id` in action or payload.

---

### 5.8 HRMS (81 routes)

Base file: `internal/hrms/routes.go` — prefix `/api/organisations/{orgId}/hrms/`

Includes: dashboard, employees, **Employee 360 aggregate**, **Attendance Control Center** (punch-in/out + 16 extended attendance endpoints), leaves, timesheets, grievances, approvals, expenses, payroll, hierarchy, reports, settings (departments, designations, leave types, expense categories, payroll components, work locations, document types, attendance rules), notices (incl. pin/delete), holidays.

**July 2026:** `GET .../hrms/settings` (read-only settings payload for designations etc.) now allows `hrms.view`, `hrms.employees.view`, or `hrms.settings.manage` — fixes **403** when employee list loaded designations without settings-manage permission (`HRMSEmployeeListPage`).

**Status:** Implemented.

#### Employee 360 aggregate

**Status:** **Implemented** — single API returns permission-filtered employee intelligence from canonical `hrms_employees` (no separate `employees` table). Verified: `go test ./internal/hrms/... -run Employee360`, `pnpm typecheck`.

| Method | Route | Gate | Purpose |
|--------|-------|------|---------|
| GET | `.../hrms/employees/{employeeId}/360` | `hrms.view` or `hrms.employees.view` | Consolidated Employee 360 payload |

**Always returned:** `profile` (from `hrms_employees` + reporting manager), `summary` counts (visible modules only), `visibility` flags, merged `timeline`.

**Aggregate sections (when permitted):**

| JSON key | Contents |
|----------|----------|
| `profile` | Employee code, name, department, designation, status, reporting manager, `org_user_id` |
| `summary` | Present/absent days, leave balance, active/overdue tasks, timesheet hours, pending expenses, latest net salary, active operations |
| `attendance` | Current-month summary + recent punch records |
| `leaves` | Leave balances + recent requests |
| `tasks` | Active and overdue tasks (assigned via linked user) |
| `timesheets` | Month hours, pending/approved counts, recent entries |
| `expenses` | Pending and approved expense claims |
| `payroll` | Recent payroll runs + salary structure (payroll permission only) |
| `operations` | Active ops workflows assigned to linked user |
| `activity` | Recent HRMS audit events; `timeline` merges audit + HRMS events (max 25) |

**Module sections (omitted when user lacks permission):**

| Section | Permission required |
|---------|---------------------|
| Attendance, leave, timesheets, activity | `hrms.view` or `hrms.employees.view` |
| Tasks, operations | `tasks.view`, `operations.view` (via linked `org_user_id`) |
| Expenses | `hrms.expenses.view` or `hrms.expenses.manage` |
| Payroll | `hrms.payroll.view` only |
| Activity timeline | HRMS module access; merges audit + HRMS events |

**Notes:** Employees without a linked `org_user_id` show profile and HRMS data but tasks/operations widgets may be empty. Missing employee returns `404`. Payroll and expense sections are never included without their dedicated permissions.

**Backend files:** `employee360_entity.go`, `employee360_repository.go`, `employee360_service.go`, `employee360_handler.go`, `employee360_service_test.go`.

**Frontend:** `Employee360Page.tsx` at `/hrms/employees/:employeeId/360` (legacy `/hrms/employee/:id/360` redirects). Tabs: Overview, Attendance, Tasks, Payroll, Expenses, Timesheets, Activity. **Employee 360** button on `HRMSEmployeeDetailPage`. API: `getEmployee360()` in `frontend/src/api/hrms/employees.ts`.

#### Employee expense claims (My Expense)

**Status:** **Implemented** — standalone module on the main app shell (not nested under HRMS layout). Canonical routes: `/expenses`, `/expenses/add`, `/expenses/new` (spreadsheet grid), `/expenses/policies`, `/expenses/reimbursements`, `/expenses/reports`. Legacy `/hrms/expenses` redirects to `/expenses`.

| Method | Route | Gate | Purpose |
|--------|-------|------|---------|
| GET | `.../hrms/expenses` | `hrms.view` or `hrms.expenses.view` | List expense claims (filters: status, employee, client, dates) |
| POST | `.../hrms/expenses` | `hrms.create` or `hrms.expenses.manage` | Submit expense claim (supports `subcategory`, `paid_by`, `matter_id`, `task_id`, `service_id`) |
| PATCH | `.../hrms/expenses/{expenseId}` | `hrms.update` or `approvals.approve` | Approve / reject / update claim |
| POST | `.../hrms/expenses/bulk-action` | `hrms.manage` or `approvals.approve` | Bulk approve/reject |
| GET | `.../hrms/expenses/stats` | `hrms.view` or `hrms.expenses.view` | Summary stats for filters |
| GET | `.../hrms/expenses/export` | `hrms.reports.view` or `hrms.expenses.view` | CSV export |
| GET | `.../hrms/expenses/reimbursements` | `hrms.view` or `hrms.expenses.view` | Reimbursement queue |
| PATCH | `.../hrms/expenses/{expenseId}/reimbursement-status` | `hrms.expenses.manage` | Mark reimbursed |
| GET/POST/PUT | `.../hrms/expense-policies` | view / `hrms.expenses.manage` | Policy rules |
| POST | `.../hrms/settings/expense-subcategories` | create expense / settings manage | Inline-add subcategory (grid “+”) |

**Frontend:** `pages/expenses/` — `ExpenseBookPage` (tabs: pending/approved/rejected/all; manager bulk approve), `ExpenseCreatePage` (classic form), **`ExpenseCreateGridPage`** (`/expenses/new`, `react-datasheet-grid`), `ExpensePoliciesPage`, `ExpenseReimbursementsPage`, `ExpenseReportsPage`; layout `ExpensesLayout` (pill sub-nav includes **Add (Grid)**). Shared helpers: `components/expenseRow.ts`, `components/expenseSheetColumns.tsx`, `hooks/useExpenseFormData.ts`. **Navigation:** `config/navigation.ts` module **My Expense**; app-shell tree department `expenses`; keyboard **G→X**, **N→X** (new expense). API client: `frontend/src/api/hrms/expenses.ts`, `expenseEnterprise.ts`, `settings.ts` (`createExpenseSubcategory`). License gate: `hrms` module (`LicenseModuleGate` on `/expenses/*`).

**Permissions:** Expense Book / Add — any user with linked `hrms_employees` record; Policies — `hrms.expenses.manage`; Reimbursements & Reports — `hrms.expenses.view` (or `hrms.view`).

#### Attendance Control Center

**Status:** **Implemented (UI)** / **Partial (backend data)** — full frontend at `/dashboard/attendance`; punch + dashboard use live DB; **16 new handlers** in `handlers_attendance_ext.go` return typed empty/default payloads until repository wiring.

**July 2026:** Redesigned `EmployeeAttendancePage.tsx` into tabbed **Attendance Control Center** with CSS namespace `acc` (`attendance-control-center.css`). Keyboard shortcut **D→A** (Dashboard → Attendance). HR admin / manager (`useHRMSAccess`: `isHRAdmin || isManager`) see team tabs; others see **My Attendance** only.

| Method | Route | Gate | Purpose |
|--------|-------|------|---------|
| GET | `.../attendance/dashboard` | `hrms.view` | KPI stats, today's records, punch session, notices, holidays, upcoming leaves, profile completion |
| POST | `.../attendance/punch-in` | `hrms.view` or `hrms.update` | Punch in; body `{ employee_id, location? }` — `location`: `office` \| `home` \| `client` \| `field` |
| POST | `.../attendance/punch-out` | `hrms.view` or `hrms.update` | Punch out; body `{ employee_id }` |
| GET | `.../attendance/exceptions` | `hrms.view` | Attendance exceptions list (`?date=`) — **stub** |
| GET | `.../attendance/calendar` | `hrms.view` | Monthly calendar per employee (`?employee_id=&month=&year=`) — **stub** |
| GET | `.../attendance/monthly-summary` | `hrms.view` | Extended monthly summary rows — **stub** |
| GET | `.../attendance/regularizations` | `hrms.view` | List regularisation requests — **stub** |
| POST | `.../attendance/regularizations` | `hrms.create` | Create regularisation request — **stub** |
| PATCH | `.../attendance/regularizations/{requestId}/approve` | `hrms.update` | Approve request — **stub** |
| PATCH | `.../attendance/regularizations/{requestId}/reject` | `hrms.update` | Reject request — **stub** |
| GET | `.../attendance/employees/{employeeId}/timeline` | `hrms.view` | Punch timeline for date (`?date=`) — **stub** |
| GET | `.../attendance/command-bar` | `hrms.view` | Working-day / shift / lock info (`?date=`) — **stub** (defaults working day) |
| GET | `.../attendance/shift-coverage` | `hrms.view` | Shift-wise present/absent/late/WFH — **stub** |
| GET | `.../attendance/dept-breakdown` | `hrms.view` | Department-wise attendance rate — **stub** |
| GET | `.../attendance/punch-feed` | `hrms.view` | Latest punch activity (`?date=&limit=`) — **stub** |
| GET | `.../attendance/policy` | `hrms.view` | Grace period, min hours, lock day — **stub** (sample defaults) |
| GET | `.../attendance/payroll-impact` | `hrms.view` | Payable days, LOP, OT preview — **stub** |
| GET | `.../attendance/location-compliance` | `hrms.view` | Geo radius summary (`?date=`) — **stub** |
| GET | `.../attendance/patterns` | `hrms.view` | Pattern alerts (`?month=`) — **stub** |
| PATCH | `.../notices/{noticeId}/pin` | `hrms.manage` | Toggle notice pin — **stub** |
| DELETE | `.../notices/{noticeId}` | `hrms.manage` | Delete notice — **stub** |

**Frontend tabs:**

| Tab | Visible to | Widgets |
|-----|------------|---------|
| **My Attendance** | All HRMS users | `PunchWelcomeCard`, `NoticeBoardCardV2`, `AttendanceCalendarView`, `PayrollImpactPreviewCard`, upcoming holidays & leave |
| **Team Attendance** | HR admin / manager | `AttendanceSummaryCardsExtended` (12 KPIs), `ShiftWiseCoverageCard`, `DeptWiseBreakdownTable`, `TodayAttendanceTableV2`, `LivePunchFeed` |
| **Approvals** | HR admin / manager | `AttendanceExceptionsPanel`, `RegularizationRequestsTable`, `LocationComplianceSummaryCard`, `AttendancePolicySnapshot` |
| **Monthly Summary** | HR admin / manager | `AttendanceCalendarView` (employee selector), `MonthlyAttendanceSummaryTable`, `AttendancePatternsPanel`, `PayrollImpactPreviewCard` |

**Shared chrome:** `AttendanceCommandBar` (date, department, employee, status filters; export/manage actions for admins). `AttendanceTimelineDrawer` — right drawer from today's table **Timeline** action.

**Types (`frontend/src/types/hrms.types.ts`):** `PunchWorkLocation` = `'office' \| 'home' \| 'client' \| 'field'`; `PUNCH_WORK_LOCATION_LABELS`; extended `AttendanceDashboardStats` (`present_today`, `absent_today`, `on_leave`, `wfh`, `half_day`, `missing_punch_out`, `pending_regularization`, `overtime_requests`); DTOs for timeline, exceptions, regularizations, calendar, monthly summary, command bar, shift/dept coverage, punch feed, policy, payroll impact, location compliance, patterns, `NoticeBoardItemV2`.

**API client:** `frontend/src/api/hrms/attendanceDashboard.ts` — all attendance dashboard calls; re-exported from `frontend/src/api/hrms/index.ts`.

**Backend files:** `handlers_attendance_ext.go` (new stubs), existing attendance handlers in `handlers_attendance.go` / `attendance_*.go`, routes in `routes.go`.

**Limitations:** Extended endpoints return empty arrays or placeholder defaults — UI renders empty states, not hardcoded mock rows. Regularisation create/approve/reject do not persist yet. Notice pin/delete stubs do not mutate list notices. `/hrms/attendance` admin list page remains separate from this dashboard.

---

### 5.9 IP Module (53 routes)

Base file: `internal/ip/routes.go` — trademarks, copyrights, patents, designs, renewals, objections, hearings, documents, matters, settings, import, watch codes.

**Status:** Implemented.

---

### 5.10 Communication, Calendar, Meetings, Notifications

| Module | Routes | File |
|--------|--------|------|
| Communication | 29 | `internal/communication/routes.go` — outbound messages, templates, test send, provider settings (masked), WhatsApp settings/campaigns/automation; audit via `audit_logs` |
| **Mail client** | **26** | `internal/mailclient/routes.go` — IMAP/SMTP accounts, folders, messages, send/drafts, CRM links, rules, audit |
| **Internal chat** | **14** | `internal/chat/routes.go` — org-scoped conversations, messages, attachments, unread counts, SSE events |
| Calendar | 5 | `internal/calendar/routes.go` |
| Meetings | 19 | `internal/meetings/routes.go` — meetings, agenda templates, minutes, action items |
| Notifications | 6 | `internal/notifications/routes.go` — includes **SSE** `GET .../notifications/events` (JWT via header or `?token=`; `new`, `read`, `dismiss` events) |
| GET | `/api/email-settings/status` | Global email config status |
| GET | `/api/sms-settings/status` | Global SMS config status |

**Permissions:** `communication.view`, `.create`, `.update`, `.delete` (org-scoped); WhatsApp org settings use `settings.view` / `settings.manage`

**Audit:** create/update/delete/send actions logged to `audit_logs` (`module=communication`) — filter in `/audit-logs/*` or staff audit UI.

**Staff UI (excluding mail client):** `/communication/messages`, `/communication/email-templates`, `/communication/sms-templates`, `/communication/whatsapp-settings`, `/communication/whatsapp-campaigns`, `/communication/logs`, `/communication/client-messages`, plus legacy `/communication/emails`, `/communication/sms`, `/communication/whatsapp`, `/communication/notifications`.

**Outbound message list API:** `GET /api/organisations/{orgId}/messages` — query filters `channel`, `status`, `recipient_client_id`; optional `limit` (default/cap **500**, phase 2) — response `{ items: Message[] }`, sort `created_at DESC`. Frontend: `MessageLogsListPage.tsx` passes `limit=500`.

#### 5.10.1 Mail client module

Base prefix: `/api/organisations/{orgId}/mail`

| Area | Methods | Notes |
|------|---------|-------|
| Accounts | GET/POST, GET/PATCH/DELETE `{accountId}`, POST `test`, POST `sync` | Personal, organisation-shared, or department-shared (`owner_type`); passwords never returned (`has_password` only) |
| Folders | GET `accounts/{accountId}/folders` | Synced from IMAP |
| Messages | GET list, GET `{messageId}` (lazy body fetch), PATCH `read` / `star` | Header-first list sync; body on demand |
| Send / drafts | POST `send`, POST/PATCH/DELETE `drafts/{draftId}` | SMTP send; draft storage |
| Attachments | GET list, POST `{attachmentId}/download` | Metadata in DB; download on explicit request only |
| CRM links | GET/POST `messages/{messageId}/links`, DELETE `{linkId}`, GET `linked` | Link to `client`, `enquiry`, `task`, `invoice`, `document`, `support_ticket` |
| Rules | GET/POST, GET/PUT/DELETE `rules/{ruleId}` | Rule skeleton (conditions/actions JSON) |
| Audit | GET `logs` | `message_linked`, `message_unlinked`, sync events, etc. |

**Permissions:** `communication.mail.view`, `.send`, `.manage_accounts`, `.link`, `.delete`, `.shared.view`, `.shared.manage`

**Background sync:** `mailclient.StartScheduler` in `cmd/api/main.go` — every 5–15 min per account; max 3 folders, 50 headers/folder, 30s timeout; panic recovery.

**Migrations:** `072_mail_client.sql` (tables + permissions), `073_mail_shared_inbox.sql` (shared mailbox columns + shared permissions)

**Status:** Implemented (backend + frontend UI + CRM linking panels on client/task/enquiry detail pages).

#### 5.10.2 Internal chat module

Base prefix: `/api/organisations/{orgId}/chat`

| Area | Methods | Notes |
|------|---------|-------|
| Conversations | GET list, POST create, GET `{conversationId}` | Types: `direct`, `group`, `client`, `task`, `enquiry`, `support`, `system`; direct dedup via `FindDirectConversation`; entity threads dedup via `chat_entity_links` |
| Messages | GET list, POST send, DELETE `{messageId}` | Soft delete; `last_message_at` updated on send; system messages via `CreateSystemMessage` (no client `message_type: system`) |
| Read / archive | PATCH `{conversationId}/read`, PATCH `{conversationId}/archive` | Per-participant `last_read_message_id`; unread SQL excludes own messages |
| Unread | GET `/unread-count` | Also returned as `total_unread` on list conversations |
| Attachments | POST `{conversationId}/attachments`, GET `.../attachments/{attachmentId}/download` | Max 25 MB; local `uploads/chat/` or S3 `chat/{orgId}/`; **not** document vault; no public URLs |
| Participants | POST `{conversationId}/participants` | Requires `communication.chat.manage` |
| Realtime | GET `/events` | **SSE** (Server-Sent Events); JWT via `Authorization: Bearer` or `?token=`; org + participant scoped; events: `message.new`, `message.deleted`, `conversation.read`, `unread.changed` |

**Permissions:** `communication.chat.view`, `.send`, `.manage`, `.delete` (migration `086`; seeded for owner/admin/manager/staff/viewer roles)

**Notifications:** `EmitChatMessage` in `internal/notifications/emitter.go` — category `chat`, link `/communication/chat?conversationId=…`; skips sender; 10 min body dedup

**Frontend:**

| Surface | Path / component | Notes |
|---------|------------------|-------|
| Full page | `/communication/chat` | `pages/communication/chat/` — gated by `ChatGate` + `communication.chat.view` |
| Quick chat | `QuickChatWidget` in `ApplicationShell` | Floating bubble; only when authenticated + permission; not on login/signup |
| Entity tabs | `LinkedChatPanel` | Client detail **Chat** tab, task detail, enquiry detail — `useEntityChatThread`; July 2026: stable `participantIdsKey`, unread callback ref |
| State | `ChatContext` + `useChatPolling` + `useChatRealtime` | Polling fallback (25s / 9s); slower polls when SSE connected; exponential reconnect |

**Migrations:** `086_create_chat_module.sql` (tables + permissions), `087_create_chat_attachments.sql` (`chat_attachments`)

**Status:** Implemented. **Partial:** message delete API exists; no delete button in chat UI yet. Entity-linked panels use polling only (not SSE).

---

### 5.11 Client Portal (51 routes)

Base file: `internal/clientportal/routes.go`

**Portal auth:** `POST /api/portal/auth/login` (public), `GET /api/portal/auth/me`, `POST /api/portal/auth/change-password`

**Portal resources:** dashboard, profile, onboarding, documents, checklists, tasks, payments, services, notifications, support tickets

**Staff-side portal management:** `.../portal-access` CRUD, support ticket replies under `.../clients/{clientId}/support-tickets`

**Portal SPA routes** (`clientPortal/`, portal JWT in `pracsphere_portal_auth`):

`/login`, `/dashboard`, `/profile`, `/documents`, `/documents/upload`, `/checklists`, `/checklists/:id`, `/tasks`, `/tasks/:id`, `/payments`, `/services`, `/notifications`, `/support-tickets`, `/support-tickets/new`, `/support-tickets/:id`, `/change-password`, `/settings`, `/help` (legacy `/communication` redirects to `/support-tickets`)

**Staff CRM client portal admin** (`frontend/src/pages/client-portal/`):

`/client-portal/dashboard`, `/client-portal/login-access`, `/client-portal/documents`, `/client-portal/checklists`, `/client-portal/tasks`, `/client-portal/payments`, `/client-portal/notifications`, `/client-portal/support-tickets`, `/client-portal/settings`

**Status:** Backend **Implemented**; `clientPortal/` SPA **Implemented**; staff admin module **Implemented**.

---

### 5.12 Drafts, Reports, Compliance, Audit Logs & Audits

| Module | Routes | File | Auth |
|--------|--------|------|------|
| Drafts | 14 | `internal/drafts/routes.go` | JWT — templates, drafts, export PDF/DOCX |
| Reports (presets) | 8 | `internal/reports/routes.go` | `reports.view` / `reports.export` — 8 primary categories + summary + CSV/XLSX |
| Reports (builder) | 13 | `internal/reports/routes.go` | Custom report builder — see below |
| Compliance | 5 | `internal/compliance/routes.go` | JWT — compliance filings |
| **Audits (engagements)** | ~35 | `internal/audits/routes.go` | `audits.*` — see §5.3 Audits subsection |
| Audit logs | 3 | `internal/auditlogs/routes.go` | `settings.view` or `auditlogs.view` / `reports.export` (CSV export) |
| Approvals | 5 | `internal/approvals/routes.go` | JWT |
| Master data | 5 | `internal/masterdata/routes.go` | JWT |
| Employees (legacy API) | 5 | `internal/employees/routes.go` | JWT — adapter over `hrms_employees`; prefer `/api/.../hrms/employees` |
| **Visitors** | 3 | `internal/visitors/routes.go` | `settings.view` (list) / `settings.manage` (check-in, check-out) |

#### Advanced report builder (migration `102_report_builder.sql`)

**Status:** **Implemented** — custom report builder, saved reports, scheduled definitions, column/filter pickers, preview, CSV/XLSX export, and print. Verified: `go test ./internal/reports/...`, `pnpm typecheck`.

**Tables:** `report_definitions`, `report_runs`, `report_schedules` — permission `reports.manage` seeded for owner/admin/manager (migration `102`).

**`report_definitions` fields:** `organisation_id`, `name`, `description`, `source_type`, `selected_columns` (JSONB), `filters` (JSONB), `grouping` (JSONB), `sorting` (JSONB), `visibility` (`private` \| `organisation`), `created_by_user_id`.

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../reports/builder/sources` | `reports.view` | Whitelisted source catalog (columns, filters, sort/group metadata) |
| POST | `.../reports/custom/preview` | `reports.view` | Preview unsaved definition (first 50 rows, no SQL from client) |
| POST | `.../reports/custom` | `reports.manage` | Create saved report |
| GET | `.../reports/custom` | `reports.view` | List saved reports (private + organisation visibility) |
| GET | `.../reports/custom/{id}` | `reports.view` | Get definition |
| PUT | `.../reports/custom/{id}` | `reports.manage` | Update definition |
| DELETE | `.../reports/custom/{id}` | `reports.manage` | Delete definition |
| POST | `.../reports/custom/{id}/run` | `reports.view` | Run report (paginated; writes `report_runs`) |
| GET | `.../reports/custom/{id}/export?format=csv\|xlsx` | `reports.export` | Export up to 10k rows |
| POST | `.../reports/custom/{id}/schedule` | `reports.manage` | Create schedule (`daily`/`weekly`/`monthly`) |
| GET | `.../reports/schedules` | `reports.view` | List schedules |
| DELETE | `.../reports/schedules/{scheduleId}` | `reports.manage` | Delete schedule |

**Permissions:**

| Permission | Allows |
|------------|--------|
| `reports.view` | List sources, list/get definitions, preview, run reports, list schedules |
| `reports.export` | CSV/XLSX export (preset + custom; up to 10k rows) |
| `reports.manage` | Create/update/delete definitions; create/delete schedules |

**Data sources (whitelisted `source_type`):**

| Source | Domain data |
|--------|-------------|
| `clients` | Client master + receivables |
| `billing` | Invoices / outstanding amounts |
| `tasks` | Task assignments and status |
| `hrms` | Employee headcount summaries |
| `compliance` | Compliance filings |
| `documents` | Document vault metadata |
| `enquiries` | Leads / enquiry pipeline |

Column keys, filter fields, and operators are defined in `builder_sources.go` and validated on create/update/preview/run. Data is fetched via domain services (`builder_fetch.go`), then filtered/sorted/grouped in memory (`builder_engine.go`). **No user-supplied SQL is ever executed.**

**Export formats:** CSV and XLSX via server export (up to 10k rows). **PDF:** not server-generated — use **`window.print()`** on run results (same pattern as the 8 preset report categories).

**Scheduler:** `reports.StartBuilderScheduler` in `cmd/api/main.go` — daily `ProcessDueSchedules` re-runs due reports and updates `next_run_at` / `last_run_at` (no email or stored export delivery yet).

**Audit:** create, update, delete definition; run; export; schedule create/delete — `auditpkg` (`ModuleReports`, `EntityReportDefinition` / `EntityReportSchedule`).

**Frontend:**

| Route | Page | Features |
|-------|------|----------|
| `/reports/builder` | `ReportBuilderPage.tsx` | Source selector, column picker, filter builder, sort/group, preview 50 rows (unsaved OK), save |
| `/reports/saved` | `SavedReportsPage.tsx` | List/run/edit/delete saved definitions |
| `/reports/scheduled` | `ScheduledReportsPage.tsx` | Schedule modal, list/delete schedules |
| `/reports/run/:reportId` | `ReportRunResultPage.tsx` | Paginated results, CSV/XLSX export, print |

- API client: `frontend/src/api/reportBuilder.ts`
- Types: `frontend/src/types/reportBuilder.ts`
- Sidebar: **Reports** → Report Builder / Saved Reports / Scheduled Reports (`config/navigation.ts`)
- Overview cards: **Reports & Analytics** → “Advanced report builder” section (`ReportsOverviewPage.tsx`)
- Create/edit/delete/schedule gated by `reports.manage` in UI (`useReportsManagePermission` in `reportsShared.tsx`)

**Security notes:**

1. **Whitelist-only columns** — unknown column keys rejected (`ErrInvalidColumn`)
2. **Whitelist-only filters** — field must be filterable for source; operator must match data type
3. **No dynamic SQL** — engine never concatenates user input into queries
4. **Visibility** — `private` (creator only) vs `organisation` (all viewers with `reports.view`)
5. **RBAC** — view/run/preview: `reports.view`; export: `reports.export`; create/edit/delete/schedule: `reports.manage`

**Known limitations:**

- Fetches up to 10k rows per source into memory before filtering (see §15.1)
- Scheduled runs do not email recipients or persist export files
- Grouping supports **count** aggregate only
- Legacy `report_configs` (category filter bookmarks) coexists with new `report_definitions` (custom builder)

**Backend files:** `internal/reports/builder_*.go` (`builder_sources.go`, `builder_fetch.go`, `builder_engine.go`, `builder_service.go`, `builder_handler.go`, `builder_repository.go`, `builder_scheduler.go`, `report_export.go`), `builder_sources_test.go` (injection-rejection tests).

**Roadmap (not yet implemented):** schedule email delivery, server-side PDF export, DB-level pagination for large sources (see §15.1).

---

### Visitors API (migration `084`)

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/api/organisations/{orgId}/visitors` | List visitors (`status`, `limit` query params) |
| POST | `/api/organisations/{orgId}/visitors` | Register visitor (auto check-in) |
| POST | `/api/organisations/{orgId}/visitors/{visitorId}/check-out` | Check out visitor |

**Note:** Visitor actions are not yet written to `audit_logs` (permissions only).

---

### 5.13 System APIs (`/api/system/*`) — 20 routes

Base file: `internal/system/routes.go` — **localhost-only** unless `SYSTEM_ALLOW_REMOTE=true`

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/api/system/health` | Health |
| GET | `/api/system/status` | Status |
| GET | `/api/system/metrics` | OS metrics (CPU, memory, disk) |
| GET | `/api/system/metrics/history` | Persisted metrics history (`from`, `to`, `interval`) |
| GET | `/api/system/logs` | Tail log files |
| GET | `/api/system/logs/files` | List log files |
| GET | `/api/system/logs/download` | Download log file |
| DELETE | `/api/system/logs/old` | Prune old logs |
| GET | `/api/system/audit-trail` | System audit trail |
| GET/POST | `/api/system/database/*` | Migrations, backup, restore, tables (legacy paths; prefer `/backups` below) |
| GET/POST/PUT/DELETE | `/api/system/backups`, `/backup-schedules`, `/backup-retention` | Enterprise disaster recovery — see below |
| GET/POST | `/api/system/license/*` | License activate/deactivate/import/features (`LICENSE_HMAC_SECRET` required for activation) |

**License activation (July 2026):** Keys are `base64url(payload).hmac_sha256_hex` signed with `LICENSE_HMAC_SECRET` (set in `backend/.env`). The raw key is **never stored** — only `license_key_hash` in `system_licenses`. Dev key generator: `go run ./cmd/genlicense` from `backend/`. UI: `/system/license` (`SystemLicensePage.tsx`) shows active license metadata (company, plan, expiry, modules) — not the key string after activation. Cockpit parallel: `cockpit/src/pages/LicensePage.tsx`.
| POST | `/api/system/users/bootstrap-admin` | Bootstrap first admin |

**Status:** Implemented. Metrics history sampled by scheduler in `cmd/api/main.go` (`SYSTEM_METRICS_SAMPLE_MINUTES`, retention via `SYSTEM_METRICS_RETENTION_DAYS`).

#### Enterprise disaster recovery (backup / restore)

**Status:** **Implemented** — migration `107_system_backup_enterprise.sql`; UI at `/system/backups` and health pre-check at `/system/database`. Verified: `go build ./...`, `go test ./internal/system/...`, `pnpm typecheck`.

**Security:** All backup/restore/download/delete routes use `adminProtect` — **localhost-only** (unless `SYSTEM_ALLOW_REMOTE=true`), **JWT required**, **cockpit/system admin** required when admins exist. Backup files served only via authenticated `GET .../backups/{id}/download` (never public static). Database credentials are never returned in API responses. Restore requires typing `RESTORE DATABASE` or the actual database name.

| Method | Route | Purpose |
|--------|-------|---------|
| GET/POST | `/api/system/backups` | List backup history / create manual backup (**reason required**) |
| GET | `/api/system/backups/{id}` | Job detail |
| GET | `/api/system/backups/{id}/download` | Download `.sql`/`.dump` file (admin + JWT) |
| POST | `/api/system/backups/{id}/restore` | Restore with `confirmation_phrase` |
| DELETE | `/api/system/backups/{id}` | Delete backup file + job record |
| GET/POST | `/api/system/backup-schedules` | List / create schedules (daily/weekly UTC) |
| PUT/DELETE | `/api/system/backup-schedules/{id}` | Update / delete schedule |
| GET/PUT | `/api/system/backup-retention` | Max backups, retention days, auto-prune |

**Tables (`107`):** `system_backup_jobs` (history, reason, status, restore_log), `system_backup_schedules` (cron-like daily/weekly), `system_backup_retention` (singleton policy).

**Scheduler:** `system.StartBackupScheduler` in `cmd/api/main.go` — hourly poll of due schedules; auto-prune when retention enabled.

**Execution:** `pg_dump` → `BACKUP_DIR`; restore via `psql`/`pg_restore`. Orphan files on disk are synced into job history on list.

**Audit (`audit_logs`, module `system`):** manual backup/restore/download/delete, schedule CRUD, retention updates, scheduled backup runs, auto-prune deletes. View at `/audit-logs/system-events` or `GET /api/system/audit-trail`.

**Frontend:** `SystemBackupsPage` (`/system/backups`) — history table, manual backup (required reason), schedule modal, retention form, 3-step restore wizard (health gate → confirmation phrase → result log). `SystemDatabasePage` (`/system/database`) — connection/migrations + health pre-check link to DR panel. API client: `frontend/src/api/system.ts` (`getSystemBackups`, `createSystemBackup`, `restoreSystemBackup`, `downloadSystemBackup`, schedule/retention helpers). Nav: SAP GUI **System** department; app-shell toolbar **Backup** action on DR page.

**Backend files:** `internal/system/backup_entity.go`, `backup_repository.go`, `backup_service.go`, `backup_handler.go`, `backup_scheduler.go`, `backup_audit.go`, `database.go`, `backup_service_test.go`.

**Legacy:** `POST /api/system/database/backup` and `/database/restore` still registered; org settings proxy at `.../settings/data/backups|restore` uses legacy paths (org RBAC, no localhost gate — use system DR panel for production restores).

**Limitations:** Backups run synchronously (no background job queue); scheduler checks hourly (not sub-hour precision); org-settings restore lacks confirmation phrase (prefer `/system/backups`).

---

### 5.14 Cockpit APIs (`/api/cockpit/*`) — 22 routes

Base file: `internal/cockpit/routes.go` — **localhost + cockpit admin JWT**

Dashboard, health, status, metrics, logs, database, migrations, license, users, audit logs, portal audit logs, bootstrap.

**Status:** Implemented.

---

### 5.15 Tools Python Backend (separate service)

Base: `PracWebTools/pybackend/` — **not part of Go API**. Port **8100**. Deep docs: [PracWebTools/README.md](PracWebTools/README.md).

| Method | Route | Purpose | Status |
|--------|-------|---------|--------|
| GET | `/health` | Health | Implemented |
| POST | `/api/tools/invoice-extractor/extract` | Phoenix/Tally PDF → invoice fields (full GST `rt`; geography-based IGST/CGST+SGST) | Implemented |
| POST | `/api/tools/gstr1/build` | Multi-PDF → GSTR-1 JSON | Implemented |
| POST | `/api/tools/bankstatement-extractor/sbi-v1/extract` | SBI PDF → transactions (SQLite) | Implemented |
| GET | `/api/tools/bankstatement-extractor/sbi-v1/extractions` | List extractions | Implemented |
| GET | `/api/tools/bankstatement-extractor/sbi-v1/extractions/{id}` | Get extraction | Implemented |
| GET | `/api/tools/bankstatement-extractor/sbi-v1/extractions/{id}/pdf` | Download original PDF | Implemented |
| PATCH | `.../extractions/{id}/transactions/{transaction_id}/remarks` | Update remarks | Implemented |
| DELETE | `.../extractions/{id}` | Delete extraction | Implemented |
| POST | `/api/tools/bank-statements/extract` | HDFC / ICICI / Axis heuristic PDF extract (`bank` form field) | Implemented |
| POST | `/api/tools/pdf-tools/ocr-to-docx` | Start OCR job (multipart) | Implemented |
| GET | `/api/tools/pdf-tools/ocr-to-docx/jobs/{job_id}` | Poll job progress | Implemented |
| GET | `/api/tools/pdf-tools/ocr-to-docx/jobs/{job_id}/download` | Download DOCX | Implemented |
| POST | `/api/tools/pdf-tools/*` | Basic PDF ops (merge, split, compress, images, unlock/protect, watermark, metadata, redact, compare, page-numbering, scan-cleanup, pdfa, extract-text/tables, duplex sequencer, inspect) | Implemented |
| POST | `/api/tools/ocr/image-to-text` | Image OCR → JSON or `.txt` | Implemented |
| POST | `/api/tools/word/docx-to-pdf` | DOCX → PDF | Implemented |
| POST | `/api/tools/convert` | Generic file format conversion | Implemented |
| POST | `/api/tools/pdf-tools/court-filing-optimise` | Court e-filing size optimise | Implemented |
| POST | `/api/tools/income-tax/form-16/extract` | Form 16 PDF extract | Implemented |
| POST | `/api/tools/income-tax/form-26as/extract` | Form 26AS parse | Implemented |
| POST | `/api/tools/income-tax/ais-tis/extract` | AIS/TIS parse | Implemented |
| POST | `/api/tools/document-pack/board-resolution` | Board resolution DOCX/PDF | Implemented |
| POST | `/api/tools/document-pack/name-change-pack` | Company name-change pack | Implemented |

### 5.16 Tools proxy (Go API → pybackend)

Base: `internal/toolproxy/routes.go` — JWT + org permissions; forwards to `TOOLS_API_URL` (default `http://localhost:8100`). Set `TOOLS_PROXY_ENABLED=false` to disable.

| Method | Route | Upstream | Permission |
|--------|-------|----------|------------|
| POST | `/api/organisations/{orgId}/tools/pdf-ocr/jobs` | `POST .../pdf-tools/ocr-to-docx` | `reports.view` / `reports.export` / `billing.*` |
| GET | `/api/organisations/{orgId}/tools/pdf-ocr/jobs/{jobId}` | poll job | `reports.view` / `billing.view` |
| GET | `/api/organisations/{orgId}/tools/pdf-ocr/jobs/{jobId}/download` | download DOCX | `reports.view` / `billing.view` |
| POST | `/api/organisations/{orgId}/tools/sbi-bank-statement/extractions` | SBI extract | use permissions |
| GET | `/api/organisations/{orgId}/tools/sbi-bank-statement/extractions` | list | view permissions |
| GET | `/api/organisations/{orgId}/tools/sbi-bank-statement/extractions/{id}` | get | view permissions |
| POST | `/api/organisations/{orgId}/tools/gstr1/build` | GSTR-1 build | use permissions |
| POST | `/api/organisations/{orgId}/tools/invoice-extractor/extract` | invoice extract | use permissions |

**Status:** Implemented. CRM frontend calls these routes via `frontend/src/api/tools.ts`; pybackend URL is never exposed to the browser.

**GST routes in main Go API:** `gstin-lookup` on clients; GSTR-1 / invoice / OCR / SBI via **`internal/toolproxy`** (`/api/organisations/{orgId}/tools/*`).

**PDF extraction in main Go API:** Draft export `POST .../drafts/{draftId}/export/pdf`; standalone OCR via **`/tools/pdf-ocr/*`**; **vault-integrated OCR** via **`/documents/.../ocr-jobs`** (`internal/documents/ocr_*` → `toolproxy` → pybackend).

### 5.17 Import / export center

**Status:** **Implemented** — org-scoped central import/export hub backed by migration `108`. Verified: `go build ./...`, `go test ./internal/importexport/...`, `pnpm typecheck`.

Base file: `internal/importexport/routes.go` · Package: `internal/importexport/`

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../import-export/templates` | `importexport.view` | List import templates (columns + sample row) |
| GET | `.../import-export/templates/{type}/download` | `importexport.view` | Download CSV template |
| POST | `.../import-export/import` | `importexport.import` | Upload file (`dry_run=true` preview) or commit (`job_id` + `dry_run=false`) |
| GET | `.../import-export/import-jobs` | `importexport.view` | Import job history |
| GET | `.../import-export/import-jobs/{id}` | `importexport.view` | Job detail + preview/errors |
| GET | `.../import-export/import-jobs/{id}/errors` | `importexport.view` | Download row-level error CSV |
| POST | `.../import-export/export` | `importexport.export` | Start export (CSV/XLSX) |
| GET | `.../import-export/export-jobs` | `importexport.view` | Export job history |
| GET | `.../import-export/export-jobs/{id}` | `importexport.view` | Export job detail |
| GET | `.../import-export/export-jobs/{id}/download` | `importexport.export` | Download export file |

**Import pipeline (two-phase):**

1. **Validate** — `POST /import` with multipart `file`, `type`, `dry_run=true` (default) → job row created first → parse CSV/XLSX → row validation → status `preview` (`202 Accepted`)
2. **Commit** — `POST /import` with `job_id` + `dry_run=false` (no file) → re-read stored file → import **valid rows only** → status `completed` or `failed`

Job record is always created before processing; commit requires `valid_count > 0`. Invalid rows are skipped; row-level errors written to `errors.csv` downloadable via `GET .../import-jobs/{id}/errors`.

**Import types (7) — template columns & validation:**

| Type | Key columns | Validation highlights |
|------|-------------|---------------------|
| `clients` | client_code, client_type, display_name, legal_name, email, phone, pan, gstin, status | `client_code` + `display_name` required; duplicate code in file or DB rejected |
| `contacts` | client_code, name, designation, email, phone, is_primary | `client_code` must exist; `name` required; duplicate email per client in file |
| `services` | code, name, category, service_type, department, base_price, tax_rate, status | `name` required; duplicate `code` in file or DB rejected |
| `tasks` | title, description, client_code, status, priority, due_date, assigned_to_email | `title` required; optional `client_code` FK; assignee resolved by email |
| `employees` | employee_code, first_name, last_name, email, phone, department_id, designation_id, date_of_joining, employment_type, status | `employee_code`, names, email required; duplicate code rejected |
| `master_data` | category, name, code, parent_id, is_active, sort_order | category + name required; writes global `master_lookup_items` |
| `opening_balances` | client_code, payment_date, amount, remarks | `client_code` must exist; amount + date required |

**Export types (8):** same 7 + `documents` (metadata only: title, type, client_code, folder, file_name, status, created_at). Optional filters: tasks → `status`; master_data → `category`; documents → `client_id`. Formats: **CSV** or **XLSX**.

**Import pipeline limits:** CSV and XLSX upload; max **10 MiB** file size, **10,000** rows (`MaxImportFileBytes`, `MaxImportRows` in `entity.go`).

**Export pipeline:** synchronous SQL export → file under `data/import-export/{orgId}/exports/`; max **50,000** rows. Override storage root with `IMPORT_EXPORT_DIR` env var.

**Validation engine:** `processor.go` — per-type `validate*` (dry-run) and `import*` (commit); duplicate detection on natural keys; FK resolution via repository lookups.

**Audit:** import preview/commit, export create, error-report download, export file download — module `import_export`, entities `import_job` / `export_job`.

**Frontend:** Tools → **Import Center** (`/tools/import`), **Export Center** (`/tools/export`); job detail pages with error report download; API client `frontend/src/api/importExport.ts`. Permissions via `useCRMPermissions` (`canImportExport`, `canRunImport`, `canRunExport`). Settings `/settings/import-data` and `/settings/export-data` redirect to Tools center. Nav: SAP GUI **Tools** department (`TOOLIM` / `TOOLEX` transaction codes).

**Backend files:** `entity.go`, `types.go`, `parser.go`, `processor.go`, `exporter.go`, `repository.go`, `service.go`, `handler.go`, `routes.go`, `audit.go`, `parser_test.go`.

**Related (not via import/export center):** IP trademark bulk import (`POST .../trademarks/import`), AIS JSON imports (`internal/ais`), GST reco / bank statement tool workflows — separate domain APIs.

**Limitations:** create-only imports (no upsert); exports synchronous in-request; `master_data` is platform-global not org-scoped; job list capped at 100 with no pagination API.

---

### 5.18 Security Center

**Status:** **Implemented** — org-scoped admin security hub backed by migration `109`. Verified: `go build ./...`, `go test ./internal/security/...`, `pnpm typecheck`.

Base file: `internal/security/routes.go` · Package: `internal/security/`

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../security/dashboard` | `security.view` or `settings.manage` | Risk metrics, recent failed logins, API activity summary (7d), 2FA roadmap note |
| GET | `.../security/login-activity` | `security.view` or `settings.manage` | Paginated login attempts (success + failure) for org members |
| GET | `.../security/failed-logins` | `security.view` or `settings.manage` | Failed login attempts only |
| GET | `.../security/sessions` | `security.view` or `settings.manage` | Active sessions for org members (token hashes never exposed) |
| DELETE | `.../security/sessions/{id}` | `security.manage` or `settings.manage` | Revoke session (audit-logged) |
| GET | `.../security/password-policy` | `security.view` or `settings.manage` | Organisation password policy settings |
| PUT | `.../security/password-policy` | `security.manage` or `settings.manage` | Update password policy (audit-logged) |
| GET | `.../security/permission-history` | `security.view` or `settings.manage` | RBAC permission changes from `audit_logs` |

**Tables (`109_security_center.sql`):**

| Table | Purpose |
|-------|---------|
| `login_attempts` | Success/failure records with masked IP and user-agent |
| `user_sessions` | Session metadata + `token_hash` (SHA-256 of JWT; hash never returned in API) |
| `password_policy_settings` | Min length, complexity, expiry, lockout thresholds per org |
| `user_2fa_settings` | Per-user 2FA enrollment foundation (`enabled`, `method`, placeholder secret fields) |

**Login hooks:** `internal/user/handler.go` calls `security.RecordLoginSuccess` / `RecordLoginFailure` on auth — writes `login_attempts` and creates/updates `user_sessions`.

**Audit events:** session revoke (`security.session_revoke`), password policy update (`security.password_policy`), permission changes surfaced via existing `audit_logs` RBAC entries.

**Data hygiene:** IP addresses masked (IPv4 → `a.b.x.x`); user-agent truncated; no password hashes, JWTs, or raw token hashes in responses.

**Frontend:** Settings → **Security & Compliance** → **Security Center** (`/security/dashboard`); pages for login activity (all/failed filter), active sessions (revoke), password policy form, permission history timeline. API client: `frontend/src/api/security.ts`. Permissions via `useCRMPermissions` (`canViewSecurity`, `canManageSecurity`).

**Backend files:** `entity.go`, `repository.go`, `service.go`, `handler.go`, `routes.go`, `hooks.go`, `mask.go`, `errors.go`, `mask_test.go`.

**2FA roadmap:** DB schema and dashboard counter exist; **login challenge is not enforced**. Dashboard displays `two_factor_roadmap_note`. Full TOTP/email/SMS enrollment and middleware gate planned for a future release.

**Enforcement limitations (important):**

| Control | Stored / visible | Enforced at login |
|---------|------------------|-------------------|
| Session revoke | Yes | **No** — JWT middleware does not check `user_sessions.revoked_at` yet |
| Password policy | Yes | **No** — signup/password-change flows do not validate against `password_policy_settings` yet |
| Failed-login lockout | Yes | **No** — `max_failed_attempts` / `lockout_minutes` not applied on login yet |
| 2FA | Foundation only | **No** — do not enable forced 2FA until challenge flow is implemented |

**Related (separate surfaces):** legacy org settings at `/settings/password-policy`, `/settings/two-factor-auth`, `/settings/session-management` (`orgsettings` Phase 3) — Security Center is the canonical admin monitoring hub; settings pages may overlap until consolidated.

---

### 5.19 SLA and service delivery tracking

**Status:** **Implemented** — org-scoped SLA monitoring backed by migration `110`. Verified: `go build ./...`, `go test ./internal/sla/...`, `pnpm typecheck`.

Base file: `internal/sla/routes.go` · Package: `internal/sla/`

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../sla/policies` | `sla.view` or `settings.manage` | List SLA policies |
| POST | `.../sla/policies` | `sla.manage` or `settings.manage` | Create policy |
| PUT | `.../sla/policies/{id}` | `sla.manage` or `settings.manage` | Update policy |
| DELETE | `.../sla/policies/{id}` | `sla.manage` or `settings.manage` | Delete policy |
| GET | `.../sla/breaches` | `sla.view` or `settings.manage` | List breaches (`client_id`, `service_id`, `priority`, `entity_type` filters) |
| GET | `.../sla/dashboard` | `sla.view` or `settings.manage` | Health metrics, compliance rate, recent breaches |
| GET | `.../sla/reports` | `sla.view` or `settings.manage` | Aggregated report; `?format=csv` for export |

**Tables (`110_sla_module.sql`):**

| Table | Purpose |
|-------|---------|
| `sla_policies` | Named targets: entity type, response/resolution minutes, business-hours flag, priority, optional client/service scope |
| `sla_assignments` | One active timer per entity; due timestamps, response/resolved milestones, status |
| `sla_events` | Timeline: created, due, first response, resolved, at-risk, breached |
| `sla_breaches` | Response, resolution, and at-risk (80% elapsed) breach records with notification flag |

**Policy fields:** `name`, `entity_type` (`task`, `operation`, `support_ticket`, `workflow_stage`, `service`), `response_time_minutes`, `resolution_time_minutes`, `business_hours_only`, `priority`, `client_id`, `service_id`, `is_active`.

**Policy matching:** Most specific wins — client+service → client-only → service-only → org-wide; priority match when set on policy.

**Timer calculation:** When `business_hours_only` is true, due times advance only on organisation `working_days` (from `organisation_settings`) between **09:00–18:00 local** (timezone from org settings). Holidays in `working_days.holidays[]` are skipped. **This is approximate** — no per-minute holiday calendar integration. Calendar mode uses continuous wall-clock minutes. Dashboard and reports include `timer_calculation_note`.

**Integrations (auto-assign on create, resolve on complete):**

| Module | Hook | Entity type |
|--------|------|-------------|
| Tasks | `internal/tasks/service.go` | `task` |
| Operations | `internal/operations/service.go` | `operation` |
| Workflows | `internal/workflows/service_instance.go` | `workflow_stage` |
| Support tickets | `clientportal` ticket create + staff desk | `support_ticket` |

**Scheduler:** `sla.StartScheduler` in `cmd/api/main.go` — runs every **15 minutes**; detects at-risk (80% elapsed), response/resolution breaches; emits in-app notifications via `notifications.EmitSLARisk` / `EmitSLABreach` (assignee user; rules `sla_risk`, `sla_breach`).

**Client portal:** `GET /api/portal/support-tickets/{id}/sla` — due times, breach flags, event timeline on ticket detail (`clientPortal/src/pages/TicketDetailPage.tsx`).

**Staff UI:** Support desk list/detail shows `sla_status` / `sla_due_at`; Settings → **SLA Monitoring** links to `/sla/dashboard`.

**Frontend:** Settings → **Operations** → **SLA Monitoring** (`/sla/dashboard`, `/sla/policies`, `/sla/breaches`, `/sla/reports`). API client: `frontend/src/api/sla.ts`. Permissions: `useCRMPermissions` (`canViewSLA`, `canManageSLA`).

**Backend files:** `entity.go`, `repository.go`, `service.go`, `handler.go`, `routes.go`, `timer.go`, `integration.go`, `scheduler.go`, `timer_test.go`.

**Legacy migration:** `org_sla_rules` (Phase 2 settings) migrated into `sla_policies` on migration `110`. Legacy CRUD remains at `/settings/sla-settings` — prefer `/sla/policies` for new policies.

**Limitations:** `service` entity type has policy support but no automatic assignment hook yet (manual/policy-only). Business-hours math is approximate. Breach notifications go to assignee only (not managers/admins unless assigned). At-risk threshold fixed at 80% elapsed.

---

### 5.20 AI Assistant foundation

**Status:** **Implemented** — org-scoped AI hub with provider abstraction and mock-first defaults. Verified: `go build ./...`, `go test ./internal/ai/...`, `pnpm typecheck`. Security notes: [`backend/internal/ai/SECURITY.md`](backend/internal/ai/SECURITY.md).

Base file: `internal/ai/routes.go` · Package: `internal/ai/`

| Method | Route | Permission | Purpose |
|--------|-------|------------|---------|
| GET | `.../ai/settings` | `ai.view` or `ai.manage` or `settings.manage` | Provider settings (`has_api_key` only; no secrets) |
| PUT | `.../ai/settings` | `ai.manage` or `settings.manage` | Update provider, encrypted API key, model, `is_enabled`, `mock_mode` |
| GET | `.../ai/prompt-templates` | `ai.view` or `ai.manage` or `settings.manage` | List prompt templates |
| POST | `.../ai/prompt-templates` | `ai.manage` or `settings.manage` | Create template |
| PUT | `.../ai/prompt-templates/{id}` | `ai.manage` or `settings.manage` | Update template |
| DELETE | `.../ai/prompt-templates/{id}` | `ai.manage` or `settings.manage` | Delete template |
| POST | `.../ai/actions/test` | `ai.use` or `ai.manage` or `settings.manage` | Explicit user-triggered action (logs result) |
| GET | `.../ai/action-logs` | `ai.view` or `ai.manage` or `settings.manage` | Action history (`?action_type=` filter, default limit 50) |

**Tables (`111_ai_module.sql`):**

| Table | Purpose |
|-------|---------|
| `ai_provider_settings` | Per org (one row): `provider_name`, `encrypted_api_key`, `model_name`, `is_enabled` (default **false**), `mock_mode` (default **true**) |
| `ai_prompt_templates` | Named templates per `action_type`; `system_prompt` + `user_prompt_template` with `{{context}}` placeholder; unique `(organisation_id, action_type, name)` |
| `ai_action_logs` | Audit trail: `user_id`, `action_type`, `entity_type`/`entity_id`, `provider_name`, `model_name`, `token_estimate`, `status`, `error_message`, `output_preview` (truncated 500 chars) |

**Provider settings fields:**

| Field | API | Notes |
|-------|-----|-------|
| `provider_name` | read/write | Default `mock`; `custom` reserved for registered factories |
| `api_key` | write-only | AES-256-GCM via `platform/crypto`; masked `********` on frontend save |
| `model_name` | read/write | Passed to provider when live |
| `is_enabled` | read/write | Live generation gate |
| `mock_mode` | read/write | When true, always local mock output |
| `has_api_key` | read-only | Boolean — never returns plaintext key |

**Built-in action types:**

| `action_type` | Label | Context loaded (`BuildLocalContext`) |
|---------------|-------|--------------------------------------|
| `summarize_client` | Summarize client | Client `display_name`, `client_code`, `client_type`, `status` |
| `summarize_document_metadata` | Summarize document metadata | Document `name`, `document_type`, `status`, `expires_at` |
| `draft_email_reply` | Draft email reply | Entity type/id passthrough (placeholder output in mock) |
| `generate_task_checklist` | Generate task checklist | Entity type/id passthrough (placeholder output in mock) |

**Test action request** (`POST .../ai/actions/test`):

```json
{
  "action_type": "summarize_client",
  "entity_type": "client",
  "entity_id": "42"
}
```

**Test action response:**

```json
{
  "action_type": "summarize_client",
  "output": "[MOCK — summarize client] …",
  "is_mock": true,
  "status": "mock",
  "token_estimate": 42,
  "log_id": "ailog_…"
}
```

**Provider abstraction:** `Provider` interface in `provider.go`; register vendors via `RegisterProviderFactory` at init — **no OpenAI/Anthropic imports in core**. Default `mock` provider returns safe local sample text prefixed `[MOCK …]`. Live providers run only when **all** of: `mock_mode` false, `is_enabled` true, API key configured, provider factory registered, user calls `POST .../actions/test`.

**Safety guards (`service.go`):** Enabling live mode without API key or with `provider_name=mock` forces `mock_mode=true` and/or `is_enabled=false`. No background jobs or auto-send hooks.

**Context safety:** `BuildLocalContext` loads **metadata only**. File bodies, mail bodies, chat transcripts, billing line items, and compliance payloads are **not** included in this foundation release.

**Permissions:**

| Permission | Roles (seeded) | Capability |
|------------|----------------|------------|
| `ai.view` | owner, admin, manager | Read settings (masked), templates, action logs |
| `ai.manage` | owner, admin | Update provider settings and prompt templates |
| `ai.use` | owner, admin, manager | Run AI actions via test endpoint / assistant panel |

`settings.manage` accepted as admin fallback on all routes.

**Licensing:** Routes wrapped with `licensing.ProtectAny(..., ModuleAI)`.

**Frontend:** Settings → **AI & Automation** cluster (`settingsNavigation.ts`): **AI Assistant** (`/settings/ai`), **AI Prompt Templates**, **AI Action Logs**. Components: `AiAssistantPanel` (drawer), `AiActionButton` (explicit trigger), `AiAssistantToolbarButton` (quick access toolbar). API client: `frontend/src/api/ai.ts`. Permissions via `useCRMPermissions` (`canViewAI`, `canManageAI`, `canUseAI`). Mock output tagged **MOCK — no external API call**.

**Backend files:** `entity.go`, `repository.go`, `service.go`, `handler.go`, `routes.go`, `provider.go`, `secrets.go`, `errors.go`, `id.go`, `SECURITY.md`, `provider_test.go`.

**Foundation limitations (important):**

| Capability | Status | Notes |
|------------|--------|-------|
| Live AI providers | **Not shipped in core** | Only `mock` factory registered; register external providers in integration packages |
| Entity context | **Metadata only** | No document OCR text, mail bodies, or chat history |
| Inline assistant on entity pages | **Partial** | Toolbar drawer + `AiActionButton`; not yet on every client/document detail tab |
| Streaming / chat UI | **Not implemented** | Single-shot test action only |
| Prompt template enforcement | **Optional** | Active template per `action_type` used when present; falls back to raw context |

**Operational checklist:** Set `CREDENTIALS_ENCRYPTION_KEY` before storing API keys; keep `mock_mode` enabled until provider reviewed; audit `ai_action_logs` for unexpected `success` with live providers.

---

## 6. API Request Structures

### 6.1 Sign up

```
POST /api/auth/signup
Content-Type: application/json
```

```json
{
  "username": "demo",
  "email": "demo@example.com",
  "phone": "+919876543210",
  "password": "secret123"
}
```

**Response (200):**

```json
{
  "success": true,
  "data": {
    "id": "1",
    "username": "demo",
    "email": "demo@example.com"
  }
}
```

**Errors:** `400` validation · `409` username/email exists

---

### 6.2 Login

```
POST /api/auth/login
Content-Type: application/json
```

```json
{
  "username": "demo",
  "password": "secret123"
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIs...",
    "user_id": "1",
    "username": "demo",
    "email": "demo@example.com"
  }
}
```

**Protected routes header:**

```
Authorization: Bearer <token>
```

---

### 6.3 Forgot / Reset password

```
POST /api/auth/forgot-password
{ "email": "user@example.com" }
```

```
POST /api/auth/reset-password
{ "token": "<from-email-link>", "password": "newSecret123" }
```

Requires `FRONTEND_PUBLIC_URL` and SMTP configured (or `SMTP_DISABLED=true` for dev log-only).

---

### 6.4 Create client

```
POST /api/organisations/{orgId}/clients
Authorization: Bearer <token>
Content-Type: application/json
```

```json
{
  "client_code": "C001",
  "client_type": "company",
  "display_name": "Acme Pvt Ltd",
  "gstin": "29AAAAA0000A1Z5"
}
```

---

### 6.5 Upload document (vault)

```
POST /api/organisations/{orgId}/documents
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

| Field | Type | Required |
|-------|------|----------|
| `file` | file | Yes |
| `title` | string | Yes |
| `folder_id` | string | Optional |
| `client_id` | string | Optional |
| `tags` | JSON string | Optional |

**Response:** `{ "success": true, "data": { "id": "...", "download_url": "..." } }`

---

### 6.6 Portal login

```
POST /api/portal/auth/login
Content-Type: application/json
```

```json
{
  "username": "client_user",
  "password": "portal_password"
}
```

Returns portal JWT (separate signing from staff JWT).

---

### 6.7 SBI bank statement extract (tools)

```
POST /api/tools/bankstatement-extractor/sbi-v1/extract
Content-Type: multipart/form-data
```

| Field | Type | Required |
|-------|------|----------|
| `file` | PDF file | Yes (max 10 MB) |

**Response:** Parsed statement with `transactions[]`, balances, metadata.

---

### 6.8 PDF OCR to DOCX (tools)

```
POST /api/tools/pdf-tools/ocr-to-docx
Content-Type: multipart/form-data
```

| Field | Type | Required |
|-------|------|----------|
| `file` | PDF | Yes (max 50 MB) |
| `mode` | string | `fast_ocr` \| `better_layout` \| `ai_enhanced` |
| `enhance_with_ai` | boolean | Optional |

**Poll:** `GET /api/tools/pdf-tools/ocr-to-docx/jobs/{job_id}`

**Download:** `GET .../jobs/{job_id}/download` when `status: "done"`

---

### 6.9 Error response format (all Go APIs)

```json
{
  "success": false,
  "error": "Human-readable error message"
}
```

Internal errors never expose stack traces or SQL details.

---

## 7. Frontend Forms and Screens

### 7.1 Public pages (marketing + auth)

**Marketing site** — unauthenticated routes wrapped in `PublicLayout` (`components/layout/PublicLayout.tsx`). Uses `PublicNavbar` + `PublicFooter`; marketing routes use full-bleed `landing.css`. Copy and module lists: `components/public/landing/landingContent.ts`.

| Page | Route | API / behavior | File | Status |
|------|-------|----------------|------|--------|
| Home (landing) | `/` | Hero, features preview, modules, security, pricing preview, embedded demo form | `pages/public/HomePage.tsx` | **Implemented** |
| Features | `/features` | Full `FeatureGrid` + `ModuleShowcase` + CTA band | `pages/public/FeaturesPage.tsx` | **Implemented** |
| Pricing | `/pricing` | `PricingPreview` tiers + FAQ | `pages/public/PricingPage.tsx` | **Implemented** |
| Contact / demo request | `/contact` | `DemoRequestForm` — client-side success only (`TODO`: public lead API) | `pages/public/ContactPage.tsx` | **Implemented** |
| Login | `/login` | `POST /api/auth/login` | `pages/public/LoginPage.tsx` | **Implemented** |
| Request access | `/request-access` | Local form (no public signup API on `user/routes.go`) | `pages/public/RequestAccessPage.tsx` | **Implemented** |
| Forgot password | `/forgot-password` | `POST /api/auth/forgot-password` | `pages/public/ForgotPasswordPage.tsx` | **Implemented** |
| Reset password | `/reset-password?token=` | `POST /api/auth/reset-password` | `pages/public/ResetPasswordPage.tsx` | **Implemented** |

**Landing components** (`components/public/landing/`): `PublicNavbar`, `PublicFooter`, `HeroSection`, `FeatureGrid`, `ModuleShowcase`, `SecuritySection`, `PricingPreview`, `DemoRequestForm`, `landing.css`.

**Login validation:** `validateLoginCredentials` (username/password) + Tauri desktop `validateServerUrl`; health check before login on desktop. Tests: `pages/public/loginValidation.test.ts`.

**Success:** Token stored in `localStorage` (`pracsphere_auth`); redirect to `/dashboard/overview`.

**Error:** `ErrorMessage` component shows API error string.

---

### 7.2 Core CRM screens (implemented)

| Page | Route | Key APIs | File | Status |
|------|-------|----------|------|--------|
| Dashboard overview | `/dashboard/overview` | `GET .../dashboard` | `pages/dashboard/DashboardPage.tsx` | Implemented |
| Attendance Control Center | `/dashboard/attendance` | `GET .../attendance/dashboard`, punch-in/out, 16 extended attendance endpoints (see §5.8) | `pages/employee-dashboard/EmployeeAttendancePage.tsx`, `attendance-control-center.css`, `components/Attendance*.tsx`, `api/hrms/attendanceDashboard.ts` | **Implemented (UI)** — backend stubs for extended endpoints |
| Client list | `/clients` | `GET .../clients` | `pages/clients/ClientListPage.tsx` | Implemented |
| Client create | `/clients/add` | `POST .../clients` | `pages/clients/ClientCreatePage.tsx` | Implemented |
| Client detail/edit | `/clients/:id` | Client sub-resource APIs + linked mail panel | `pages/clients/ClientDetailPage.tsx`, `ClientWizardPage.tsx`, `tabs/ClientMailTab.tsx`, **`tabs/ClientAuditorsTab.tsx`**, **`tabs/ClientOperationsAuditsTab.tsx`** | Implemented — Profile → **Auditors** (appointments); Operations → **Audits** (engagements launch pad) |
| Client 360 | `/clients/:id/360` | `GET .../clients/{clientId}/360` | `pages/clients/Client360Page.tsx` | **Implemented** — includes `audits` section when `audits.view` (distinct from system `audit`) |
| Manager portfolio | `/clients/managers/portfolio` | `GET .../clients/managers/portfolio` | `pages/clients/ManagerPortfolioPage.tsx` | **Implemented** |
| Client agreements | `/agreements`, `/agreements/renewals` | `GET/POST/PUT/PATCH .../agreements/*` | `pages/agreements/` | **Implemented** |
| **Audits dashboard** | `/audits`, `/audits/dashboard` | `GET .../audits/dashboard` | `pages/audits/AuditsDashboardPage.tsx` | **Implemented (Phase 1–2)** |
| **Audits engagements** | `/audits/engagements`, status buckets, `/new`, `/:auditId` | `GET/POST/PUT/PATCH .../audits/*` (+ programs/WP/findings/sign-off/deliverables) | `pages/audits/Engagement*.tsx` + engagement tab components | **Implemented** — workspace tabs include Program, Working Papers, Findings, Review & Sign-off, Deliverables |
| **Auditors** | `/audits/auditors`, `/new`, `/:auditorId` | `GET/POST/PUT/PATCH .../auditors/*` | `pages/audits/Auditor*.tsx` | **Implemented** |
| **Audit appointments** | `/audits/appointments`, `/new`, `/:appointmentId`, board-resolution wizard | `.../audit-appointments/*`, board-resolution APIs | `pages/audits/Appointment*.tsx`, `AuditorBoardResolutionWizardPage.tsx` | **Implemented** |
| **Audit teams** | `/audits/teams` | `GET .../audits` (+ team APIs on engagement) | `pages/audits/AuditTeamsPage.tsx` | **Implemented** |
| **Audit programs** | `/audits/programs`, `/:programId` | `.../audit-program-templates*`, engagement assign | `pages/audits/AuditProgram*.tsx` | **Implemented** |
| **Working papers** | `/audits/working-papers` | `.../audits/{id}/working-papers*` | `pages/audits/WorkingPapersPage.tsx` | **Implemented** |
| **Findings** | `/audits/findings` | `.../audits/{id}/findings*`, org list | `pages/audits/FindingsListPage.tsx` | **Implemented** |
| **Review & sign-off** | `/audits/reviews` | `.../review-notes`, `.../signoffs` | `pages/audits/ReviewsSignoffPage.tsx` | **Implemented** |
| **Reports & deliverables** | `/audits/deliverables` | `.../deliverables*`, portal publications | `pages/audits/DeliverablesListPage.tsx` | **Implemented** |
| Enquiries | `/enquiries/*` | Enquiry APIs | `pages/enquiries/` | Implemented |
| Operations | `/operations/active-works` | Operations APIs | `pages/operations/` | Implemented |
| Billing | `/billing/*` | Billing APIs | `pages/billing/` | Implemented |
| Billing — dashboard | `/billing/dashboard` | `GET .../billing/dashboard` | `BillingDashboardPage.tsx`, `api/billingDashboard.ts` | **Implemented** — FY metrics; `sent` invoices counted (Jul 2026) |
| Billing — outstanding aging | `/billing/aging` | `GET .../billing/aging`, `.../aging/export` | `pages/billing/BillingAgingPage.tsx` | **Implemented** |
| Billing — recurring invoices | `/billing/recurring-invoices` | `GET/POST/PUT/PATCH .../billing/recurring-profiles` | `pages/billing/RecurringInvoicesPage.tsx` | **Implemented** |
| Billing — payment follow-ups | `/billing/payment-followups` | `GET/POST/PATCH .../billing/payment-followups` | `pages/billing/PaymentFollowupsPage.tsx` | **Implemented** |
| Billing — GST preview / receipt voucher | Invoice list row actions | `GET .../invoices/{id}/preview`, `POST .../invoices/{id}/receipt`, `POST .../submit-for-approval` | `InvoicePreviewDrawer.tsx`, `ReceiptVoucherModal.tsx` | **Implemented** |
| Billing — tax invoice document export | Invoice preview drawer toolbar | `GET .../billing/invoices/{id}/export?format=pdf` | `InvoiceDocument.tsx`, `invoiceDocumentActions.ts`, `printInvoiceDocument.tsx`, `invoice_preview_export.go` | **Implemented** (Jul 2026) |
| Billing — receipt list | `/billing/receipt` | `GET/POST .../payments` | `ReceiptPage.tsx`, `CreateReceiptModal.tsx`, `ReceiptDetailDrawer.tsx` | **Implemented** — create + view drawer (Jul 2026) |
| Billing — client ledger | `/billing/ledger` | `GET .../billing/ledger`, `.../ledger/export` | `LedgerPage.tsx`, `api/ledger.ts` | **Implemented** — SQL `$2` fix (Jul 2026) |
| Billing — opening balance voucher | `/billing/opening-balance` | `GET .../opening-balances/{id}/preview`, `.../export?format=pdf` | `OpeningBalancePage.tsx`, `OpeningBalancePreviewDrawer.tsx`, `opening_balance_preview_export.go` | **Implemented** (Jul 2026) |
| Tasks | `/tasks/*` | Task APIs | `pages/tasks/` | Implemented |
| Task dashboard | `/tasks`, `/dashboard/task` | `GET .../tasks/dashboard` | `pages/tasks/TaskDashboardPage.tsx` (also `employee-dashboard/tabs/EmployeeTaskTab`) | **Implemented** — live DB metrics; drill-down to filtered lists |
| Task board | `/tasks/board` | `GET .../tasks/board` | `pages/tasks/TaskBoardPage.tsx`, `components/TaskDetailDrawer.tsx` | **Implemented** — Kanban; requires migration `120` |
| Task lists | `/tasks/pending`, `/tasks/overdue`, `/tasks/my-tasks`, … | `GET .../tasks` (+ drill-down query params) | `pages/tasks/TaskListPage.tsx` | **Implemented** — bulk assign via `BulkAssignModal` / `BulkAssignResultModal` (antd 6 Jul 2026) |
| HRMS | `/hrms/*` | HRMS APIs | `pages/hrms/` | Implemented |
| My Expense — expense book | `/expenses` | `GET .../hrms/expenses`, `.../expenses/stats` | `pages/expenses/ExpenseBookPage.tsx` | **Implemented** |
| My Expense — add claim | `/expenses/add` | `POST .../hrms/expenses` | `pages/expenses/ExpenseCreatePage.tsx` | **Implemented** |
| My Expense — grid add | `/expenses/new` | `POST .../hrms/expenses` (batch rows) | `pages/expenses/ExpenseCreateGridPage.tsx` | **Implemented** |
| My Expense — policies | `/expenses/policies` | `GET/POST/PUT .../hrms/expense-policies` | `pages/expenses/ExpensePoliciesPage.tsx` | **Implemented** |
| My Expense — reimbursements | `/expenses/reimbursements` | `GET/PATCH .../hrms/expenses/reimbursements` | `pages/expenses/ExpenseReimbursementsPage.tsx` | **Implemented** |
| My Expense — reports | `/expenses/reports` | `GET .../hrms/expenses/export`, stats | `pages/expenses/ExpenseReportsPage.tsx` | **Implemented** |
| Employee 360 | `/hrms/employees/:id/360` | `GET .../hrms/employees/{employeeId}/360` | `pages/hrms/employees/Employee360Page.tsx` | **Implemented** |
| IP | `/ip/*` | IP APIs | `pages/ip/` | Implemented |
| Documents vault | `/documents/vault` | Document + OCR APIs | `pages/documents/DocumentsVaultPage.tsx` | **Implemented** (PDF OCR drawer + history) |
| Document vault OCR | Vault PDF row / detail drawer | `POST .../documents/{id}/ocr-jobs`, attach, download | `DocumentOcrDrawer.tsx`, `DocumentOcrHistory.tsx` | **Implemented** |
| Draft desk | `/draft-desk/*` | Draft APIs | `pages/draftDesk/` | Implemented |
| Visitor register | `/visitors` | `GET/POST .../visitors`, check-out | `pages/visitors/VisitorsPage.tsx` | Implemented |
| Services | `/services/*` | Service + catalog APIs | `pages/services/` | **Implemented** (catalog, SOP builder, mappings) |
| Service catalog | `/services/catalog`, `/services/pricing` | `GET .../services/catalog` | `ServicesCatalogPage.tsx` | **Implemented** |
| Service detail / SOP / mappings | `/services/View/:id`, `.../sop-builder`, `.../mappings` | `GET .../detail`, SOP steps, mapping PUTs | `ServiceDetailPage.tsx`, `ServiceSopBuilderPage.tsx`, `ServiceMappingsPage.tsx` | **Implemented** |
| Required documents matrix | `/services/required-documents` | Catalog + per-service `/detail` | `ServiceRequiredDocumentsPage.tsx` | **Implemented** |
| Settings | `/settings/*` | Phase 1–3 + enterprise config APIs | `pages/settings/` | **Implemented** (enterprise cluster + phase pages) |
| Org settings — profile | `/settings/organisation-settings` | `GET/PUT .../settings` | `OrganisationSettingsPage.tsx` | **Implemented** |
| Org settings — branding | `/settings/branding` | `GET/PUT .../settings/branding`, `POST .../branding/logo` | `BrandingSettingsPage.tsx` | **Implemented** |
| Org settings — numbering | `/settings/numbering` | `GET/PUT .../settings/numbering` | `NumberingSettingsPage.tsx` | **Implemented** |
| Org settings — modules | `/settings/modules` | `GET/PUT .../settings/modules` | `ModuleSettingsPage.tsx` | **Implemented** |
| Org settings — working days | `/settings/working-days` | `GET/PUT .../settings` (working_days) | `WorkingDaysSettingsPage.tsx` | **Implemented** |
| Automation rules | `/settings/automation` | `GET/POST .../automation/rules` | `AutomationRulesPage.tsx` | **Implemented** |
| Automation rule builder | `/settings/automation/rules/new`, `/settings/automation/rules/:ruleId` | Rule CRUD + `POST .../rules/{id}/test` | `AutomationRuleBuilderPage.tsx` | **Implemented** |
| Automation runs | `/settings/automation/runs` | `GET .../automation/runs` | `AutomationRunsPage.tsx` | **Implemented** |
| AI settings | `/settings/ai` | `GET/PUT .../ai/settings` | `AiSettingsPage.tsx` | **Implemented** |
| AI prompt templates | `/settings/ai/prompt-templates` | `GET/POST/PUT/DELETE .../ai/prompt-templates` | `AiPromptTemplatesPage.tsx` | **Implemented** |
| AI action logs | `/settings/ai/action-logs` | `GET .../ai/action-logs` | `AiActionLogsPage.tsx` | **Implemented** |
| System — disaster recovery | `/system/backups` | `GET/POST .../backups`, schedules, retention, restore | `SystemBackupsPage.tsx` | **Implemented** |
| System — database health | `/system/database` | `GET .../database/status`, tables, migrations | `SystemDatabasePage.tsx` | **Implemented** |
| Import center | `/tools/import` | `GET/POST .../import-export/import`, templates | `ImportCenterPage.tsx` | **Implemented** |
| Import job detail | `/tools/import/jobs/:jobId` | `GET .../import-jobs/{id}`, errors download | `ImportJobDetailPage.tsx` | **Implemented** |
| Export center | `/tools/export` | `POST .../import-export/export` | `ExportCenterPage.tsx` | **Implemented** |
| Export job detail | `/tools/export/jobs/:jobId` | `GET .../export-jobs/{id}/download` | `ExportJobDetailPage.tsx` | **Implemented** |
| System admin (other) | `/system/status`, `/system/metrics`, `/system/logs`, `/system/license` | `GET /api/system/*` | `pages/system/` | **Implemented** |
| Calendar / meetings | `/calendar/*` | Calendar + meetings APIs | `pages/calendar/` | Implemented |
| Communication hub | `/communication/messages`, `/communication/email-templates`, `/communication/sms-templates`, `/communication/whatsapp-settings`, `/communication/whatsapp-campaigns`, `/communication/logs`, `/communication/client-messages`, `/communication/emails`, `/communication/sms`, `/communication/whatsapp`, `/communication/notifications` | Communication APIs + audit | `pages/communication/` | **Implemented** |
| **Mail client** | `/communication/mail/*` | `GET/POST .../mail/*` | `pages/communication/mail/` | **Implemented** |
| **Internal chat** | `/communication/chat` | `GET/POST/PATCH/DELETE .../chat/*`, `GET .../chat/events` (SSE) | `pages/communication/chat/`, `components/chat/` | **Implemented** — requires migration `086` for permissions |
| Reports | `/reports/*` | Preset + builder APIs | `pages/reports/` | **Implemented** (8 categories + custom builder) |
| Report builder | `/reports/builder` | `GET .../reports/builder/sources`, `POST .../reports/custom/preview` | `ReportBuilderPage.tsx` | **Implemented** |
| Saved custom reports | `/reports/saved` | `GET/PUT/DELETE .../reports/custom` | `SavedReportsPage.tsx` | **Implemented** |
| Scheduled reports | `/reports/scheduled` | `GET/POST/DELETE .../reports/schedules` | `ScheduledReportsPage.tsx` | **Implemented** |
| Report run results | `/reports/run/:reportId` | `POST .../reports/custom/{id}/run`, export | `ReportRunResultPage.tsx` | **Implemented** |
| Client portal admin | `/client-portal/*` | Portal access + aggregated client views | `pages/client-portal/` | Implemented |

---

### 7.3 Client create form (example field detail)

| Field | Input | Required | Validation | API field |
|-------|-------|----------|------------|-----------|
| Client type | select | Yes | `company` \| `individual` | `client_type` |
| Display name | text | Yes | non-empty | `display_name` |
| Client code | text | Yes | unique per org | `client_code` |
| GSTIN | text | No | 15-char GST format | `gstin` |
| PAN | text | No | | `pan` |
| Email / phone | text | No | | `email`, `phone` |

**Submit:** `POST /api/organisations/{orgId}/clients` → navigate to client detail on success.

---

### 7.4 Placeholder screens

Routes **not** in `implementedPaths` / `settingsImplementedPaths` (`config/routes.tsx`) render:

- **`PlaceholderPage`** — generic "Coming soon" for most modules
- **`SettingsPlaceholderPage`** — settings-specific stub with title + description
- **SAP GUI auto-placeholders** — any path in `config/sap-gui/departments.ts` not covered by `isShellRouteImplemented()` (`config/sap-gui/implementedRoutes.ts`)

See **§18 Route & Tool Inventory** for the full placeholder list by module.

**Explicit stubs (wired in `routes.tsx` but no backend UI):** Audits Phase 2 roadmap placeholders (`/audits/programs`, `/working-papers`, `/findings`, `/reviews`, `/deliverables`, `/calendar`, `/analytics`, `/settings`) plus SAP GUI auto-placeholders and settings stubs listed in §18.

**Employee sidebar redirects (not stubs):** `/employees/work-allocation` → `/hrms/timesheets`, `/employees/performance` → `/hrms/reports`, `/employees/attendance` → `/hrms/attendance`, plus add/roles/departments → settings.

---

## 8. Database Tables

**PostgreSQL** (main CRM): **~140+ tables** across migrations `001`–`192` (includes Audits Phase 1 `192_audits_module.sql`).

**SQLite** (tools only): `sbi_extractions`, `sbi_transactions` in `PracWebTools/pybackend/data/`.

### 8.0 Recent migrations (088–115)

| Migration | Purpose |
|-----------|---------|
| `088_chat_enterprise.sql` | Chat enterprise extensions |
| `089_notifications_metadata.sql` | Notification metadata |
| `090_chat_security_hardening.sql` | Chat security hardening |
| `091_workflow_instances.sql` | Workflow instance runtime |
| `092_documents_expiry_employee.sql` | Document expiry + employee links |
| `093_compliance_extensions.sql` | Compliance filing extensions |
| `094_approval_requests_extended.sql` | Approval request fields |
| `095_masterdata_permissions.sql` | Master data permissions |
| `096_calendar_reminders.sql` | Calendar reminders |
| `097_user_shortcut_bindings.sql` | Per-user keyboard shortcut overrides |
| `098_operation_internal_notes.sql` | Operation internal notes |
| `099_notifications_enterprise.sql` | Notifications enterprise |
| `100_portal_enterprise.sql` | Portal enterprise features |
| `101_billing_enterprise.sql` | Billing enterprise — `billing_recurring_profiles`, `billing_payment_followups`, `billing_invoice_sequences`, `payments.invoice_id` |
| `102_report_builder.sql` | Advanced report builder — `report_definitions`, `report_runs`, `report_schedules`, `reports.manage` permission |
| `103_document_ocr.sql` | Vault PDF OCR — `document_processing_jobs`, `document_generated_files` |
| `104_service_catalog_builder.sql` | Service catalog builder — `estimated_duration_days`, `service_sop_steps`, `service_workflow_mappings`, `service_billing_mappings`; unique index on `service_default_checklists` |
| `173_service_code_unique.sql` | Unique service `code` per org (when code is non-empty) |
| `105_organisation_settings.sql` | Enterprise org config — `organisation_settings` table (FY, numbering, branding JSONB, working days, modules, notification defaults) |
| `106_automation_rules.sql` | Task automation — `automation_rules`, `automation_rule_runs`, `automation.view` / `automation.manage` permissions |
| `107_system_backup_enterprise.sql` | Enterprise DR — `system_backup_jobs`, `system_backup_schedules`, `system_backup_retention` |
| `108_import_export_center.sql` | Import/export center — `import_jobs`, `export_jobs`, `import_templates`, `importexport.*` permissions |
| `109_security_center.sql` | Security center tables + permissions |
| `110_sla_module.sql` | SLA policies, assignments, events, breaches + permissions; migrates `org_sla_rules` |
| `111_ai_module.sql` | AI settings, prompt templates, action logs |
| `112_performance_indexes.sql` | Performance indexes (phase 1) — invoices `(organisation_id, due_date)`, tasks `(organisation_id, created_at)`, documents `(organisation_id, status, expires_at)`, mail `(organisation_id, received_at)` + starred partial index; see §15.1 |
| `175_performance_indexes_phase2.sql` | Performance indexes (phase 2) — client child FKs `client_checklist_assignments(client_id)`, `client_compliance(client_id)`, `client_contacts(client_id)`, `client_banking(client_id)`; `invoices(client_id, status)`; `payments(organisation_id, created_at)`; see §15.1 |
| `113_support_desk.sql` | Support desk fields + `support.*` permissions |
| `114_retention_module.sql` | Retention policies, archival jobs, archived records |
| `115_subscription_licensing.sql` | `subscription_plans`, `organisation_license_usage`, `feature_flags` |
| `117_client_manager_roles.sql` | Client manager assignments (primary/secondary managers per client) |
| `139_client_agreements.sql` | Client agreements — `client_agreements`, versions, services, renewals; `agreements.view` / `agreements.manage` permissions |
| `120_tasks_professional_board.sql` | Task board extensions — `task_subtasks`, `task_dependencies`, `task_attachments`; board API at `GET .../tasks/board` |
| `189`–`191` (expense fields) | Expense claim `subcategory`, `paid_by`, matter/task/service links; settings `expenseSubcategories` |
| `192_audits_module.sql` | **Audits (engagements)** — `audit_auditors`, contacts, appointments, engagements, team, milestones, document links, status history, reference sequences; `audits.*` permissions. Distinct from `audit_logs` |

#### Billing enterprise tables (`101`)

| Table | Purpose |
|-------|---------|
| `billing_recurring_profiles` | Recurring invoice profiles: client, frequency (`monthly`/`quarterly`/`yearly`), `next_run_date`, amounts, `due_days`, `auto_submit_approval`, status (`active`/`paused`) |
| `billing_payment_followups` | Scheduled payment reminders: client, optional `invoice_id`, `followup_date`, channel (`email`/`phone`/`whatsapp`/`other`), status (`planned`/`completed`/`cancelled`) |
| `billing_invoice_sequences` | Per-org sequence counters (`organisation_id`, `sequence_type`, `prefix`, `next_value`) — reserved for future numbering |
| `payments.invoice_id` | FK to `invoices` — used to compute outstanding for aging |

#### Report builder tables (`102`)

| Table | Purpose |
|-------|---------|
| `report_definitions` | Saved custom report: `name`, `description`, `source_type`, `selected_columns`, `filters`, `grouping`, `sorting`, `visibility` (`private`/`organisation`), `created_by_user_id` |
| `report_runs` | Execution history: `report_definition_id`, `status`, `row_count`, `run_by_user_id`, timestamps |
| `report_schedules` | Automation: `frequency` (`daily`/`weekly`/`monthly`), `day_of_week`, `day_of_month`, `run_time`, `next_run_at`, `last_run_at`, `is_active` |

**Note:** Legacy `report_configs` (migration `032`) stores preset category filter bookmarks; `report_definitions` is the advanced custom builder store.

#### Service catalog builder tables (`104`, `173`)

| Table | Purpose |
|-------|---------|
| `service_sop_steps` | Structured SOP steps per service: `sort_order`, `title`, `description`, `estimated_hours`, `is_required` |
| `service_workflow_mappings` | One default `workflow_template_id` per service |
| `service_billing_mappings` | One default billing item per service: `billing_item_id`, `quantity`, `unit_price_override` |
| `service_default_checklists` | One default `checklist_template_id` per service (migration `064`; unique index in `104`) |
| `service_required_documents` | Required client documents per service (migration `064`) |
| `services.estimated_duration_days` | Catalog timeline field (backfilled from `default_due_days` / `tat_days`) |
| `idx_services_org_code_unique` | Partial unique index on `(organisation_id, lower(trim(code)))` where code set (`173`) |

#### Organisation settings tables (`105`)

| Table / column | Purpose |
|----------------|---------|
| `organisation_settings` | PK `organisation_id` — enterprise config row per org |
| `financial_year_start_month`, `timezone`, `date_format`, `currency` | Regional / FY settings |
| `invoice_prefix`, `invoice_next_number`, `document_prefix`, `document_next_number` | Numbering (billing reads invoice prefix) |
| `default_email_from`, `default_email_reply_to` | Email defaults |
| `branding` JSONB | Logo URL, colors, invoice/portal text |
| `working_days` JSONB | Weekday flags + `holidays[]` (SLA timer) |
| `enabled_modules` JSONB | CRM module toggles (`clients`, `billing`, `documents`, …) |
| `notification_defaults` JSONB | Default email/digest preferences |

**Related (legacy sync):** `org_branding` (`077`), `portal_branding_settings` (portal enterprise), `org_billing_settings` (numbering sync on update).

#### Task automation tables (`106`)

| Table | Purpose |
|-------|---------|
| `automation_rules` | Rule definition: `organisation_id`, `name`, `trigger_type` (8 values), `conditions` JSONB, `actions` JSONB, `is_active`, `created_by` |
| `automation_rule_runs` | Execution log: `rule_id`, `trigger_type`, `trigger_entity_type`/`trigger_entity_id`, `status`, `is_test`, `actions_executed` JSONB, `error_message` |

**Permissions:** `automation.view` (owner/admin/manager/staff read); `automation.manage` (owner/admin/manager write).

#### Enterprise disaster recovery tables (`107`)

| Table | Purpose |
|-------|---------|
| `system_backup_jobs` | Backup history: `filename`, `source` (`manual`/`scheduled`), `reason`, `status`, `size_bytes`, `created_by_user_id`, `schedule_id`, `error_message`, `restore_log`, timestamps |
| `system_backup_schedules` | Scheduled backups: `name`, `frequency` (`daily`/`weekly`), `run_at_time` (UTC `HH:MM`), `day_of_week`, `enabled`, `last_run_at`, `next_run_at` |
| `system_backup_retention` | Singleton policy (`id=1`): `max_backups` (default 30), `retention_days` (default 90), `auto_prune` |

**Access:** No org-scoped permissions — all enterprise backup APIs require **system admin** (`adminProtect`: JWT + localhost + cockpit admin when admins exist).

#### Import / export center tables (`108`)

| Table | Purpose |
|-------|---------|
| `import_jobs` | Import run: `import_type`, `status`, file path, counts, `preview_json`, `errors_json`, `error_report_path` |
| `export_jobs` | Export run: `export_type`, `format` (`csv`/`xlsx`), `filters_json`, output file metadata |
| `import_templates` | Seeded template metadata per import type: `columns_json`, `sample_row_json` |

**Permissions:** `importexport.view` (owner/admin/manager/staff); `importexport.import` / `importexport.export` (owner/admin/manager).

#### SLA module tables (`110`)

| Table | Purpose |
|-------|---------|
| `sla_policies` | Named SLA rules: `entity_type`, response/resolution minutes, `business_hours_only`, optional `priority` / `client_id` / `service_id` |
| `sla_assignments` | One timer per entity (`entity_type`, `entity_id`): due timestamps, response/resolved milestones, `status` |
| `sla_events` | Assignment timeline: created, due, first response, resolved, at-risk, breached |
| `sla_breaches` | Breach records: `breach_type` (`response` / `resolution` / `at_risk`), `notified`, optional acknowledgement |

**Permissions:** `sla.view` (owner/admin/manager); `sla.manage` (owner/admin). Migrates legacy `org_sla_rules` into `sla_policies`. Full API reference: §5.19.

#### AI module tables (`111`)

| Table | Purpose |
|-------|---------|
| `ai_provider_settings` | One row per org: `provider_name`, `encrypted_api_key`, `model_name`, `is_enabled`, `mock_mode` |
| `ai_prompt_templates` | Org templates: `action_type`, `name`, `system_prompt`, `user_prompt_template`, `is_active` |
| `ai_action_logs` | Action audit: `user_id`, `action_type`, entity ref, provider/model, `token_estimate`, `status` (`success`/`failed`/`mock`), `error_message`, `output_preview` |

**Permissions:** `ai.view` (owner/admin/manager); `ai.manage` (owner/admin); `ai.use` (owner/admin/manager). Full API reference and security notes: §5.20 · [`backend/internal/ai/SECURITY.md`](backend/internal/ai/SECURITY.md).

#### Document OCR tables (`103`)

| Table | Purpose |
|-------|---------|
| `document_processing_jobs` | Vault OCR job: `document_id`, `upstream_job_id`, `mode`, `status`, progress fields, `generated_file_id`, `output_document_id`, `started_by` |
| `document_generated_files` | Persisted DOCX: `source_document_id`, `processing_job_id`, storage path, optional `output_document_id` after attach |

**Note:** pybackend still keeps in-memory OCR jobs (lost on restart); Postgres tables track vault-integrated jobs and persisted outputs.

### 8.0a Recent migrations (082–087)

| Migration | Table / change | Purpose |
|-----------|------------------|---------|
| `082_org_master_data_items.sql` | `org_master_data_items` | Org-scoped master data lookups |
| `083_system_metrics_history.sql` | `system_metrics_history` | Persisted server metrics samples; scheduler + retention purge (`SYSTEM_METRICS_*` env) |
| `084_office_visitors.sql` | `office_visitors` | Office visitor register (check-in/out) |
| `086_create_chat_module.sql` | `chat_*` tables + permissions | Org-scoped internal chat |
| `087_create_chat_attachments.sql` | `chat_attachments` | Chat file attachments |

#### Chat tables (086–087)

| Table | Purpose |
|-------|---------|
| `chat_conversations` | Thread metadata: type, title, status, `last_message_id`, `last_message_at` |
| `chat_participants` | Staff/portal participants; `last_read_message_id`, `archived_at` |
| `chat_messages` | Text/system/file messages; soft delete (`is_deleted`, `deleted_at`) |
| `chat_entity_links` | Link conversation to CRM entity (`client`, `task`, `enquiry`, …) |
| `chat_attachments` | Stored file metadata + `storage_key` (local or S3); download via authenticated API only |

#### `office_visitors` (084)

| Column | Type | Notes |
|--------|------|-------|
| id | SERIAL | PK |
| organisation_id | INTEGER | FK → organisations |
| name | TEXT | Required |
| phone, purpose | TEXT | Optional text |
| status | TEXT | `checked_in` \| `checked_out` |
| checked_in_at, checked_out_at | TIMESTAMPTZ | Check-in default NOW() |
| created_by_user_id | INTEGER | FK → users (nullable) |
| created_at, updated_at | TIMESTAMPTZ | |

#### `system_metrics_history` (083)

| Column | Type | Notes |
|--------|------|-------|
| id | BIGSERIAL | PK |
| cpu_percent | NUMERIC | Nullable |
| memory_used, memory_total | BIGINT | |
| disk_used, disk_total | BIGINT | Nullable |
| goroutines | INTEGER | |
| uptime_seconds | BIGINT | |
| captured_at | TIMESTAMPTZ | Indexed DESC |

### Tables explicitly NOT found in main DB

| Expected name | Status | Actual / notes |
|---------------|--------|----------------|
| `uploaded_files` | **Missing** | Use `documents`, `client_documents`, `document_versions` |
| `processing_jobs` | **Partial** | Generic name not used; vault OCR uses `document_processing_jobs` (103). pybackend OCR jobs remain in-memory only. |
| `api_logs` | **Missing** | File logs in `LOG_DIR` |
| `error_logs` | **Missing** | File logs in `LOG_DIR` |
| `bank_statements` | **Missing** | `sbi_extractions` in tools SQLite |
| `gst_files` | **Missing** | GSTR-1 built in-memory / downloaded JSON |
| `extracted_documents` | **Missing** | Tools service only |
| `licenses` | **Missing** | Use `system_licenses`, `cockpit_licenses` |
| `roles` | **Missing** | Roles are string enums on `org_users.role`; permissions in `permissions` + `role_permissions` |
| `app_settings` | **Partial** | Global app settings via env; org config in `organisation_settings` (`105`) + phase 1–3 `org_*` tables |
| `employees` | **Intentionally absent** | No `CREATE TABLE employees` migration. Legacy `internal/employees` repository reads/writes `hrms_employees` instead. |

### 8.0a Employees vs HRMS (resolved)

| Layer | Path / module | Data source | Notes |
|-------|---------------|-------------|-------|
| **Canonical DB** | `hrms_employees` | Migration `048_hrms.sql` (+ `068_hrms_master_data.sql`) | Single employee record per firm staff member |
| **HRMS API** | `/api/organisations/{orgId}/hrms/employees` | `internal/hrms/repo_employees.go` | Use for all new integrations |
| **Legacy API** | `/api/organisations/{orgId}/employees` | `internal/employees/repository.go` | Thin adapter over `hrms_employees`; kept for reports/back-compat |
| **Staff UI — HRMS** | `/hrms/employee`, `/hrms/employee/:id`, `/hrms/employees/:id/360` | `pages/hrms/employees/` | Full HRMS employee CRUD + Employee 360 |
| **Employee 360** | `/hrms/employees/:id/360` | `GET .../hrms/employees/{id}/360` | Permission-filtered aggregate; see §5.8 |
| **Staff UI — Employees nav** | `/employees`, `/employees/:id` | `pages/employees/` | Lists **org users** (`listOrgUsers`), not legacy employees API; detail links to `/settings/users/:id` |
| **Redirects** | `/employees/work-allocation` | → `/hrms/timesheets` | Work allocation / timesheets |
| **Redirects** | `/employees/performance` | → `/hrms/reports` | Performance / HRMS reports |

No duplicate `employees` table will be added. `hrms_employees.org_user_id` links HRMS records to `org_users` where applicable.


### 8.1 Core tables

#### `users` (001)

| Column | Type | Nullable | Default |
|--------|------|----------|---------|
| id | SERIAL | NO | PK |
| username | TEXT | NO | UNIQUE |
| email | TEXT | NO | UNIQUE |
| phone | TEXT | YES | |
| password | TEXT | NO | bcrypt hash |
| address_line1/2, city, state, zip_code | TEXT | YES | |
| created_at | TIMESTAMPTZ | NO | NOW() |
| created_by | TEXT | YES | |

#### `organisations` (002)

| Column | Type | Notes |
|--------|------|-------|
| id | SERIAL | PK |
| name, legal_name, registration_number | TEXT | |
| address fields | TEXT | |
| created_at, updated_at | TIMESTAMPTZ | |

#### `org_users` (003)

| Column | Type | Notes |
|--------|------|-------|
| id | SERIAL | PK |
| organisation_id | INTEGER | FK → organisations |
| user_id | INTEGER | FK → users |
| role | TEXT | owner, admin, member, … |
| status | TEXT | active, inactive |

#### `clients` (004, extended in 014, 022, 069, 070)

| Column | Type | Notes |
|--------|------|-------|
| id | SERIAL | PK |
| organisation_id | INTEGER | FK |
| client_code, client_type, display_name | TEXT | |
| gstin, pan, cin, status | TEXT | |
| authorised_share_capital, paid_up_share_capital | NUMERIC | 069 |
| activity | TEXT | 070 |

---

### 8.2 Full table index (PostgreSQL)

| Table | Migration | Purpose |
|-------|-----------|---------|
| `users` | 001 | Platform accounts |
| `organisations` | 002 | CA firms |
| `organisation_settings` | 105 | Enterprise org config (FY, numbering, branding, modules, working days) |
| `org_users` | 003 | Membership + role |
| `clients` | 004+ | Client master |
| `client_addresses` | 005 | Addresses |
| `client_contacts` | 005 | Contacts |
| `client_banking` | 005 | Bank accounts |
| `client_compliance` | 005, 010 | Compliance records |
| `checklist_templates` | 006 | Templates |
| `checklist_template_items` | 006 | Template items |
| `client_checklist_assignments` | 007 | Assigned checklists |
| `client_checklist_assignment_items` | 007 | Item progress |
| `ops_workflows` | 008, 056, 074 | Operations |
| `workflow_templates` | 075 | Reusable workflow definitions (`internal/workflows`) |
| `workflow_template_steps` | 075 | Ordered steps per workflow template |
| `leads` | 009 | Enquiries/leads |
| `lead_follow_ups` | 063 | Follow-ups |
| `lead_notes` | 063 | Notes |
| `lead_status_history` | 063 | Status history |
| `email_templates` | 012 | Email templates |
| `messages` | 012 | Outbound messages |
| `invoices` | 013+ | Billing |
| `invoice_line_items` | 024 | Line items |
| `invoice_tags` | 029 | Tags |
| `invoice_tag_assignments` | 029 | |
| `payments` | 025, 101 | Receipts; `invoice_id` FK (101) for aging |
| `billing_recurring_profiles` | 101 | Recurring invoice schedules |
| `billing_payment_followups` | 101 | Payment follow-up reminders |
| `billing_invoice_sequences` | 101 | Invoice number sequences (reserved) |
| `credit_notes` | 026 | CN |
| `debit_notes` | 026 | DN |
| `opening_balance_entries` | 042 | Opening balances |
| `ledger_adjustments` | 043 | Adjustments |
| `client_managers` | 015 | RM assignment |
| `client_signatories` | 016 | Signatories |
| `client_documents` | 017 | Legacy client docs |
| `client_portal_access` | 018 | Portal logins |
| `client_groups` | 019 | Groups |
| `client_group_members` | 019 | |
| `client_tags` | 020 | Tags |
| `client_tag_assignments` | 020 | |
| `client_related_persons` | 038 | Owners/directors |
| `client_login_details` | 037 | Encrypted portal creds |
| `client_custom_logins` | 037 | |
| `sms_templates` | 023 | SMS templates |
| `calendar_events` | 031 | Calendar |
| `report_configs` | 032 | Legacy saved preset filter bookmarks |
| `report_definitions` | 102 | Advanced custom report definitions |
| `report_runs` | 102 | Custom report execution history |
| `report_schedules` | 102 | Scheduled custom report runs |
| `tasks` | 033, 065 | Tasks |
| `task_comments` | 065 | |
| `task_status_history` | 065 | |
| `services` | 034, 051, 064, 104, 173 | Service catalog |
| `service_categories` | 051 | |
| `service_subtasks` | 052 | |
| `service_sop_entries` | 054 | Wiki-style SOP feed |
| `service_sop_attachments` | 054 | |
| `service_sop_steps` | 104 | Structured SOP builder steps |
| `service_workflow_mappings` | 104 | Default workflow template per service |
| `service_billing_mappings` | 104 | Default billing item per service |
| `service_pricing` | 064 | Pricing tiers (read via `/detail`) |
| `service_required_documents` | 064 | Required document mapping |
| `service_default_checklists` | 064, 104 | Default checklist template per service |
| `teams` | 035 | Teams |
| `team_members` | 035 | |
| `whatsapp_campaigns` | 036 | |
| `whatsapp_automation_rules` | 036 | |
| `whatsapp_org_settings` | 036 | |
| `ip_*` (10 tables) | 039, 046 | IP portfolio |
| `permissions` | 040 | Permission keys |
| `role_permissions` | 040 | Role matrix |
| `approval_requests` | 041 | Approvals |
| `hrms_*` (20+ tables) | 048, 049, 068 | HRMS |
| `agenda_templates` | 050 | Meetings |
| `meetings` | 050 | |
| `meeting_participants` | 050 | |
| `meeting_minutes` | 050 | |
| `meeting_attachments` | 050 | |
| `notifications` | 053 | |
| `user_notification_settings` | 053 | |
| `portal_support_tickets` | 055 | |
| `portal_support_messages` | 055 | |
| `portal_audit_logs` | 057 | Portal audit |
| `draft_templates` | 059 | Draft desk |
| `drafts` | 059 | |
| `audit_logs` | 061 | Staff system activity trail (**not** Audits engagements) |
| `audit_reference_sequences` | 192 | Audits engagement ref `AUD/{FY}/{n}` |
| `audit_auditors` | 192 | Auditor master (firm / individual) |
| `audit_auditor_contacts` | 192 | Auditor contacts |
| `audit_appointments` | 192 | Client–auditor appointments |
| `audit_engagements` | 192 | Audit engagements |
| `audit_engagement_team_members` | 192 | Engagement team |
| `audit_engagement_milestones` | 192 | Engagement milestones |
| `audit_document_links` | 192 | Links to vault documents |
| `audit_status_history` | 192 | Engagement status timeline |
| `document_folders` | 062 | Vault folders |
| `documents` | 062 | Vault files (S3 keys) |
| `document_versions` | 062 | Version history |
| `document_processing_jobs` | 103 | Vault PDF OCR job tracking |
| `document_generated_files` | 103 | Persisted OCR DOCX outputs |
| `cockpit_admins` | 066 | Cockpit access |
| `cockpit_licenses` | 066 | Cockpit license |
| `system_licenses` | 067 | Deployment license |
| `password_reset_tokens` | 071 | Password reset |
| `mail_accounts` | 072 | Mail client accounts (IMAP/SMTP credentials encrypted) |
| `mail_folders` | 072 | Synced IMAP folders |
| `mail_messages` | 072 | Message headers + lazy body |
| `mail_attachments` | 072 | Attachment metadata (on-demand download) |
| `mail_links` | 072 | CRM entity links |
| `mail_sync_state` | 072 | Per-folder sync cursors |
| `mail_rules` | 072 | Mail rules (JSON conditions/actions) |
| `mail_audit_logs` | 072 | Mail client audit trail |
| `org_master_data_items` | 082 | Org-scoped master data lookups |
| `system_metrics_history` | 083 | Persisted server metrics samples |
| `office_visitors` | 084 | Office visitor register |
| `master_lookup_items` | 051 | Lookup data |

> Dropped: `client_opening_balances` (027) — superseded by `opening_balance_entries`.

---

### 8.3 Tools SQLite tables

#### `sbi_extractions`

| Column | Type | Notes |
|--------|------|-------|
| id | VARCHAR(36) | PK (UUID) |
| created_at | DATETIME | |
| filename | VARCHAR(512) | |
| pdf_content | BLOB | Original PDF |
| account_holder, account_number, ifsc, branch | VARCHAR | |
| statement_period, opening/closing/cleared_balance | VARCHAR | |
| transaction_count | INTEGER | |
| warnings | TEXT | JSON array |

#### `sbi_transactions`

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER | PK autoincrement |
| extraction_id | VARCHAR(36) | FK → sbi_extractions |
| sequence | INTEGER | Order |
| post_date, value_date, description | | |
| cheque_reference, debit, credit, balance, remarks | | |

---

## 9. Database ERD / Relationship Summary

```mermaid
erDiagram
    users ||--o{ org_users : "belongs to"
    organisations ||--o{ org_users : "has members"
    organisations ||--o{ clients : "manages"
    clients ||--o{ client_addresses : has
    clients ||--o{ client_contacts : has
    clients ||--o{ client_banking : has
    clients ||--o{ client_compliance : has
    clients ||--o{ client_documents : has
    clients ||--o{ ops_workflows : "work on"
    clients ||--o{ client_checklist_assignments : assigned
    checklist_templates ||--o{ client_checklist_assignments : "snapshot from"
    organisations ||--o{ invoices : bills
    clients ||--o{ invoices : "billed to"
    invoices ||--o{ invoice_line_items : contains
    invoices ||--o{ payments : "paid by"
    organisations ||--o{ documents : "vault"
    clients ||--o{ documents : "scoped"
    users ||--o{ audit_logs : "performs"
    organisations ||--o{ audit_logs : "scoped"
    client_portal_access }o--|| clients : "login for"
    system_licenses ||--|| organisations : "limits deployment"
    sbi_extractions ||--o{ sbi_transactions : contains
```

**Key relationships:**

- One **user** can belong to many **organisations** via `org_users`
- One **organisation** has many **clients**, **invoices**, **tasks**, **HRMS employees**
- One **client** has many sub-resources (addresses, contacts, banking, documents, operations)
- One **checklist template** can be assigned many times → `client_checklist_assignments`
- One **invoice** has many **line items** and **payments**
- **Audit logs** track actions by `user_id` scoped to `organisation_id`
- **Portal access** links a login to exactly one **client**
- **License** (`system_licenses`) constrains deployment-wide features (max users, enabled modules)
- **SBI extractions** (tools DB) store one PDF and many **transactions**

---

## 10. Environment Variables

### Backend (`backend/.env`)

| Variable | Example | Required | Purpose |
|----------|---------|----------|---------|
| `APP_NAME` | `backend` | No | App name |
| `APP_ENV` | `development` | No | `development` \| `production` |
| `APP_PORT` | `8000` | No | HTTP port (default **8000** if unset) |
| `DB_URL` | `postgresql://...` | Yes* | PostgreSQL connection string |
| `DB_host`, `DB_port`, `DB_user`, `DB_password`, `DB_name` | | Yes* | Alternative to `DB_URL` |
| `JWTKEY` | random 32+ chars | **Yes** | JWT signing secret |
| `CREDENTIALS_ENCRYPTION_KEY` | base64 32 bytes | For portal creds | AES-256-GCM for govt portal passwords |
| `ALLOWED_ORIGINS` | `http://localhost:5173,...` | No | CORS origins (comma-separated) |
| `ALLOWED_HOSTS` | `[localhost,...]` | No | Legacy alias for origins |
| `FRONTEND_PUBLIC_URL` | `http://localhost:5173` | **Yes in prod** | Password reset links |
| `CLIENT_PORTAL_URL` | `https://portal.example.com/login` | **Yes in prod** | Portal invitation emails |
| `ALLOW_PUBLIC_SIGNUP` | `true` (dev) / `false` (prod) | No | Staff self-registration; **must be false in production** |
| `TRUST_PROXY` | `false` (dev) / `true` (prod) | **Yes behind Nginx** | Rate limits use `X-Real-IP` / `X-Forwarded-For` |
| `DEBUG` | `True` | No | Debug flag |
| `COCKPIT_ALLOW_REMOTE` | `false` | No | Allow cockpit APIs from non-localhost |
| `SYSTEM_ALLOW_REMOTE` | `false` | No | Allow `/api/system/*` from non-localhost |
| `BOOTSTRAP_ADMIN_ENABLED` | `false` | No | Allow bootstrap-admin after first admin |
| `LICENSE_HMAC_SECRET` | | For licenses | HMAC for license key validation; required for `POST .../system/license/activate` and `go run ./cmd/genlicense` |
| `LOG_DIR` | `./logs` | No | Log file directory |
| `LOG_RETENTION_DAYS` | `30` | No | Log retention |
| `SYSTEM_METRICS_RETENTION_DAYS` | `30` | No | Metrics history retention |
| `SYSTEM_METRICS_SAMPLE_MINUTES` | `5` | No | Metrics sampling interval |
| `BACKUP_DIR` | `./backups` | No | DB backup directory |
| `IMPORT_EXPORT_DIR` | `data/import-export` | No | Import/export job files (per-org subdirs) |
| `TOOLS_API_URL` | `http://localhost:8100` | No | Pracsphere Tools pybackend URL (server-side only) |
| `TOOLS_PROXY_ENABLED` | `true` | No | Enable CRM → tools proxy routes |
| `TOOLS_MAX_UPLOAD_MB` | `50` | No | Max PDF upload size for proxied tool requests |
| `CHAT_MAX_UPLOAD_MB` | `25` | No | Max chat attachment size |
| `VAULT_MAX_UPLOAD_MB` | `64` | No | Max document vault upload size |
| `AWS_REGION` | `ap-south-1` | No | S3 region |
| `AWS_S3_BUCKET` | `pracshpere` | No | Document storage bucket |
| `TWILIO_ACCOUNT_SID` | | No | SMS/WhatsApp |
| `TWILIO_AUTH_TOKEN` | | No | |
| `TWILIO_SMS_FROM` | | No | |
| `TWILIO_WHATSAPP_FROM` | | No | |
| `TWILIO_DISABLED` | `true` | No | Log-only SMS mode |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | | No | Email |
| `SMTP_DISABLED` | | No | Log-only email mode |
| `GST_LOOKUP_URL` | | No | External GSTIN lookup API |
| `PRACSPHERE_ENV_FILE` | path | No | Override .env path (cockpit) |

**Production template:** copy [.env.production.example](.env.production.example) → `backend/.env`. Startup validation (`platform/config/validate.go`) runs when `APP_ENV=production`. See §15.3.

\* Provide either `DB_URL` or individual `DB_*` variables.

### Frontend (`frontend/.env`)

| Variable | Example | Required | Purpose |
|----------|---------|----------|---------|
| `VITE_API_URL` | | No | API base; empty = Vite proxy |
| `VITE_DEV_API_PROXY` | `http://localhost:8000` | No | Proxy target (match `APP_PORT`) |
| `VITE_HRMS_USE_MOCK` | `false` | No | Mock HRMS data |
| `VITE_TOOLS_APP_URL` | `http://localhost:4000` | No | Standalone tools SPA URL for `/tools/*` launcher |
| `VITE_CLIENT_PORTAL_URL` | `https://portal.example.com/login` | **Prod build** | Portal login URL in staff CRM copy-link UI (`config/portalUrl.ts`) |

### Client Portal (`clientPortal/.env`)

| Variable | Example | Required | Purpose |
|----------|---------|----------|---------|
| `VITE_API_URL` | | No | API base |
| `VITE_DEV_API_PROXY` | `http://localhost:8000` | No | Dev proxy |
| `VITE_PORTAL_USE_MOCK` | `false` | No | Offline mock auth |

### Cockpit (`cockpit/.env`)

| Variable | Example | Required | Purpose |
|----------|---------|----------|---------|
| `VITE_API_URL` | `http://127.0.0.1:8000` | No | Go API URL |
| `VITE_DEV_API_PROXY` | `http://127.0.0.1:8000` | No | Vite proxy |

### Tools pybackend (`PracWebTools/pybackend/.env`)

| Variable | Example | Required | Purpose |
|----------|---------|----------|---------|
| `APP_PORT` | `8100` | No | Listen port |
| `ALLOWED_ORIGINS` | `http://localhost:4000` | No | CORS |
| `DATABASE_URL` | `sqlite:///./data/sbi_extractions.db` | No | SBI storage |
| `TESSERACT_CMD` | path | For OCR | Tesseract binary |
| `POPPLER_PATH` | path | No | PDF rendering |
| `AI_CLEANUP_API_KEY` | | No | AI Enhanced OCR |
| `AI_CLEANUP_BASE_URL` | | No | OpenAI-compatible API |
| `AI_CLEANUP_MODEL` | `gpt-4o-mini` | No | |
| `DEBUG_OCR_TABLES` | `false` | No | Save debug overlays |

### Tools frontend (`PracWebTools/toolsFrontend/.env`)

| Variable | Example | Required | Purpose |
|----------|---------|----------|---------|
| `VITE_PYBACKEND_URL` | `http://localhost:8100` | No | Direct pybackend URL; unset = proxy |

---

## 11. Run Instructions

### Prerequisites

- Go 1.26+
- Node.js 20+
- PostgreSQL
- (Optional) Rust — for Tauri desktop
- (Optional) Tesseract + Poppler — for tools OCR

### Backend setup & run

```bash
cd backend
cp .env.example .env    # edit DB_URL, JWTKEY, etc.
go mod download
go run ./cmd/api
```

Verify:

```bash
curl http://localhost:8000/health
```

Migrations run **automatically** on startup from `platform/db/migrations/`.

**Chat setup:** Restart the backend after pulling chat code so migrations **`086`** and **`087`** apply. Without `086`, users see "Access restricted" on `/communication/chat` because `communication.chat.view` is missing from `permissions` / `role_permissions`. Confirm in startup logs: `db: applied migration 086_create_chat_module.sql`.

### Backend tests & build

```bash
cd backend
go test ./...
go build ./...
```

### Frontend tests & build

```bash
cd frontend
pnpm install
pnpm test          # Vitest — 32 behavior tests (see TESTING.md)
pnpm typecheck
pnpm lint
pnpm build
```

Full testing guide: [TESTING.md](TESTING.md).

### Production deployment

See **§15.3** and [deploy/production/README.md](deploy/production/README.md). Quick path:

```bash
cp .env.production.example backend/.env   # fill secrets
cd backend && go build -o pracsphere-api ./cmd/api
cd frontend && pnpm install --frozen-lockfile && VITE_CLIENT_PORTAL_URL=https://portal.example.com/login pnpm build
cd clientPortal && pnpm install --frozen-lockfile && pnpm build
# Deploy dist/ to Nginx; proxy /api to 127.0.0.1:8000; set TRUST_PROXY=true on backend
```

Pre-go-live checklist: [deploy/production/HARDENING.md](deploy/production/HARDENING.md).

### Frontend setup & run

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open http://localhost:5173

**Dev proxy:** Vite forwards `/api` to `VITE_DEV_API_PROXY` (default `http://127.0.0.1:8000`). If the browser console shows `net::ERR_CONNECTION_REFUSED` on `/api/organisations/.../chat/conversations` (or other API paths), start the Go backend first (`go run ./cmd/api`) and confirm `curl http://localhost:8000/health` returns **200**. After backend or frontend task/chat fixes, restart the Go API and hard-refresh the browser (`Ctrl+Shift+R`) so Vite does not serve a stale bundle (e.g. old antd `List` warnings).

### Frontend production build

```bash
cd frontend
npm run build
npm run preview
```

### Tauri desktop app

```bash
cd frontend
npm install
npm run tauri:dev      # development
npm run tauri:build    # Windows installer
```

Or from repo root:

```powershell
.\scripts\build-desktop.ps1
```

Installer: `frontend/src-tauri/target/release/bundle/nsis/*.exe`

### Client portal

```bash
cd clientPortal
cp .env.example .env
pnpm install
pnpm dev
```

Open http://localhost:5174

### Tools suite

```bash
# Terminal 1 — Python API
cd PracWebTools/pybackend
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt
cp .env.example .env
python run.py

# Terminal 2 — Tools UI
cd PracWebTools/toolsFrontend
pnpm install
pnpm dev
```

Open http://localhost:4000

### Cockpit

```bash
cd cockpit
cp .env.example .env
npm install
npm run dev
```

### Database migration (manual)

Normally automatic. System API (localhost): `POST /api/system/database/migrations/run`

Inspect applied migrations via PostgreSQL or `GET /api/system/database/migrations` (system API).

### CI

GitHub Actions workflow [`.github/workflows/go.yml`](.github/workflows/go.yml) on push/PR to `main`:

| Job | Steps |
|-----|--------|
| **backend** | `go build ./...`, `go test ./...` |
| **frontend** | `pnpm install --frozen-lockfile`, `pnpm typecheck`, `pnpm test`, `pnpm lint`, `pnpm build` |
| **client-portal** | `pnpm install --frozen-lockfile`, `pnpm test`, `pnpm build` |

See [TESTING.md](TESTING.md) for local commands and coverage map.

---

## 12. Feature Status

### Completed Features

- User auth (login, JWT, forgot/reset password; signup service exists but route not registered — `/request-access` UI)
- Multi-organisation support with org users and roles
- Full client master (wizard, sub-resources, GSTIN lookup, photos, portal credentials)
- **Client 360** — permission-filtered aggregate API + `/clients/:id/360` dashboard (compliance, tasks, operations, documents, billing, mail, chat, portal, support, timeline; see §5.3)
- **Client agreements** — engagement letters, retainership, renewals, version history (`139_client_agreements.sql`; `/agreements`, `/agreements/renewals`; see §5.3)
- **Audits (engagements, Phase 1–2 core)** — auditor master, appointments, engagements, teams, milestones, programs, working papers, findings, sign-off, deliverables, portal publish (`192`–`198`; `/audits/*`; permissions `audits.*`; see §5.3). Distinct from system Audit Logs
- **Manager portfolio** — relationship-manager client grid with filters (`GET .../clients/managers/portfolio`; see §5.3)
- **Public marketing site** — landing, features, pricing, contact at `/`, `/features`, `/pricing`, `/contact`; CA/tax-focused SaaS UI; demo form is client-side until public lead API exists (see §7.1, §18.4n)
- **Testing & QA foundation** — Go service/handler unit tests for auth, permissions, clients, billing, checklists, workflows, documents, chat, notifications; Vitest for login validation, command palette, AppShell, client list states, billing table, chat messages, nav permission filtering; CI runs full matrix (see §15.2, [TESTING.md](TESTING.md))
- **Employee 360** — permission-filtered HRMS aggregate + `/hrms/employees/:id/360` (attendance, leave, tasks, payroll, expenses, timesheets, operations, activity; canonical `hrms_employees`; see §5.8)
- **Attendance Control Center** — `/dashboard/attendance` tabbed workspace; see §5.8 / §18.4m
- Checklist templates and client assignments
- Operations / active works
- Enquiries/leads with follow-ups and conversion
- Billing: invoices, proforma, payments, ledger, CN/DN, opening balances, adjustments, challans, **outstanding aging**, **recurring invoice scheduler**, **GST preview**, **formatted tax invoice PDF/print/share**, **opening balance voucher preview/export**, **receipt vouchers**, **receipt list** (create modal + view drawer), **payment follow-ups**, **invoice submit-for-approval**, **invoice list CSV/XLSX/PDF export**, **fee quote builder** (convert to proforma/invoice, email, discount approvals)
- Document vault with S3 and folders; **vault-integrated PDF OCR** (one-click from PDF, attach as `Generated/OCR`, job history)
- Tasks with comments and status history; **task dashboard** with FY-filtered aggregates, board view, and drill-down list filters (`assignment`, `aging_bucket`, `is_chargeable`; see §5.7); **task board (Kanban)** with subtasks, dependencies, and attachments (`120_tasks_professional_board.sql`)
- Service catalog with structured SOP builder, required documents, default checklist/workflow/billing mappings, subtasks, and pricing
- HRMS (attendance punch, leave, payroll, hierarchy, settings)
- **Attendance Control Center** — tabbed `/dashboard/attendance` workspace (12 KPI cards, punch with 4 work modes, team table, timeline drawer, regularisation flow, monthly calendar/summary; 16 new backend stubs — see §5.8)
- **My Expense** — employee expense claims at `/expenses` (book, add, policies, reimbursements, reports; app-shell sidebar department; legacy `/hrms/expenses` redirect)
- IP portfolio (trademarks, patents, copyrights, designs, renewals, hearings)
- Calendar events and meetings module
- Draft desk with PDF/DOCX export
- Client portal SPA (`clientPortal/`) and staff `/client-portal/*` admin module
- Permissions matrix API (all modules incl. IP, HRMS, mail — migration `076`)
- Audit log tables and list APIs (system activity — **not** the Audits engagement module)
- Notifications with schedulers
- Communication (email/SMS templates, WhatsApp settings)
- **Mail client** — IMAP/SMTP accounts, inbox/sent/drafts, compose, shared mailboxes, background sync, CRM linking (`mail_links`), rules skeleton, audit logs
- **Internal chat** — direct/group/entity-linked conversations, quick chat widget, full `/communication/chat` page, attachments, unread badges, in-app notifications, SSE realtime with polling fallback
- Reports run/export APIs
- **Advanced report builder** — 7 whitelisted data sources, column/filter pickers, preview without save, saved definitions, CSV/XLSX export, schedules, audit logging (`102_report_builder.sql`)
- **Enterprise disaster recovery** — backup history, schedules, retention, manual backup with reason, restore wizard with health gate + confirmation phrase, authenticated download (`107_system_backup_enterprise.sql`)
- Tauri desktop CRM
- Application shell (Office-style chrome) with SAP transaction codes and department navigation
- CRM tools hub with deep-links to tools frontend
- Client groups & tags pages
- Communication hub pages (message logs, templates, provider settings, test send, WhatsApp settings/campaigns, audit trail)
- Reports UI — **implemented** for leads, clients, services, operations, finance, HRMS, tasks, and employees
- Visitor register (`/visitors`)
- System metrics history chart (`/system/metrics`)
- Tools: SBI extractor, Phoenix GSTR-1, PDF OCR to DOCX (standalone hub + **document vault integration**), Tally invoice extractor
- **Support desk** — staff `/support/*`, merge/assign/internal notes, portal ticket APIs
- **Retention & archival** — policies, preview, archive jobs, restore (`/settings/retention`)
- **Task automation rules** — 8 triggers (event hooks + scheduler), 6 actions, rule builder with conditions/actions/test modal, execution log, dedupe + depth guards (`106_automation_rules.sql`)
- **SLA module** — policies, assignments, timers, breaches, dashboard/reports, notifications, portal ticket SLA (`110_sla_module.sql`; `/sla/*`)
- **AI assistant foundation** — provider abstraction, mock mode default, prompt templates, action logs, assistant panel (`111_ai_module.sql`; `/settings/ai/*`; permissions `ai.view` / `ai.manage` / `ai.use`; no hardcoded OpenAI/Anthropic)
- **Security center** — dashboard, login activity, active sessions, failed logins, password policy, permission history, API activity summary (`109_security_center.sql`; `/security/*`)
- **Import / export center** — 7 import types, dry-run preview, duplicate detection, error CSV, 8 export types including documents metadata (`108_import_export_center.sql`)
- **Performance optimizations** — DB indexes (`112` phase 1, `175` phase 2), chat list batch enrichment, mail inbox pagination/debounce, billing filter debounce, lazy route chunks, slow-request logging, communication message list cap (`?limit=500`), message logs column memoization, **SSE-safe request logging** (`statusRecorder` implements `http.Flusher`; see §13.8, §15.1)
- **Organisation settings (enterprise config center)** — FY/timezone/currency, branding with logo upload, invoice/document numbering, module toggles, working days, notification defaults; CRM + portal runtime theming
- **License usage dashboard** — `/settings/license` (plan limits vs usage)
- **Mobile/PWA** — manifests, mobile shell CSS, camera upload (partial)
- **Production deployment** — config validation, health/ready probes, auth rate limits, Docker/Nginx samples, env templates, `TRUST_PROXY`, portal URL config (`config/portalUrl.ts`); see §15.3, [deploy/production/HARDENING.md](deploy/production/HARDENING.md)

### Partially Completed Features

- **Attendance Control Center backend** — 16 extended handlers in `handlers_attendance_ext.go` return typed stubs (empty arrays / sample policy defaults); punch + dashboard endpoints are live; regularisation persist, geo compliance, shift coverage, and pattern detection need repository wiring (see §5.8)
- **License enforcement** — module gates on HRMS/billing/AI only; other modules rely on RBAC until extended
- **Security Center enforcement** — session revoke, password policy, and lockout settings are visible/editable but not yet enforced in JWT auth or login flows; 2FA is DB foundation only (see §5.18)
- **SLA timers** — business-hours math is approximate; `service` entity has policies but no auto-assign hook; breach notifications go to assignee only (see §5.19)
- **AI assistant foundation** — mock-only by default; no live provider factories shipped in core; metadata-only context; single-shot actions (no streaming/chat); not embedded on all entity detail tabs yet (see §5.20)
- **Retention restore** — snapshot-based; document files never auto-deleted
- Global master-data API (`/api/master-data`) — now gated via `ProtectAnyInUserOrgs` (verify deployment)
- Email/SMS delivery — depends on SMTP/Twilio config; dev log-only mode without credentials
- Mail client attachment storage — metadata synced; full attachment download stub (explicit download API only)
- Mail rules engine — CRUD exists; rule execution not fully automated yet
- Chat message delete — backend soft-delete API exists; **no delete action in chat UI yet**
- Entity-linked chat panels (client/task/enquiry tabs) — REST polling only; main `ChatContext` uses SSE + slower poll fallback
- **Ant Design 6 prop migrations** — ongoing; deprecated props (`message`→`title`, `width`→`size`, `direction`→`orientation`, `dropdownRender`→`popupRender`, `destroyOnClose`→`destroyOnHidden`, `onDropdownVisibleChange`→`onOpenChange`, `List`→`Flex`/custom markup, static `message.*`/`Modal.confirm`→`App.useApp()`, etc.) still appear in many components (e.g. `Client360Page.tsx`, `LedgerPage.tsx`); **fixed** in `TaskDetailDrawer.tsx`, `TaskCommentsTimeline.tsx`, `EntityNotesPanel.tsx`, `ConvertEnquiryModal.tsx`, `EnquiryDetailPage.tsx` (`modal.confirm`), `ChatPopup.tsx`, `CallContext.tsx`, `AuthContext.tsx`, `TaskDetailPage.tsx` (form mount guard), `InvoiceListPage.tsx`, `InvoicePreviewDrawer.tsx`, `ReceiptVoucherModal.tsx`, `CreateReceiptModal.tsx`, `ReceiptDetailDrawer.tsx`, **`BulkAssignModal.tsx`**, **`BulkAssignResultModal.tsx`**
- `/communication/shared-inbox` — SAP GUI nav stub (use mail shared inboxes via `/communication/mail/accounts`)
- Settings — `/settings/whatsapp-templates` still renders `SettingsPlaceholderPage`
- Communication WhatsApp templates tab — TODO in `EmailTemplatesPage.tsx`
- Integrations hub — `IntegrationsSettingsPage.tsx` notes missing central API
- PDF tools catalog — previously UI placeholders; **now Active** with pybackend `pdf_basic_tools` + OCR (see [PracWebTools/README.md](PracWebTools/README.md)); many TDS/payroll/legal/accounting helpers remain **frontend-only** (no CRM `toolproxy` yet)
- Visitor register — no `audit_logs` entries on check-in/out yet
- **List-endpoint scalability** — custom report builder (10k rows in memory), communication message logs (capped at 500 — no page/offset yet), chat “load older” messages, client list text search still `ILIKE` on list path (trigram index exists for global search only; see §15.1)

### Planned Features

- **Audits Phase 2** — programs, working papers, findings, review/sign-off, deliverables, calendar, analytics, settings (roadmap placeholders at `/audits/*`); license gate. Client Profile Auditors tab + Client 360 `audits` section already shipped.
- Extend `licensing.Protect` to all paid modules (workflows, compliance, IP, …)
- CRM `toolproxy` coverage for new pybackend routes (bank-statements, conversions, pdf_basic_tools) beyond OCR/SBI/GSTR-1/invoice extract
- Central integrations/OAuth API
- Email/SMS notification automation (in-app notifications covered by task automation rules)
- SAP GUI stubs: launchpad, meetings minutes/agenda, scheduled notification alerts, portal audit log view
- `/settings/whatsapp-templates` settings page

### Broken / Known Issues

| Issue | Severity | Notes |
|-------|----------|-------|
| `internal/leads/routes.go` not registered | Low | Duplicate of enquiries routes |
| `.env.example` contains example DB credentials | Security | Rotate if ever committed to public repo |
| OCR upstream jobs in pybackend are in-memory | Medium | Lost on pybackend restart; vault `document_processing_jobs` + persisted `document_generated_files` survive |
| `internal/analytics/repository.go` uses `cca.template_id` | Low | Same stale column as manager portfolio (fixed there); analytics queries may 500 until aligned |
| Stale `users.display_name` in SQL | Low | `users` has `username` / `email` only — grep backend for `u.display_name` / `cu.display_name` when debugging task/board/agreement/**notes**/**fee-quotes** **500** errors (fixed in tasks, agreements, manager portfolio, **notes**, **fee quotes** as of 1 Jul 2026) |
| Wrong table `organisation_users` | Low | Membership table is `org_users` — grep for `organisation_users` when debugging notes @mention or template assignee lookups (fixed in **notes** as of 1 Jul 2026; may remain in `internal/tasks/templates_repository.go`) |
| Go `nil` slice → JSON `null` on list fields | Low | Empty map lookups (e.g. pipeline stage `items`) marshal as `null` and can crash React `.map` — prefer `[]T{}` in handlers/repos; frontend may defensively use `?? []` (fixed in enquiries pipeline as of 1 Jul 2026) |
| `client_opening_balances` dropped but code may reference | Low | Verify billing code paths |
| Desktop app requires CORS `https://tauri.localhost` | Config | Must be in `ALLOWED_ORIGINS` |

### Remaining TODOs (28 Jun 2026)

| Area | Status | Notes |
|------|--------|-------|
| Extend license module gates | **Pending** | Only HRMS, billing, AI use `licensing.Protect` today |
| Retention restore fidelity | **Partial** | JSON snapshots; conflicts skipped |
| `/settings/whatsapp-templates` | **Redirect** | → `/settings/templates?tab=whatsapp` |
| SAP GUI roadmap (5 paths) | **Roadmap** | See `frontend/docs/route-inventory.md` |
| Chat message delete in UI | **Pending** | API exists |
| Entity-linked chat SSE | **Partial** | Polling only in embedded panels |
| PDF tools (12 pages) | **Done** | Active + `pdf_basic_tools` / OCR in pybackend; see tools README |
| Visitor check-in audit | **Pending** | No `audit_logs` row yet |
| Global command palette search | **Pending** | Nav/actions only, not full-text CRM search |
| Cockpit vs system license tables | **Partial** | Two tables may drift; cockpit UI uses `/api/system/license` |

### Enterprise Stabilization Sprint (29 Jun 2026)

**Build / test matrix (this environment)**

| Check | Result |
|-------|--------|
| `go test ./...` (backend) | **PASS** |
| `go build ./cmd/api` | **PASS** (compile only) |
| `go run ./cmd/api` + migrations | **FAIL** on existing DB — migration `092_documents_expiry_employee.sql` FK type mismatch (`documents_employee_id_fkey`); not introduced by migrations 113–115 |
| `pnpm exec tsc -b --noEmit` (frontend) | **PASS** |
| `pnpm build` (frontend) | **PASS** |
| `pnpm exec tsc -b --noEmit` (clientPortal) | **PASS** |
| `pnpm build` (clientPortal) | **PASS** |
| `pnpm tauri build` | **PASS** — MSI + NSIS installers produced |
| pybackend `GET /health` | **PASS** (`{"status":"ok","service":"pybackend"}`) |
| pybackend `pytest` | **5 failed / 16 passed** — GSTR-1 + Phoenix parser tests missing fixture files (pre-existing) |
| `go test ./internal/toolproxy/...` | **PASS** |

**Route inventory** (`frontend/scripts/route-inventory.json`): SAP GUI **240** paths (**235** implemented, **5** roadmap); legacy sidebar nav **66/66** implemented; settings nav **77/77** implemented (0 placeholders). Regenerate: `cd frontend && node scripts/generate-route-inventory.mjs > scripts/route-inventory.json`.

**Fixes applied this sprint**

- `/client-portal/support-tickets` → redirect to `/support` (removed duplicate `SupportDeskPage` mount)
- `implementedRoutes.ts` — added `/settings/retention`, `/settings/retention/jobs`, `/settings/license`
- `settingsNavigation.ts` — removed duplicate top-level “Archival Jobs” entry
- Command palette — support desk, retention settings, license usage entries; `CRM_PERMISSIONS.supportView` added

**Verified (no code change required)**

- Toolproxy routes registered with `ProtectAny` on billing/reports permissions
- Permissions flow via `useCRMPermissions` + `usePermissions` (owner bypass)
- Audit constants/actions compile; retention + support modules use `audit` package
- Client portal routes unchanged (`/portal/support`, document upload APIs)

### Runtime stabilization (1 Jul 2026)

**Symptoms addressed:** HTTP **500** on SSE streams (`/notifications/events`, `/chat/events`, `/chat/calls/events`); **500** on `GET .../clients/managers/portfolio`, `GET .../agreements`, `GET .../tasks/board`, `POST .../tasks/{taskId}/dependencies` (non-numeric `depends_on_task_id`), `GET/POST/PUT .../notes` (invalid `users.display_name`, broken `RETURNING` SQL, wrong `organisation_users` join); **500** on `GET/POST .../fee-quotes` (`users.display_name` in list SQL; `timestamptz` scan on `created_at`/`updated_at` after create); **500** on `GET .../billing/ledger` (unused SQL bind `$2` / `fiscal_year_start`); **403** on `GET .../hrms/settings` for users with `hrms.employees.view` only; **403** on `DELETE .../tasks/{taskId}/dependencies/{id}` for `tasks.update` users; **400** on `GET .../invoices/export?format=pdf` when API binary predates PDF export; React crash on `LeadPipelinePage` (`Cannot read properties of null (reading 'map')` when pipeline stage `items` was JSON `null`); enquiry **Discussion** tab infinite reload (unstable `participantUserIds` / `onUnreadChange`); empty client/service dropdowns on billing create invoice when branch ≠ topbar org or service master not wired; **billing dashboard** not reflecting new invoices (`draft` excluded from `SumInvoices`/chart); invoice list PDF toolbar showed “not implemented” toast; **dead Add / View buttons** on `/billing/receipt` (no handlers); antd 6 `destroyOnClose` on `BulkAssignModal`; Go mux panic on duplicate OCR job routes; Ant Design 6 console deprecation warnings (partial).

| Area | Fix | Files |
|------|-----|-------|
| SSE streaming | `statusRecorder` in logging middleware now forwards `Flush()` so wrapped `ResponseWriter` satisfies `http.Flusher` | `platform/middleware/logging.go`, `logging_test.go` |
| Vault OCR routes | Canonical top-level poll/download/attach: `documents/ocr/jobs/{jobId}` (removed conflicting `documents/ocr-jobs/{jobId}` registration) | `internal/documents/routes.go`, `frontend/src/api/documentOcr.ts` |
| Manager portfolio SQL | Added missing `WHERE`; `cca.checklist_template_id`; service filter via `service_default_checklists`; template name column `ct.name` | `internal/clients/managers_repository.go` |
| Agreements list SQL | Replaced non-existent `u.display_name`; fixed `LIMIT` placeholder positions after dynamic `WHERE` append | `internal/agreements/repository.go` |
| Ant Design 6 (partial) | `width`→`size`, `message`→`title`, `direction`→`orientation`, `dropdownRender`→`popupRender` in shell/chat/licensing/agreements components | See `frontend/src/components/` and `pages/agreements/` |
| Task dashboard actions | Wired hero view switcher, settings→templates, KPI/aging/priority/assignment/user drill-downs; list API filters for `assignment`, `aging_bucket`, `is_chargeable` | `pages/tasks/TaskDashboardPage.tsx`, `taskDashboardNavigation.ts`, `internal/tasks/filters.go` |
| Task board **500** | Replaced `u.display_name` with `username`/`email`; fixed `ListBoard` row scan to include `source_meeting_id` + `source_action_item_id` from `taskSelectColumns` | `internal/tasks/board_repository.go`, `board_repository_test.go` |
| Task board UI (antd 6) | `Space direction`→`orientation`; `Drawer width`→`size`; deprecated `List`→`Flex` in detail drawer (subtasks, dependencies, attachments) and `TaskCommentsTimeline.tsx` | `TaskBoardPage.tsx`, `components/TaskDetailDrawer.tsx`, `components/TaskCommentsTimeline.tsx` |
| Task dependency **500** | `validTaskID()` on `task_id` / `depends_on_task_id` before DB (non-numeric → **400**); unique `23505` → `ErrInvalidInput`; drawer uses searchable task `Select` from `listTasks` (no raw ID typing) | `extensions_service.go`, `board_repository.go`, `dependency_test.go`, `TaskDetailDrawer.tsx` |
| Task dependency **403** | `DELETE .../dependencies/{id}` required `tasks.delete` while drawer `Remove` gated on `tasks.update` — route now uses `tasks.update` (same as subtask delete) | `extensions_handler.go` |
| Chat UI (antd 6) | `ChatPopup` start-chat modal: `destroyOnClose`→`destroyOnHidden`; `CallContext` call/media errors use `App.useApp().message` instead of static `message.error` | `components/chat/ChatPopup.tsx`, `context/chat/CallContext.tsx` |
| Auth UI (antd 6) | Global API **403** handler in `AuthContext` uses `App.useApp().message.warning` instead of static `message.warning` | `context/AuthContext.tsx` |
| Entity notes **500** (list) | Replaced `cu.display_name` / `uu.display_name` with `username`/`email` in `noteSelectColumns`; mention lookup uses email not `display_name` | `internal/notes/repository.go`, `repository_test.go` |
| Entity notes **500** (create/update) | `INSERT`/`UPDATE ... RETURNING` reused joined `noteSelectColumns` without `FROM`/`JOIN` (`missing FROM-clause entry for table "n"`); now `RETURNING id` + `GetNoteByID` | `internal/notes/repository.go`, `repository_test.go` |
| Entity notes @mentions | `ListOrgUsernames` joined wrong table `organisation_users` → `org_users` | `internal/notes/repository.go` |
| Entity notes UI (antd 6) | `EntityNotesPanel`: `List`→`Flex`, `Space direction`→`orientation`, `onOpenChange` on mention `Select` | `components/notes/EntityNotesPanel.tsx` |
| Enquiry convert UI (antd 6) | `ConvertEnquiryModal` `destroyOnHidden`; `EnquiryDetailPage` onboarding confirm via `modal.confirm` from `App.useApp()` | `pages/enquiries/components/ConvertEnquiryModal.tsx`, `EnquiryDetailPage.tsx` |
| Lead pipeline crash | Empty kanban columns: Go `nil` slice on `byStatus[status]` serialized as `"items": null` → frontend `.map` crash; backend forces `[]`; frontend `stage.items ?? []` on load and render | `internal/enquiries/pipeline_repository.go`, `pages/enquiries/LeadPipelinePage.tsx` |
| Lead pipeline/analytics UI (antd 6) | Overdue `Statistic`: `valueStyle`→`styles.content`; `Space direction`→`orientation` on pipeline page | `pages/enquiries/LeadPipelinePage.tsx`, `LeadAnalyticsPage.tsx` |
| Enquiry Discussion reload loop | `collectEnquiryChatParticipantIds` new array each render → `ensureConversation` reset loop; fixed with `participantIdsKey` + ref in `useEntityChatThread`, memoized IDs + stable `onUnreadChange` in `EnquiryDetailPage`, unread ref in `LinkedChatPanel` | `hooks/chat/useEntityChatThread.ts`, `components/chat/LinkedChatPanel.tsx`, `pages/enquiries/EnquiryDetailPage.tsx` |
| Linked embedded chat (antd/DOM) | `LinkedChatPanel` `Alert` `message`→`title`; `ChatHeader` participants `<p>`→`<div>` (Spin inside `<p>` hydration warning) | `components/chat/LinkedChatPanel.tsx`, `pages/communication/chat/ChatHeader.tsx` |
| Billing create invoice UX | Client list keyed to form **branch** org with load error on field; line **Particular** from service catalog (`useOrgServices`); **Save & Next** tab wizard with per-tab validation; create form tabs hide activity/discussion; **Save** posts `status: 'sent'` so dashboard earnings pick up new invoices | `pages/billing/InvoicePage.tsx`, `ProformaPage.tsx`, `components/InvoiceFormFields.tsx`, `components/InvoiceItemsTable.tsx`, `components/BillingSectionTabBar.tsx`, `billingInvoiceTabNav.ts`, `types/billing.ts` |
| Billing dashboard missing invoices | `/billing/dashboard` showed **0** for new invoices — create form saved `status: 'draft'` while `SumInvoices` / chart exclude `draft`; **fix:** `InvoicePage` saves as **`sent`**; `RecentInvoices` includes drafts in **Recent Billing** panel only (totals still exclude draft) | `InvoicePage.tsx`, `dashboard.go`, `opening_balances.go`, `BillingDashboardPage.tsx`, `dashboard_test.go` |
| Billing invoice list export | `GET .../invoices/export` supports `format=pdf` (landscape `gofpdf` table, same columns as CSV/XLSX, up to 10k rows); frontend PDF button wired to download blob (was static `message.info` stub); proforma list already called same API | `internal/billing/export.go`, `export_test.go`, `pages/billing/InvoiceListPage.tsx`, `frontend/src/api/billing.ts` |
| Billing tax invoice document | Formatted shareable tax invoice in `InvoicePreviewDrawer` — `InvoiceDocument` layout, iframe **Print**, per-invoice **PDF** (`GET .../billing/invoices/{id}/export?format=pdf`, `buildTaxInvoicePDF`), **Excel** (list export by invoice number), **Email** / **WhatsApp**; **Actions** column first on list | `invoice_preview_export.go`, `InvoiceDocument.tsx`, `invoiceDocumentActions.ts`, `printInvoiceDocument.tsx`, `InvoiceDataTable.tsx`, `InvoicePreviewDrawer.tsx` |
| Billing opening balance voucher | Invoice-like **View** on `/billing/opening-balance` — preview drawer, print, PDF, Excel, email/WhatsApp; backend preview + PDF routes; list filter `opening_number` on export | `opening_balance_preview.go`, `opening_balance_preview_export.go`, `OpeningBalancePreviewDrawer.tsx`, `OpeningBalanceDocument.tsx`, `openingBalanceDocumentActions.ts`, `OpeningBalancePage.tsx` |
| Billing invoice list UI (antd 6) | `InvoicePreviewDrawer` `width`→`size`, `destroyOnHidden`; `ReceiptVoucherModal` `destroyOnHidden`; `InvoiceListPage` export/cancel/submit toasts via `App.useApp().message` | `pages/billing/InvoiceListPage.tsx`, `components/InvoicePreviewDrawer.tsx`, `components/ReceiptVoucherModal.tsx` |
| Billing receipt list UI | **+** opens `CreateReceiptModal` (`POST .../payments`, `billing.create`); row **View** opens `ReceiptDetailDrawer` from list row (no dead link buttons); `destroyOnHidden` on modal/drawer; create toast via `App.useApp().message` | `pages/billing/ReceiptPage.tsx`, `components/CreateReceiptModal.tsx`, `components/ReceiptDetailDrawer.tsx`, `api/payments.ts` |
| Billing ledger **500** | `GET .../billing/ledger` failed `could not determine data type of parameter $2` — `fetchRawLedgerRows` bound unused `fiscal_year_start` as `$2` (FY already applied via `applyFiscalYearDefaults` → `from`/`to`); removed orphan param, renumbered `$3`–`$7` → `$2`–`$6` in `ledgerUnionQuery` | `internal/billing/ledger_repository.go`, `ledger_repository_test.go`, `pages/billing/LedgerPage.tsx`, `api/ledger.ts` |
| HRMS settings **403** | Employee list called `GET .../hrms/settings` for designations but route required `hrms.settings.manage` — read now allows `hrms.view` \| `hrms.employees.view` \| `hrms.settings.manage` | `internal/hrms/routes.go`, `pages/hrms/employees/HRMSEmployeeListPage.tsx` |
| System license UI | `/system/license` shows active license banner + metadata (key not stored after activation); `Alert` `message`→`title` (antd 6); dev key tool `cmd/genlicense`; requires `LICENSE_HMAC_SECRET` in `.env` | `SystemLicensePage.tsx`, `cmd/genlicense/main.go`, `internal/system/license.go` |
| Fee quotes **500** (list) | `quoteSelectBase` / approval list used `users.display_name`; replaced with `username`/`email` for creator, requester, approver | `internal/feequotes/repository.go`, `repository_test.go` |
| Fee quotes **500** (create) | `GetQuoteByID` after insert failed pgx scan: `cannot scan timestamptz into *string` on `created_at`/`updated_at`; SQL casts `::TEXT` | `internal/feequotes/repository.go`, `repository_test.go` |
| Task detail form (antd) | `TaskDetailPage` syncs `useForm` values only when edit `<Form>` is mounted (Details/Assignment tabs) — avoids unhooked form warning | `pages/tasks/TaskDetailPage.tsx` |
| Task bulk assign UI (antd 6) | `BulkAssignModal` / `BulkAssignResultModal`: `destroyOnClose`→`destroyOnHidden`; `Alert` `message`→`title` on bulk assign info banner | `components/bulk/BulkAssignModal.tsx`, `components/bulk/BulkAssignResultModal.tsx`, `pages/tasks/TaskListPage.tsx` |

**Verified:** portfolio and agreements list endpoints return **200** against live DB; SSE endpoints return **200** after Flusher fix; `GET .../enquiries/pipeline` returns stages with `items: []` (not `null`) for empty columns; `GET .../notes?entity_type=enquiry&entity_id=…` returns **200**; `GET .../invoices/export?format=pdf` returns **200** + `application/pdf` after API restart; `GET .../billing/invoices/{id}/export?format=pdf` returns formatted tax invoice PDF; `GET .../opening-balances/{id}/export?format=pdf` returns opening balance voucher PDF; `GET .../billing/ledger` returns **200** after ledger SQL bind fix; `GET .../billing/dashboard` returns FY-scoped summary with `sent` invoices in totals; `GET .../hrms/settings` returns **200** for `hrms.employees.view` users; `GET/POST .../fee-quotes` return **200** after fee-quotes SQL fixes; `go test ./internal/tasks/...` passes (incl. `TestListBoardLive`, `TestCreateDependency*`); `go test ./internal/notes/...` passes (incl. `TestListNotesLive`, `TestCreateAndListNoteLive`); `go test ./internal/billing/...` passes (incl. `TestBuildInvoicePDF`, `TestBuildOpeningBalancePDF`, `TestListLedgerLive`, `TestSumInvoicesExcludesDraft`); `go test ./internal/feequotes/...` passes (incl. `TestListQuotesLive`, `TestCreateQuoteLive`).

---

## 13. Important Workflows

### 13.1 PDF upload and extraction flow (tools)

1. User opens `PracWebTools/toolsFrontend` → `/pdf-tools/ocr-to-docx`
2. Uploads PDF (max 50 MB), selects mode (`better_layout` default)
3. Frontend `POST /api/tools/pdf-tools/ocr-to-docx` (multipart: `file`, `mode`)
4. pybackend creates in-memory job, renders pages, runs OCR pipeline
5. Frontend polls `GET .../jobs/{job_id}` every 500ms
6. On `status: done`, downloads DOCX via `GET .../download`
7. Job removed from memory after download

**Main CRM:** Document vault upload goes to Go API → S3/local (`documents` table). Draft PDF export via `POST .../drafts/{id}/export/pdf`.

### 13.2 Bank statement analysis flow (tools)

1. User opens standalone tools app **or** CRM hub `/tools/sbi-bank-statement` (embedded via Go `toolproxy` for SBI)
2. **SBI:** Upload PDF → `POST /api/tools/bankstatement-extractor/sbi-v1/extract` (direct) or org-scoped CRM proxy → SQLite (`sbi_extractions` + `sbi_transactions`) → history via `GET .../extractions` → client-side analysis / merge / export
3. **HDFC / ICICI / Axis:** `/banking-tools/*-statement-extractor` → `POST /api/tools/bank-statements/extract` (`bank` form field) or Excel/CSV import on the frontend (tools SPA only; not yet on CRM `toolproxy`)
4. **Universal / analysis:** recon, UPI, charges, EMI, cash flow, etc. under `/banking-tools/*` (mostly frontend)

**CRM integration:** Go `internal/toolproxy` forwards selected tool routes (OCR, SBI, GSTR-1, invoice extract); other pybackend banking/conversions routes are tools-SPA direct.
### 13.3 GST processing flow

**Client GSTIN lookup (CRM):**

1. Staff on client form enters GSTIN
2. Frontend calls `GET /api/organisations/{orgId}/clients/gstin-lookup?gstin=...`
3. Backend proxies external API (`GST_LOOKUP_URL` env)

**GSTR-1 building (tools):**

1. Phoenix tool: bulk upload PDFs → `POST /api/tools/gstr1/build` with `gstin`, `fp`, `files[]`
2. Or per-invoice: `POST /api/tools/invoice-extractor/extract`
3. Returns GSTR-1 JSON for filing

### 13.4 Login / user creation flow

1. `POST /api/auth/signup` → creates `users` row (bcrypt password)
2. User logs in → `POST /api/auth/login` → JWT returned
3. Frontend stores token in `localStorage` (`pracsphere_auth`)
4. `GET /api/auth/me` validates token on app load
5. User selects organisation context (frontend hook)
6. Org admin adds members via `POST /api/organisations/{orgId}/users`

**Desktop:** User enters Server URL first → health check → login.

### 13.5 License validation flow

1. Deployment installs with optional `system_licenses` row (inactive = dev mode with generous limits)
2. Admin on localhost calls `POST /api/system/license/activate` or `/import`
3. License key verified with `LICENSE_HMAC_SECRET` HMAC signature (`payload.signature` format; generate dev keys with `go run ./cmd/genlicense` in `backend/`)
4. Active license `plan` code maps to `subscription_plans` (migration `115`) for limits and module list
5. Org admins view usage at `GET .../license/usage` and features at `GET .../license/features` (`settings.view`)
6. **RBAC + license:** API routes using `licensing.Protect` require permission **and** licensed module; user/client/document limits enforced in services
7. System recovery routes (`/api/system/*`) are not license-gated
8. Cockpit UI may call `/api/system/license/*` (parallel legacy `/api/cockpit/license` exists)

### 13.6 Audit log flow

1. Staff actions write to `audit_logs` (module, action, entity_type, entity_id, metadata JSONB, IP, user agent)
2. Org admins view via `GET /api/organisations/{orgId}/audit-logs` (requires `settings.view`)
3. CSV export via `GET /api/organisations/{orgId}/audit-logs/export` (requires `reports.export`)
4. Portal actions write to `portal_audit_logs`; login and document submission also mirror to staff `audit_logs`
5. Cockpit views cross-org: `GET /api/cockpit/audit-logs`

**Status:** **Implemented** for priority CRM actions (auth, clients, documents, billing, users, permissions, communication hub, mail, portal, system/cockpit). Visitor check-in/out not yet logged.

### 13.7 Admin / server cockpit flow

1. Run Go API on localhost
2. Bootstrap cockpit admin: `POST /api/cockpit/bootstrap` (local) or `POST /api/system/users/bootstrap-admin`
3. Open `cockpit/` UI or call `/api/cockpit/*` with staff JWT
4. Monitor health, metrics, logs, DB migrations, backups, license

### 13.8 Error logging flow

1. `middleware.Logging` writes request logs to `LOG_DIR` (rotating files)
2. `middleware.Recovery` catches panics → 500 response (no stack to client)
3. System API exposes logs: `GET /api/system/logs`, `/logs/files`, `/logs/download`
4. Prune: `DELETE /api/system/logs/old` (respects `LOG_RETENTION_DAYS`)

**SSE note:** The logging wrapper (`statusRecorder`) must implement `http.Flusher` and forward `Flush()` to the underlying writer. Without this, chat/notification/call event handlers fail with `500 streaming unsupported` because `http.NewResponseController(w).Flush()` requires a flusher on the response writer chain.

**No `error_logs` database table** — file-based only.

---

## 14. File Storage Structure

| Storage | Location | Contents |
|---------|----------|----------|
| Document vault | AWS S3 (`AWS_S3_BUCKET`) | Vault documents, versions — keys in `documents.s3_key` |
| Client uploads (local) | `backend/uploads/clients/{clientId}/` | Photos, wizard docs when S3 unavailable |
| SBI PDFs | `PracWebTools/pybackend/data/` (SQLite BLOB) | Original statement PDFs |
| OCR debug | `PracWebTools/pybackend/data/ocr_table_debug/` | When `DEBUG_OCR_TABLES=true` |
| API logs | `backend/logs/` (`LOG_DIR`) | Request/application logs |
| DB backups | `backend/backups/` (`BACKUP_DIR`) | PostgreSQL dumps via system API |
| Draft exports | Generated on-the-fly | PDF/DOCX streamed to client, not persisted |
| Report exports | Generated on-the-fly | CSV/Excel via billing/reports APIs |
| Tauri build | `frontend/src-tauri/target/release/bundle/` | NSIS `.exe`, MSI |
| Frontend build | `frontend/dist/` | Static SPA assets |

---

## 15. Logging and Audit Trail

### Where logs are stored

- **HTTP logs:** `backend/logs/` (configurable via `LOG_DIR`)
- **Audit records:** PostgreSQL `audit_logs`, `portal_audit_logs`
- **Tools:** Python `logging` to stdout; no persistent API log table

### What should be logged (target state)

- User login/logout, password reset
- Client create/update/delete
- Document upload/download/delete
- Invoice create/post/cancel
- Permission changes
- Portal login and document submission
- License activation/deactivation
- DB backup/restore

### Current logging status

| Layer | Status |
|-------|--------|
| HTTP access logging | **Implemented** |
| Panic recovery | **Implemented** |
| File log rotation/prune | **Implemented** (system API) |
| `audit_logs` writes | **Implemented** — service-layer `audit.Record` + `audit.WithHTTP`; see `backend/docs/audit-coverage.md` |
| `portal_audit_logs` | **Implemented** — portal handlers; staff mirror for login and document submission |
| Metrics history DB | **Implemented** — `system_metrics_history` (migration `083`) + scheduler |

### Error log format (file logs)

Text lines via `platform/logfile` — typically:

```text
2026-06-26T10:15:30Z method=POST path=/api/auth/login status=401 duration_ms=12
```

Exact format: see `platform/middleware/logging.go`.

### Audit log row shape

```json
{
  "id": 1,
  "organisation_id": 1,
  "user_id": 5,
  "module": "clients",
  "action": "create",
  "entity_type": "client",
  "entity_id": "42",
  "description": "Created client Acme Pvt Ltd",
  "metadata": {},
  "created_at": "2026-06-26T10:00:00Z"
}
```

### 15.1 Performance optimizations

**Status:** **Partial** — migrations `112_performance_indexes.sql` (phase 1) and `175_performance_indexes_phase2.sql` (phase 2) plus targeted backend/frontend fixes. Standalone notes: [PERFORMANCE.md](PERFORMANCE.md) (summary mirrored here).

#### List endpoint audit (reviewed areas)

| Area | Pagination | Key indexes | N+1 / batching | Phase 2 notes |
|------|------------|-------------|----------------|---------------|
| **Clients** | Yes — `ListFiltered` `page`/`limit` (default 10, max 100) | `idx_clients_org_status_created`, child FK indexes (`175`) | Managers/tags batched post-query; laterals per row | Lateral FK indexes added; `statusSummary()` still runs every list request |
| **Documents** | Yes — `page`/`limit` | `idx_documents_org`, `idx_documents_client`, `idx_documents_org_status_expires` (`112`) | — | Expiry lists sort `expires_at ASC` (phase 1) |
| **Billing invoices** | Yes — default limit 20 (aligned phase 1) | `idx_invoices_org_status`, `idx_invoices_org_date`, `idx_invoices_org_due_date` (`112`), `idx_invoices_client_status` (`175`) | — | Receivables lateral on client list benefits from `(client_id, status)` |
| **Tasks** | Yes — `page`/`limit` | `idx_tasks_org_status`, `idx_tasks_org_assigned`, `idx_tasks_org_due_date`, `idx_tasks_org_created_at` (`112`) | — | — |
| **Audit logs** | Yes — paginated list APIs | `idx_audit_logs_org_created`, module/action/user indexes | — | CSV export hard-capped at 10k rows |
| **Mail messages** | Yes — folder list with limits | `idx_mail_messages_org_received_at`, starred partial (`112`) | — | Frontend: server pagination + debounced search (phase 1) |
| **Chat messages** | Yes — conversation messages (default 50); conversations list max 100 | `idx_chat_messages_conversation_created_desc`, org indexes | Conversation list enrichment batched (`repository_batch.go`, phase 1) | UI: no “load older” via `before_message_id` yet |
| **Reports (custom builder)** | **No** — loads up to 10k rows/source in memory | Per-source table indexes vary | — | `builderFetchLimit = 10000` in `builder_fetch.go`; needs DB pagination |

**Cross-cutting:** HTTP access logs tag requests ≥750ms as `slow` (`platform/middleware/logging.go`).

#### Phase 2 (latest pass)

**Bottlenecks found**

| Area | Issue | Severity |
|------|--------|----------|
| Client list laterals | FK columns `client_checklist_assignments.client_id` and `client_compliance.client_id` unindexed → seq scans inside per-row lateral joins | High |
| Client detail | `client_contacts.client_id` / `client_banking.client_id` FK columns unindexed | Medium |
| Invoices receivables/aging | No composite `(client_id, status)` for the client-list receivables lateral | Medium |
| Payments (financial controls) | Sort `created_at DESC` but only `(organisation_id, payment_date)` indexed | Low |
| Communication delivery logs | `ListMessagesByOrganisation` had **no LIMIT** (unbounded scan); frontend fetched all rows | High |
| Message logs table | Ant Design column config rebuilt every render | Low |

**Changes applied (phase 2)**

- **Migration `175_performance_indexes_phase2.sql`** (indexes only): `client_checklist_assignments(client_id)`, `client_compliance(client_id)`, `client_contacts(client_id)`, `client_banking(client_id)`, `invoices(client_id, status)`, `payments(organisation_id, created_at)`.
- **Communication**: `ListMessagesByOrganisation` accepts optional `?limit=` (default/cap 500); response shape `{ items }` and `created_at DESC` sort unchanged (backward compatible). Files: `internal/communication/dto.go`, `handler.go`, `repository.go`.
- **Frontend message logs**: request `limit=500` instead of unbounded; memoized the table column config (`useMemo`). Files: `frontend/src/api/communication.ts`, `pages/communication/MessageLogsListPage.tsx`.

#### Bottlenecks identified (phase 1)

| Area | Issue | Severity |
|------|--------|----------|
| Chat conversations | N+1 enrichment (participants, previews, entity links per row) | High |
| Chat lists | No max `limit` (DoS risk) | High |
| Mail inbox (frontend) | Always fetched page 1; search refetched on every keystroke | High |
| Reports custom builder | Up to 10k rows loaded in memory per source | High |
| Billing invoices | Handler default limit (10) ≠ repository default (20) | Medium |
| Documents expiring | Sorted by `created_at` instead of `expires_at` | Medium |
| Tasks list | Default sort `created_at` without matching index | Medium |
| Invoices aging | No `(organisation_id, due_date)` index | Medium |
| Clients list | Extra `statusSummary()` aggregate on every request | Medium |
| Communication message logs | Frontend fetches all rows (no server pagination) | Medium |
| Audit export | Hard cap 10k rows with silent truncation | Low |

#### Changes applied (phase 1)

**Backend**

- **Migration `112_performance_indexes.sql`**: indexes on `invoices(organisation_id, due_date)`, `tasks(organisation_id, created_at)`, `documents(organisation_id, status, expires_at)`, `mail_messages(organisation_id, received_at)` and starred partial index.
- **Chat**: batched conversation list enrichment (`repository_batch.go`); max list limit 100; default limits unchanged.
- **Billing**: aligned list default limit to 20 in handler parsing.
- **Documents**: expiry-filtered lists sort by `expires_at ASC`.
- **Mail**: optional `starred=true` query filter (backward compatible).
- **HTTP logging**: requests ≥750ms tagged `slow` in access logs; **`statusRecorder` implements `http.Flusher`** so SSE endpoints (`/notifications/events`, `/chat/events`, `/chat/calls/events`) can flush chunks after logging middleware wraps the writer.

**Frontend**

- **Mail inbox**: server pagination, debounced search (300ms), server-side starred filter, row skeleton on first load.
- **Billing invoices**: debounced FY/client/service/branch filters (300ms); memoized invoice table columns.
- **App shell**: page save/find/refresh handlers stored in refs to avoid context re-renders on route handler registration.
- **Lazy routes**: code-split chunks for chat, mail, billing invoices, documents vault, report category pages.
- **Shared hook**: `hooks/useDebouncedValue.ts`.
- **Skeleton**: `components/common/TableRowsSkeleton.tsx`.

#### Remaining risks

1. **Custom report builder** — still memory-bound (`builderFetchLimit = 10000` cap); needs true DB-level pagination for very large sources.
2. **Communication message logs** — capped at 500 rows server-side (phase 2), but still no page/offset param; add true pagination for high-volume firms.
3. **Chat messages** — UI loads first 50 only; no “load older” via `before_message_id`.
4. **Client list** — per-row SQL laterals now indexed (phase 2), but text search still uses `ILIKE` (trigram index `idx_clients_search_trgm` exists for global search, not this list path).
5. **Lookup dropdowns** — many pages still fetch 200–500 clients/users for filter options.
6. **Global ChatProvider** — still wraps full app; can cause peripheral re-renders from polling.
7. **Saved/scheduled reports** — unpaginated config lists (low risk at current scale).

#### Verifying

```bash
cd backend && go test ./...
cd frontend && pnpm typecheck && pnpm test && pnpm build
```

Apply migrations `112` and `175` with your normal backend startup/migration process (auto-run on boot via the embedded migrator).

### 15.2 Testing and QA

**Status:** **Implemented** — regression safety via Go unit tests and Vitest behavior tests; no shared test DB in CI. Full guide: [TESTING.md](TESTING.md).

#### Backend (Go)

| Package | Focus |
|---------|--------|
| `internal/user` | Login handler JSON validation, signup/login service rules (`service_test.go`) |
| `internal/permissions` | `CheckAccess`, role permissions, middleware error mapping |
| `internal/clients` | Create/update validation, Client 360 permission filtering |
| `internal/billing` | Money parse/format, ledger totals, export helpers |
| `internal/checklistassignments` | Assignment status, template lookup |
| `internal/workflows` | Instance status transitions |
| `internal/documents` | Document access validation |
| `internal/chat` | Send/delete permission gates, empty body rejection (`service_send_test.go`) |
| `internal/notifications` | Create validation, category settings |

Repository integration tests only where a harness exists (`internal/clientportal` `testmain_test.go`).

#### Frontend (Vitest + Testing Library)

| Area | Test file |
|------|-----------|
| Login URL + credentials | `pages/public/loginValidation.test.ts` |
| Command palette | `components/command/CommandPalette.test.tsx` |
| Permission-gated commands | `components/command/commandItems.permission.test.ts` |
| App shell chrome | `components/layout/AppShell.test.tsx` |
| Client list empty/error | `pages/clients/ClientListStates.test.tsx` |
| Billing invoice table | `pages/billing/components/InvoiceDataTable.test.tsx` |
| Chat message list | `components/chat/MessageList.test.tsx` |
| Nav permission filter | `utils/navigationPermissions.test.ts` |

Setup: `frontend/vitest.config.ts`, `frontend/src/test/setup.ts`.

#### Commands

```bash
cd backend && go test ./...
cd frontend && pnpm test && pnpm typecheck && pnpm build
cd clientPortal && pnpm test && pnpm build
```

#### Known gaps

- No E2E browser tests in CI.
- SSE streams require running backend (not unit-tested).
- Signup HTTP route not registered in `user/routes.go`; signup logic tested at service layer; staff onboarding uses `/request-access` UI.

### 15.3 Production deployment

**Status:** **Implemented** — startup validation, health/readiness probes, rate limits, Docker/Nginx samples, env templates. Full guide: [deploy/production/README.md](deploy/production/README.md). Pre-go-live checklist: [deploy/production/HARDENING.md](deploy/production/HARDENING.md).

#### Architecture

```text
Internet → Nginx (TLS)
  ├── crm.example.com      → staff CRM static (frontend/dist)
  ├── portal.example.com   → client portal static (clientPortal/dist)
  └── /api, /health, /ready → Go backend (127.0.0.1:8000 only)

Private: tools pybackend :8100 (optional, proxied by Go when TOOLS_PROXY_ENABLED=true)
PostgreSQL · local uploads/ or S3 · LOG_DIR · BACKUP_DIR
```

| Component | Build / runtime | Notes |
|-----------|-----------------|-------|
| Go API | `backend/Dockerfile` or `go build ./cmd/api` | Port 8000 loopback only |
| Staff CRM | `frontend/dist` | Same-origin: empty `VITE_API_URL` |
| Client portal | `clientPortal/dist` | Expose only `/api/portal/*` publicly |
| Tools pybackend | `PracWebTools/pybackend` | Port 8100 private |
| PostgreSQL | Managed or Docker volume | Migrations auto-run on startup |
| Uploads | `uploads/` or S3 | `AWS_S3_BUCKET` empty = local disk |

#### Built-in controls

| Control | Implementation |
|---------|----------------|
| Config validation | `platform/config/validate.go` — JWT ≥32 chars, DB, `FRONTEND_PUBLIC_URL`, `CLIENT_PORTAL_URL`, `CREDENTIALS_ENCRYPTION_KEY`, absolute `LOG_DIR`/`BACKUP_DIR`, rejects `ALLOW_PUBLIC_SIGNUP=true` |
| Health / readiness | `GET /health` (liveness), `GET /ready` (DB ping + pending migrations → 503) |
| Migrations | Auto-run on startup (`platform/db/postgres.go`); fail-fast on error |
| CORS | `ALLOWED_ORIGINS` allow-list (`platform/cors`); dev localhost defaults disabled in production |
| Staff auth rate limit | 10 login / 15 min / IP; 5 forgot-password / 15 min — `user/routes.go` |
| Portal login rate limit | 5 / 15 min / IP — `clientportal/middleware/portal_auth.go` |
| Nginx rate limits | `staff_auth` + `portal_login` zones — `deploy/nginx/pracsphere.conf.example` |
| Proxy-aware IP | `TRUST_PROXY=true` → `X-Real-IP` / `X-Forwarded-For` — `middleware/ip_ratelimit.go` |
| Panic recovery | Global `middleware.Recovery` in `cmd/api/main.go` |
| Upload limits | `VAULT_MAX_UPLOAD_MB`, `CHAT_MAX_UPLOAD_MB`, `TOOLS_MAX_UPLOAD_MB` enforced in handlers |
| Secret masking | SMTP/Twilio hints only — `communication/settings.go` (`maskCredential`) |
| Logs / backups | `EnsureRuntimeDirs()` — mode **0750** |
| S3 verify | `s3.Connect()` HeadBucket when `AWS_S3_BUCKET` set |

#### Environment templates

| File | Purpose |
|------|---------|
| [.env.production.example](.env.production.example) | Full backend production template |
| [deploy/production/.env.example](deploy/production/.env.example) | Docker Compose template |
| [deploy/production/docker-compose.yml](deploy/production/docker-compose.yml) | Reference Postgres + backend stack |
| [deploy/nginx/pracsphere.conf.example](deploy/nginx/pracsphere.conf.example) | Staff CRM + portal + API proxy |
| [deploy/nginx/proxy-params.conf](deploy/nginx/proxy-params.conf) | Nginx snippet for upstream headers |

#### Frontend production build

| App | Env vars | Notes |
|-----|----------|-------|
| Staff CRM | `VITE_API_URL` | Empty for same-origin Nginx (`/api` proxy) |
| Staff CRM | `VITE_CLIENT_PORTAL_URL` | `https://portal.example.com/login` — portal copy-link UI |
| Staff CRM | `VITE_TOOLS_APP_URL` | Standalone tools host if not embedded |
| Client portal | `VITE_API_URL` | Empty for same-origin Nginx |
| Tauri desktop | `VITE_API_URL` or login server URL | Add `https://tauri.localhost` to `ALLOWED_ORIGINS` |

```bash
cd frontend && pnpm install --frozen-lockfile && pnpm build
cd clientPortal && pnpm install --frozen-lockfile && pnpm build
```

Dev-only localhost defaults live in `config/apiSettings.ts`, `config/toolsApp.ts`, `config/portalUrl.ts` — not used when `import.meta.env.PROD` and env vars are set.

#### Token storage (security review)

| Client | Storage | Notes |
|--------|---------|-------|
| Staff CRM | `localStorage` (`pracsphere_auth`) | JWT in JSON response; no httpOnly cookies — mitigate XSS |
| Client portal | `localStorage` (`pracsphere_portal_auth`) | Separate portal JWT flow |
| Tauri | Same webview storage + optional saved API URL | `apiSettings.ts` |

#### Manual steps after deploy

1. Copy `.env.production.example` → `backend/.env`; set `TRUST_PROXY=true` behind Nginx.
2. Build and deploy frontends; configure TLS on Nginx.
3. Confirm `GET /ready` returns 200 before routing traffic.
4. Create first admin (public signup off by default).
5. Configure SMTP for password reset / portal invitations.
6. Schedule off-site backup copies from `BACKUP_DIR`.
7. Restrict firewall: only 443/80 public; backend 8000 on loopback.

#### Known gaps

- ~~Staff CRM `pnpm build` blocked by pre-existing TypeScript errors~~ — **fixed (Jul 2026, mobile/PWA pass):** widened `validateInvoiceFormTab` tab union (`types/billing.ts`) and removed dead code in `AttendanceCalendarView.tsx` / unused setter in `EmployeeAttendancePage.tsx`. Both `frontend` and `clientPortal` production builds now pass.
- No E2E production smoke tests in CI.

---

## 16. Security Notes

| Topic | Implementation |
|-------|----------------|
| **Authentication** | JWT (HS256) via `github.com/golang-jwt/jwt/v5`; staff and portal use separate JWT flows |
| **Password hashing** | bcrypt in `internal/user` service |
| **JWT storage** | `localStorage` (`pracsphere_auth`) in browser; Tauri uses same webview storage |
| **CORS** | `platform/cors` — `ALLOWED_ORIGINS`; includes `https://tauri.localhost` for desktop |
| **Auth rate limiting** | Staff login/forgot-password + portal login — per-IP sliding window; `TRUST_PROXY` for Nginx |
| **Production startup** | `ValidateForStartup()` blocks weak JWT, missing secrets, `ALLOW_PUBLIC_SIGNUP=true` |
| **SMTP/Twilio masking** | Communication provider settings API returns hints only (`communication/settings.go`) — no passwords or auth tokens |
| **File upload** | Size limits in handlers; MIME checks; S3 presigned URLs for download |
| **Portal credentials** | AES-256-GCM with `CREDENTIALS_ENCRYPTION_KEY` for govt portal passwords |
| **License validation** | HMAC signature with `LICENSE_HMAC_SECRET`; `system_licenses` + `cockpit_licenses` |
| **RBAC** | `permissions` + `role_permissions` (migrations `040`, `060`, `072`–`076`, `086`, `108`–`115`); `permpkg.Protect` + **`licensing.Protect`** on selected modules; audit: `backend/docs/permission-audit.md` |
| **API protection** | JWT + org permission middleware; owner bypass in service layer; non-members denied (2026-06-27 fix) |
| **Frontend RBAC** | Nav / quick create / command palette / ribbon gated via `usePermissions`; 403 → warning toast |
| **System/Cockpit APIs** | Localhost-only by default (`SYSTEM_ALLOW_REMOTE`, `COCKPIT_ALLOW_REMOTE`) |
| **Desktop (Tauri)** | Uses `@tauri-apps/plugin-http` (Rust reqwest) to avoid WebView CORS limits; capabilities in `src-tauri/capabilities/default.json` |
| **Secrets in repo** | `.env.example` has placeholder credentials — never use as-is in production |

---

## 17. Notes for AI Assistants / Cursor / ChatGPT

- **Do not remove existing working features.** This is a large CRM with many partially wired modules — extend, don't rip out.
- **First understand the backend and frontend route structure** before suggesting changes. Start with `backend/routes/routes.go`, `frontend/src/config/routes.tsx`, and §18 route inventory.
- **Maintain the current folder structure** unless there is a clear improvement. Backend pattern: `entity.go`, `dto.go`, `repository.go`, `service.go`, `handler.go`, `routes.go`.
- **When adding new APIs**, update this README route section (§5, §18) and add/update `frontend/src/api/*.ts`.
- **When adding database tables**, add a numbered migration in `backend/platform/db/migrations/` and update section 8 of this README.
- **When adding forms**, document fields, validation, API connection, and response handling in section 7.
- **When adding tests**, follow [TESTING.md](TESTING.md) — prefer service-layer mocks over DB integration; behavior tests over snapshots.
- **Production deploy**, follow [deploy/production/HARDENING.md](deploy/production/HARDENING.md) — never commit real secrets; use `.env.production.example` as template.
- **Always mention file paths** when explaining changes (e.g. `backend/internal/clients/handler.go`).
- **Prefer modular backend services** — business logic in `service.go`, not handlers.
- **Prefer reusable frontend components** from `frontend/src/components/ui/`.
- **Core modules to preserve:** compliance, PDF processing (`PracWebTools/`), GST, bank statements (`PracWebTools/`), license manager (`system`/`cockpit`), server cockpit, audit trail.
- **Tools vs CRM:** Practice-tool processing runs in `PracWebTools/pybackend` + tools SPA; CRM accesses a **subset** via `internal/toolproxy` (OCR, SBI, GSTR-1, invoice extract — not the full conversions/bank-statements/pdf_basic suite yet).
- **Application shell:** Staff CRM chrome lives in `frontend/src/components/app-shell/` with hooks in `hooks/app-shell/`. Use **`AppShell`** / Office terms in new code — do **not** reintroduce `PracGui*` or `components/prac-gui/` shell components. SAP transaction config stays in `config/sap-gui/` and `config/prac-gui/`.
- **Check migration exists** before using new tables — latest numbered file: **`175_performance_indexes_phase2.sql`** (no `085`).
- **Attendance Control Center** — UI complete at `/dashboard/attendance`; extended APIs in `handlers_attendance_ext.go` are stubs — wire repositories before expecting non-empty team/approval/monthly data (see §5.8).
- **Permission keys** — migrations `060`, `076`, `072`/`073`, `086`, `108`–`115`; frontend: `crmPermissions.ts`, `permissions.ts`
- **License vs RBAC** — separate checks; see `internal/licensing` and `useLicenseFeatures`
- **Client portal** uses `/api/portal/*` with portal JWT — separate from staff `/api/auth/*`.
- **Status labels:** mark new work as Implemented / Partially Implemented / Planned / Missing / Needs Verification — do not assume.

---

## 18. Route & Tool Inventory

> **Source of truth:** Staff CRM routes → `frontend/src/config/routes.tsx`. Shell registry → `frontend/src/config/sap-gui/implementedRoutes.ts`. Human summary → [`frontend/docs/route-inventory.md`](frontend/docs/route-inventory.md). Regenerate JSON: `cd frontend && node scripts/generate-route-inventory.mjs > scripts/route-inventory.json`.

**Counts (30 Jun 2026):** SAP GUI **240** paths (**235** implemented, **5** roadmap) · Legacy sidebar nav **66/66** implemented · Settings nav **77/77** implemented.

### 18.1 Route status legend

| Status | UI component | Meaning |
|--------|--------------|---------|
| **Implemented** | Real page component | Wired in `routes.tsx` with data/API integration (coverage varies) |
| **Placeholder** | `PlaceholderPage` / `SettingsPlaceholderPage` | Route exists; shows "Coming soon" stub |
| **Redirect** | `<Navigate />` | Legacy alias → canonical path |
| **External** | `ToolExternalFallback` | Opens standalone tools SPA (`PracWebTools/toolsFrontend`, port 4000) as fallback |
| **Embedded tools** | `PdfOcrToolPage`, `SbiBankStatementToolPage`, `Gstr1ToolPage`, `InvoiceExtractorToolPage` | In-CRM tools via Go `toolproxy` |
| **Tools SPA** | Live registry tool | Active in `toolsRegistry.ts`; may be frontend-only or call pybackend (`backendRequired`) |

### 18.2 Staff CRM — implemented routes by module

| Module | Key implemented paths | Page location |
|--------|----------------------|---------------|
| **Auth (public)** | `/`, `/features`, `/pricing`, `/contact`, `/login`, `/request-access`, `/forgot-password`, `/reset-password` | `pages/public/` (§7.1, §18.4n) |
| **Dashboard** | `/dashboard/overview`, `/dashboard/attendance` (**Attendance Control Center** — §18.4m), `/dashboard/task`, `/dashboard/timesheet`, `/dashboard/sales` | `pages/dashboard/`, `pages/employee-dashboard/` |
| **Profile** | `/profile` | `pages/profile/MyProfilePage.tsx` |
| **Clients** | `/clients`, `/clients/add`, `/clients/:id`, `/clients/:id/360`, `/clients/:id/edit`, `/clients/:id/owners`, `/clients/:id/ip`, `/clients/groups`, `/clients/tags`, `/clients/:id/checklists/:assignmentId` | `pages/clients/` (`Client360Page.tsx`) |
| **Enquiries** | `/enquiries/new`, `/enquiries/follow-ups`, `/enquiries/status`, `/enquiries/assigned`, `/enquiries/converted`, `/enquiries/lost`, **`/enquiries/pipeline`**, **`/enquiries/analytics`**, `/enquiries/:id` (+ legacy `/leads/*` redirects) | `pages/enquiries/` (`LeadPipelinePage.tsx`, `LeadAnalyticsPage.tsx`) |
| **Operations** | `/operations/active-works`, `/operations/client-workflows`, `/operations/assigned-checklists`, `/operations/task-board`, `/operations/due-dates`, `/operations/work-status`, `/operations/work-allocation`, `/operations/employee-assignments`, `/operations/internal-notes`, **`/operations/create`**, `/operations/:id` | `pages/operations/` (**`EmployeeAssignmentsPage.tsx`**, **`OperationsInternalNotesPage.tsx`**, **`OperationCreatePage.tsx`**) |
| **Billing** | `/billing`, **`/billing/dashboard`**, `/billing/invoice`, `/billing/invoice/add`, `/billing/invoice/{paid,pending,cancelled}`, `/billing/proforma`, `/billing/proforma/add`, `/billing/proforma/:id`, `/billing/challan`, **`/billing/receipt`**, **`/billing/ledger`**, `/billing/opening-balance`, `/billing/adjustment`, `/billing/cn-dn`, `/billing/reported-transactions`, `/billing/resolved-transactions`, **`/billing/aging`**, **`/billing/recurring-invoices`**, **`/billing/payment-followups`**, `/billing/financial-controls`, `/billing/write-offs`, `/billing/payment-reversals`, `/billing/ledger-reconciliation` | `pages/billing/` (`BillingDashboardPage.tsx`, `InvoicePage.tsx`, `ProformaPage.tsx`, `ReceiptPage.tsx`, `LedgerPage.tsx`, `OpeningBalancePage.tsx`, `BillingAgingPage`, `RecurringInvoicesPage`, `PaymentFollowupsPage`, `InvoicePreviewDrawer`, `OpeningBalancePreviewDrawer`, `InvoiceDocument.tsx`, `ReceiptVoucherModal`, `CreateReceiptModal`, `ReceiptDetailDrawer`) |
| **Tasks** | `/tasks`, `/tasks/add`, `/tasks/board`, `/tasks/templates`, `/tasks/recurring`, `/tasks/my`, `/tasks/team`, `/tasks/my-tasks`, `/tasks/team-tasks`, `/tasks/assigned`, `/tasks/pending`, `/tasks/completed`, `/tasks/overdue`, `/tasks/:id` | `pages/tasks/` (`TaskDashboardPage`, `TaskBoardPage`, `TaskListPage`) |
| **HRMS** | `/hrms`, `/hrms/employee`, `/hrms/employee/add`, `/hrms/employee/:id`, `/hrms/employees/:employeeId/360`, `/hrms/employee/:id/edit`, `/hrms/hierarchy`, `/hrms/attendance`, `/hrms/leaves`, `/hrms/timesheets`, `/hrms/approvals`, `/hrms/reports`, `/hrms/grievances`, `/hrms/payroll`, `/hrms/roles-permissions`, `/hrms/settings` | `pages/hrms/` (`Employee360Page.tsx`, …) — **`/hrms/expenses` redirects to `/expenses`** |
| **My Expense** | `/expenses`, `/expenses/add`, `/expenses/new`, `/expenses/policies`, `/expenses/reimbursements`, `/expenses/reports` | `pages/expenses/` (`ExpenseBookPage.tsx`, `ExpenseCreatePage.tsx`, `ExpenseCreateGridPage.tsx`, `ExpensesLayout.tsx`, …) — app-shell nav department **My Expense** |
| **Employees (nav)** | `/employees`, `/employees/:id` (org-user list; detail → settings users); redirects: `/employees/add` → settings users add, `/employees/roles-permissions` → settings permissions, `/employees/departments` → settings departments, `/employees/attendance` → `/hrms/attendance`, **`/employees/work-allocation` → `/hrms/timesheets`**, **`/employees/performance` → `/hrms/reports`** | `pages/employees/` (org users); HRMS CRUD at `pages/hrms/employees/` |
| **IP** | `/ip/dashboard`, `/ip/matters`, `/ip/trademarks`, `/ip/copyrights`, `/ip/patents`, `/ip/designs`, `/ip/renewals`, `/ip/objections`, `/ip/hearings`, `/ip/documents`, `/ip/reports`, `/ip/settings` | `pages/ip/` |
| **Documents** | `/documents/vault`, `/documents/folders`, `/documents/templates`, `/documents/generated` (vault page tab modes); **`/documents/upload`** (dedicated upload page); **PDF OCR** on vault PDFs (drawer + OCR history tab) | `pages/documents/` (`DocumentsVaultPanel`, `DocumentOcrDrawer`, `DocumentOcrHistory`) |
| **Draft desk** | `/draft-desk`, `/draft-desk/new`, `/draft-desk/new/:type`, `/draft-desk/new/:type/:sub`, `/draft-desk/templates`, `/draft-desk/:id`, `/draft-desk/:id/edit` | `pages/draftDesk/` |
| **Visitors** | `/visitors` | `pages/visitors/` — office visitor register (`office_visitors`); `GET/POST .../visitors`, `POST .../visitors/:id/check-out`; permissions `settings.view` / `settings.manage` |
| **Services** | `/services`, `/services/catalog`, `/services/pricing`, `/services/required-documents`, `/services/add`, `/services/categories`, `/services/View/:id`, `/services/View/:id/edit`, `/services/View/:id/sop-builder`, `/services/View/:id/mappings`, category catalogs (`/services/company-registration`, `/services/gst`, …) | `pages/services/` (`ServicesCatalogPage`, `ServiceDetailPage`, `ServiceSopBuilderPage`, `ServiceMappingsPage`, `ServiceRequiredDocumentsPage`) |
| **Calendar** | `/calendar`, `/calendar/calendar`, `/calendar/meetings`, `/calendar/follow-ups` | `pages/calendar/` |
| **Compliance** | `/compliance/calender` (reuses calendar view) | `pages/calendar/LazyCalendarPage.tsx` |
| **Communication hub** | `/communication/messages`, … **`/communication/chat`**, **`/communication/mail/inbox`**, … | `pages/communication/`, **`pages/communication/chat/`**, **`pages/communication/mail/`**, **`components/chat/`** |
| **Reports** | `/reports`, `/reports/leads`, … **`/reports/builder`**, **`/reports/saved`**, **`/reports/scheduled`**, **`/reports/run/:reportId`**, plus `/reports/{timesheet,tax,payroll,documents}`, `/reports/r/:reportId`; legacy aliases redirect (`/reports/task`→operations, `/reports/billing`→finance, `/reports/customer`→clients, `/reports/marketing`→leads) | `pages/reports/` (`ReportBuilderPage`, `SavedReportsPage`, `ScheduledReportsPage`, `ReportRunResultPage`) |
| **Audits (engagements)** | `/audits/dashboard`, `/audits/engagements` (+ planned/active/awaiting-information/under-review/completed/new/:id), `/audits/auditors`, `/audits/appointments`, `/audits/teams`, `/audits/programs`, `/audits/working-papers`, `/audits/findings`, `/audits/reviews`, `/audits/deliverables`; roadmap only: calendar, analytics, settings | `pages/audits/` — **not** system Audit Logs; perms `audits.*`; shortcut G+3 |
| **Audit logs** | `/audit-logs/user-activity`, `/audit-logs/data-changes`, `/audit-logs/login-history`, `/audit-logs/documents`, `/audit-logs/billing`, `/audit-logs/system-events`, `/audit-logs/security-events` | `pages/audit/` (`AuditLogsPage`, `SystemEventsAuditPage`, `SecurityEventsAuditPage`) |
| **Client portal (staff)** | `/client-portal/dashboard`, `/client-portal/login-access`, `/client-portal/documents`, `/client-portal/checklists`, `/client-portal/tasks`, `/client-portal/payments`, `/client-portal/notifications`, `/client-portal/support-tickets`, `/client-portal/settings` | `pages/client-portal/` |
| **Tools (CRM hub)** | `/tools`, `/tools/pdf-ocr`, `/tools/sbi-bank-statement`, `/tools/gstr1`, `/tools/invoice-extractor`, **`/tools/import`**, **`/tools/export`** | `pages/tools/` — embedded UI + **Import/Export Center** |
| **System** | `/system/status`, `/system/metrics` (live + history chart), `/system/logs`, `/system/database`, `/system/backups`, `/system/license` | `pages/system/` (`SystemBackupsPage`, `SystemDatabasePage`, `SystemLicensePage`, …) |
| **Support desk** | `/support`, `/support/:ticketId`, `/support/settings` | `pages/support/` — legacy `/client-portal/support-tickets` → `/support` |
| **Settings** | `/settings`, `/settings/organisation-settings`, `/settings/branding`, `/settings/numbering`, `/settings/modules`, `/settings/working-days`, `/settings/retention`, `/settings/license`, `/settings/automation`, `/settings/automation/runs`, `/settings/ai/*`, `/settings/keyboard-shortcuts`, … | `pages/settings/` (`OrganisationSettingsPage`, `BrandingSettingsPage`, `AutomationRulesPage`, `AutomationRuleBuilderPage`, …) |

### 18.3 Staff CRM — sidebar navigation (legacy)

**All paths in `config/navigation.ts` are implemented** (real pages, redirects, or license gates). There are **no** sidebar `PlaceholderPage` stubs.

Previously listed as placeholders (now implemented — see `implementedPaths` in `routes.tsx` and `sap-gui/implementedRoutes.ts`):

| Module | Status |
|--------|--------|
| **Workflows** | Implemented (`WorkflowsPage`, templates, active, client, approval-flow, stage-tracking) |
| **Checklists** | Implemented; master redirects to settings where noted |
| **Documents** | Implemented (`DocumentsVaultPage`, vault filters, **PDF OCR from vault**) |
| **Compliance** | Implemented (MCA, GST, ITR, ROC, annual, due-dates, status, client-history, plus extended trackers) |
| **Calendar** | Implemented (`/calendar/due-dates`, `/calendar/reminders`, meetings & follow-ups) |
| **Communication** | Implemented; `/communication/templates` → settings |
| **Approvals** | Implemented (`ApprovalsCenterPage` and sub-routes) |
| **Master data** | Implemented (`MasterDataPage` and lookup tables) |
| **Audit logs** | Implemented (`AuditCategoryLogsPage` for user-activity, system-events, security-events) |
| **Audits (engagements)** | Implemented Phase 1–2 core (`pages/audits/`); roadmap leftovers: calendar, analytics, settings |
| **Operations** | Implemented (including employee-assignments, internal-notes) |
| **Billing** | Implemented (aging, recurring invoices, payment follow-ups, GST preview, receipt vouchers, financial controls, ledger reconciliation) |
| **Reports (custom builder)** | Implemented (`/reports/builder`, `/reports/saved`, `/reports/scheduled`, `/reports/run/:id`; migration `102`) |
| **IP root** | Redirect → `/ip/dashboard` |

**Intentional roadmap** items live in the SAP GUI department tree only (`roadmapRoutes.ts`) — not in the legacy sidebar.

### 18.4 Settings — implemented routes (Phase 1)

These organisation settings pages are **implemented** (`pages/settings/`):

| Route | Page | API base |
|-------|------|----------|
| `/settings/branches` | `BranchesSettingsPage` | `GET/POST/PUT/DELETE .../settings/branches` |
| `/settings/branding` | `BrandingSettingsPage` | `GET/PUT .../settings/branding`, `POST/GET .../settings/branding/logo` |
| `/settings/directors-partners` | `DirectorsPartnersSettingsPage` | `GET/POST/PUT/DELETE .../settings/directors-partners` |
| `/settings/teams` | `TeamsSettingsPage` | `GET/POST/PUT/DELETE .../teams` |
| `/settings/departments` | `DepartmentsSettingsPage` | `GET/POST/PUT/DELETE .../settings/departments` |
| `/settings/designations` | `DesignationsSettingsPage` | `GET/POST/PUT/DELETE .../settings/designations` |

Permissions: `settings.view` (read), `settings.manage` (create/update/delete). Migration: `077_org_settings_phase1.sql`.

### 18.4b Settings — enterprise configuration center (`105`)

Tabbed org-config cluster (shared nav tabs across pages):

| Route | Page | API |
|-------|------|-----|
| `/settings/organisation-settings` | `OrganisationSettingsPage` | `GET/PUT .../settings` — FY, timezone, currency, email defaults, notification defaults |
| `/settings/branding` | `BrandingSettingsPage` | `GET/PUT .../settings/branding`, logo upload |
| `/settings/numbering` | `NumberingSettingsPage` | `GET/PUT .../settings/numbering` — prefix preview, conflict validation |
| `/settings/modules` | `ModuleSettingsPage` | `GET/PUT .../settings/modules` — 12 CRM module toggles |
| `/settings/working-days` | `WorkingDaysSettingsPage` | `GET/PUT .../settings` — weekday selector + holidays |

API client: `frontend/src/api/organisationSettings.ts`. Branding applied in CRM via `useOrgBranding` (`TopMenuBar` logo + CSS variables). Portal branding via `GET /api/portal/branding` in `PortalLayout`.

### 18.4a Settings — implemented routes (Phase 2)

| Route | Page | API base |
|-------|------|----------|
| `/settings/country-wise-checklists` | `CountryWiseChecklistsPage` | `GET .../checklist-templates?country=` (+ existing checklist CRUD) |
| `/settings/service-wise-checklists` | `ServiceWiseChecklistsPage` | `GET .../checklist-templates?service_type=` |
| `/settings/document-master` | `DocumentMasterSettingsPage` | `GET/POST/PUT/DELETE .../settings/document-types` |
| `/settings/status-master` | `StatusMasterSettingsPage` | `GET/POST/PUT/DELETE .../settings/status-definitions` |
| `/settings/workflow-templates` | `WorkflowTemplatesPage` | `GET/POST/PUT/DELETE .../workflow-templates` (migration `075`) |
| `/settings/task-templates` | `TaskTemplatesSettingsPage` | `GET/POST/PUT/DELETE .../settings/task-templates` |
| `/settings/approval-flows` | `ApprovalFlowsSettingsPage` | `GET/POST/PUT/DELETE .../settings/approval-flows` |
| `/settings/sla-settings` | `SlaSettingsPage` | `GET/POST/PUT/DELETE .../settings/sla-rules` |
| `/settings/deadline-rules` | `DeadlineRulesSettingsPage` | `GET/POST/PUT/DELETE .../settings/deadline-rules` |

Checklist/task/approval template updates bump **version**; assigned snapshots are unchanged. Settings CUD actions are **audit-logged** (`ModuleSettings`). Migration: `078_settings_phase2.sql`.

### 18.4c Settings — implemented routes (Phase 3)

| Route group | Routes | API base |
|-------------|--------|----------|
| Client portal | `/settings/client-login`, `client-permissions`, `client-document-upload`, `client-checklist-view` | `GET/PUT .../settings/portal/*` |
| Billing | `/settings/invoice-settings`, `payment-settings`, `tax-settings`, `receipt-settings`, `payment-gateways` | `GET/PUT .../settings/billing/*`, `.../payment-gateways` |
| Security | `/settings/security`, `two-factor-auth`, `password-policy`, `session-management`, `audit-log-settings`, `data-retention` | `GET/PUT .../settings/security`, `two-factor-auth`, etc. |
| Integrations | `/settings/sendgrid`, `google-drive`, `google-calendar`, `razorpay`, `tally`, `mca-api` | `GET/PUT/POST .../settings/integrations/{provider}[/test]` |
| Backup & data | `/settings/backup`, `restore`, `import-data` → `/tools/import`, `export-data` → `/tools/export`, `data-migration` | `.../settings/data/backups`, `restore`, `jobs` |

Integration and gateway secrets are **AES-encrypted** (`CREDENTIALS_ENCRYPTION_KEY`); API responses expose masked values only. All changes require `settings.view` / `settings.manage` and are audit-logged. Migration: `079_settings_phase3.sql`.

### 18.4d Settings — non-settings nav links

These paths appear in `settingsNavigation.ts` but render **outside** `/settings/*` (implemented shell routes):

| Path | Page |
|------|------|
| `/security/dashboard` | `SecurityDashboardPage` |
| `/security/login-activity` | `LoginActivityPage` |
| `/security/sessions` | `SessionsPage` |
| `/security/password-policy` | `PasswordPolicyPage` |
| `/security/permission-history` | `PermissionHistoryPage` |
| `/sla/dashboard` | `SlaDashboardPage` |
| `/sla/policies` | `SlaPoliciesPage` |
| `/sla/breaches` | `SlaBreachesPage` |
| `/sla/reports` | `SlaReportsPage` |
| `/admin/dashboard` | `AdminDashboardPage` |
| `/escalations/policies`, `/escalations/events` | Escalations module pages |
| `/security/credentials-vault` | Credentials vault page |

`/settings/whatsapp-templates` redirects to `/settings/templates?tab=whatsapp`. `/settings/role-templates` and `/settings/role-compare` are implemented.

### 18.4e Settings — retention, license, automation (2026)

| Route | Page | API |
|-------|------|-----|
| `/settings/retention` | `RetentionSettingsPage` | `.../retention/policies`, `preview`, `archive` |
| `/settings/retention/jobs` | `ArchivalJobsPage` | `.../retention/jobs`, restore |
| `/settings/license` | `LicenseUsageDashboardPage` | `.../license/usage`, `.../license/features` |
| `/settings/automation` | `AutomationRulesPage` | `GET/POST .../automation/rules`, `PATCH .../rules/{id}/status` |
| `/settings/automation/rules/new` | `AutomationRuleBuilderPage` | `POST .../automation/rules` |
| `/settings/automation/rules/:ruleId` | `AutomationRuleBuilderPage` | `GET/PUT .../automation/rules/{id}`, `POST .../rules/{id}/test` |
| `/settings/automation/runs` | `AutomationRunsPage` | `GET .../automation/runs` |
| `/settings/ai` | `AiSettingsPage` | `GET/PUT .../ai/settings` |
| `/settings/ai/prompt-templates` | `AiPromptTemplatesPage` | `GET/POST/PUT/DELETE .../ai/prompt-templates` |
| `/settings/ai/action-logs` | `AiActionLogsPage` | `GET .../ai/action-logs` |

**Automation rules** (`106_automation_rules.sql`): Settings → **Automation Rules**. Builder supports trigger selector, optional key/value conditions, ordered actions (task, assign user, notification, reminder, internal note, start workflow), and **Test rule** modal with sample JSON payload. Execution log shows success/failed/skipped runs with expandable action detail. Permissions: `automation.view` / `automation.manage`. API client: `frontend/src/api/automation.ts`. Full API reference: §5.7 (Task automation rules).

**AI Assistant** (`111_ai_module.sql`): Settings → **AI & Automation** cluster — provider settings (mock default), prompt templates, action logs, and toolbar assistant panel. Permissions: `ai.view` / `ai.manage` / `ai.use`. API client: `frontend/src/api/ai.ts`. Full API reference: §5.20 · §18.4l.

### 18.4f System admin — disaster recovery panel (`107`)

| Route | Page | API |
|-------|------|-----|
| `/system/backups` | `SystemBackupsPage` | `GET/POST /api/system/backups`, `GET/PUT /api/system/backup-retention`, schedule CRUD |
| `/system/database` | `SystemDatabasePage` | `GET /api/system/database/status`, `.../tables`, `.../migrations`, `GET /api/system/health` |

**Disaster recovery panel** (`107_system_backup_enterprise.sql`): System → **Disaster Recovery** (`/system/backups`). Features: backup history table (source, reason, status, size, restore log), **manual backup** (reason required), **scheduled backups** (daily/weekly UTC), **retention settings** (max count, days, auto-prune), **restore wizard** (health check blocks continue → type `RESTORE DATABASE` or DB name → result log), **authenticated download**. Audit trail at `/audit-logs/system-events`. Requires localhost + JWT + system admin. Full API reference: §5.13 (Enterprise disaster recovery).

**Note:** `/settings/backup` and `/settings/restore` remain org-scoped legacy proxies — prefer `/system/backups` for production DR operations.

### 18.4g Tools — import / export center (`108`)

| Route | Page | API |
|-------|------|-----|
| `/tools/import` | `ImportCenterPage` | `GET .../import-export/templates`, `POST .../import` (validate + commit) |
| `/tools/import/jobs/:jobId` | `ImportJobDetailPage` | `GET .../import-jobs/{id}`, `GET .../errors` |
| `/tools/export` | `ExportCenterPage` | `POST .../export`, `GET .../export-jobs` |
| `/tools/export/jobs/:jobId` | `ExportJobDetailPage` | `GET .../export-jobs/{id}/download` |

**Import / export center** (`108_import_export_center.sql`): Tools → **Import Center** / **Export Center**.

**UI features:**
- Select import type + download CSV template
- Upload CSV/XLSX → validate (dry-run) → preview table (valid / invalid / duplicate rows)
- Confirm import (commit valid rows only)
- Import job history + detail page with error report download
- Export: select type, format (CSV/XLSX), optional filters → download completed file
- Export job history + detail page

Permissions: `importexport.view` / `importexport.import` / `importexport.export`. API client: `frontend/src/api/importExport.ts`. Settings `/settings/import-data` and `/settings/export-data` redirect here. Full API reference: §5.17.

### 18.4h Settings — Security Center (`109`)

| Route | Page | API |
|-------|------|-----|
| `/security/dashboard` | `SecurityDashboardPage` | `GET .../security/dashboard` |
| `/security/login-activity` | `LoginActivityPage` | `GET .../login-activity`, `GET .../failed-logins` (`?filter=failed` in UI) |
| `/security/sessions` | `SessionsPage` | `GET .../sessions`, `DELETE .../sessions/{id}` |
| `/security/password-policy` | `PasswordPolicyPage` | `GET/PUT .../password-policy` |
| `/security/permission-history` | `PermissionHistoryPage` | `GET .../permission-history` |

**Security Center** (`109_security_center.sql`): Settings → **Security & Compliance** → **Security Center**. Dashboard shows risk cards (failed logins 24h, active sessions, 2FA enrollments, permission changes 7d), recent failed logins, and API activity summary. Sessions page supports revoke (current session protected). Password policy form covers complexity, expiry, and lockout thresholds. Permission history reads RBAC audit entries.

Permissions: `security.view` / `security.manage` (fallback: `settings.manage`). API client: `frontend/src/api/security.ts`. Full API reference and enforcement limitations: §5.18.

### 18.4i Settings — SLA monitoring (`110`)

| Route | Page | API |
|-------|------|-----|
| `/sla/dashboard` | `SlaDashboardPage` | `GET .../sla/dashboard` |
| `/sla/policies` | `SlaPoliciesPage` | `GET/POST .../sla/policies`, `PUT/DELETE .../policies/{id}` |
| `/sla/breaches` | `SlaBreachesPage` | `GET .../sla/breaches` |
| `/sla/reports` | `SlaReportsPage` | `GET .../sla/reports`, `?format=csv` export |

**SLA monitoring** (`110_sla_module.sql`): Settings → **Operations** → **SLA Monitoring**. Dashboard shows health cards (active timers, met, breached, at-risk), compliance rate, breakdown by entity type, and recent breaches. Policies page supports full CRUD with client/service scoping. Breaches and reports pages filter by entity, priority, client, service, and date range. Client portal ticket detail shows SLA due times and event timeline.

Permissions: `sla.view` / `sla.manage` (fallback: `settings.manage`). API client: `frontend/src/api/sla.ts`. Full API reference and timer notes: §5.19.

### 18.4j Clients — Client 360

| Route | Page | API |
|-------|------|-----|
| `/clients/:clientId/360` | `Client360Page` | `GET .../clients/{clientId}/360` |

**Client 360**: consolidated enterprise view for a single client. Open from **Client 360** button on `ClientDetailPage` or directly via route. UI includes summary cards (tasks, operations, documents, billing, support, compliance, portal), module widgets with deep-links, restricted-section placeholders when permissions are missing, activity timeline (audit + portal events), and quick actions (new task, upload document, create invoice, send email, open chat, assign checklist).

**Permission behavior:** API gate is `clients.view`; each module section is omitted server-side when the user lacks that module's permission (e.g. no `billing.view` → no invoice/payment data returned). Frontend mirrors `visibility` flags with `RestrictedCard` placeholders.

API client: `getClient360()` in `frontend/src/api/clients.ts`. Full API reference and permission matrix: §5.3 (Client 360 aggregate).

### 18.4k HRMS — Employee 360

| Route | Page | API |
|-------|------|-----|
| `/hrms/employees/:employeeId/360` | `Employee360Page` | `GET .../hrms/employees/{employeeId}/360` |

**Employee 360**: consolidated view for a single HRMS employee (canonical `hrms_employees`). Open from **Employee 360** button on `HRMSEmployeeDetailPage`, staff productivity reports, or directly via route. Tabs (`?tab=`): `overview`, `attendance`, `tasks`, `payroll`, `expenses`, `timesheets`, `activity`. Summary cards and restricted-tab placeholders when permissions are missing. Legacy path `/hrms/employee/:employeeId/360` redirects here.

**UI features:**
- Overview: profile, reporting manager, month-at-a-glance cards, assigned operations
- Attendance / Tasks / Payroll / Expenses / Timesheets: module widgets with deep-links to HRMS modules
- Activity: merged HRMS + audit timeline
- Alert when employee has no linked `org_user_id` (tasks/operations may be empty)

**Permission behavior:** API gate is `hrms.view` or `hrms.employees.view`; payroll requires `hrms.payroll.view`; expenses require `hrms.expenses.view` / `hrms.expenses.manage`; tasks require `tasks.view` + linked user; operations require `operations.view` + linked user. Denied sections are omitted from API response (not null placeholders).

API client: `getEmployee360()` in `frontend/src/api/hrms/employees.ts`. Full API reference: §5.8 (Employee 360 aggregate).

### 18.4l Settings — AI Assistant (`111`)

| Route | Page | API |
|-------|------|-----|
| `/settings/ai` | `AiSettingsPage` | `GET/PUT .../ai/settings` |
| `/settings/ai/prompt-templates` | `AiPromptTemplatesPage` | `GET/POST/PUT/DELETE .../ai/prompt-templates` |
| `/settings/ai/action-logs` | `AiActionLogsPage` | `GET .../ai/action-logs` |

**AI Assistant** (`111_ai_module.sql`): Settings → **AI & Automation** → **AI Assistant**. Provider form: `provider_name`, masked API key, `model_name`, `is_enabled`, `mock_mode` (default on). Links to prompt templates and action logs. Prompt templates page: CRUD per `action_type` with `{{context}}` placeholder. Action logs: filterable table with status (`mock`/`success`/`failed`), token estimate, output preview.

**Assistant panel:** `AiAssistantToolbarButton` in the quick access toolbar opens `AiAssistantPanel` (drawer). Four foundation actions: summarize client, summarize document metadata, draft email reply, generate task checklist. `AiActionButton` on entity pages for contextual triggers. All actions call `POST .../ai/actions/test` — **explicit user trigger only**; no background auto-send.

**Mock mode:** Default on; output tagged **MOCK — no external API call**. Live providers require `mock_mode` off, `is_enabled` on, encrypted API key, and `RegisterProviderFactory` registration (core ships `mock` only).

Permissions: `ai.view` / `ai.manage` / `ai.use` (fallback: `settings.manage`). API client: `frontend/src/api/ai.ts`. Security: [`backend/internal/ai/SECURITY.md`](backend/internal/ai/SECURITY.md). Full API reference: §5.20.

### 18.4m Dashboard — Attendance Control Center

| Route | Page | API |
|-------|------|-----|
| `/dashboard/attendance` | `EmployeeAttendancePage` | `GET .../attendance/dashboard`, punch-in/out, extended attendance endpoints (§5.8) |

**Attendance Control Center** (Jul 2026): Dashboard → **Attendance** (`D→A`). Tabbed layout with CSS namespace `acc`. **My Attendance** (all users): personal punch panel with work-mode selector (`office` / `home` / `client` / `field`), notice board v2, monthly calendar, payroll impact preview, upcoming holidays & leave. **Team Attendance** / **Approvals** / **Monthly Summary** (HR admin or manager): 12 KPI cards, shift & department breakdown, today's attendance table (15 columns, timeline drawer, regularize action), live punch feed, exceptions panel, regularisation approve/reject, location compliance, policy snapshot, monthly summary table (11 columns), pattern alerts. Command bar filters by date, department, employee, status.

**Permission behavior:** Punch requires linked `hrms_employees` record (`ensureMyEmployee` bootstrap). Team tabs gated by `useHRMSAccess` (`isHRAdmin || isManager`). All widgets call API — no frontend mock data; extended endpoints may return empty until backend wired.

API client: `frontend/src/api/hrms/attendanceDashboard.ts`. Full API reference: §5.8 (Attendance Control Center). Legacy HRMS admin list remains at `/hrms/attendance`.

### 18.4n Public — marketing site

| Route | Page | Notes |
|-------|------|-------|
| `/` | `HomePage` | Hero, feature/module/security/pricing sections, embedded demo form |
| `/features` | `FeaturesPage` | Full feature grid + module showcase |
| `/pricing` | `PricingPage` | Pricing tiers + FAQ |
| `/contact` | `ContactPage` | Demo request form |

**Public marketing site:** Unauthenticated SaaS landing for CA/tax/compliance firms. Components in `frontend/src/components/public/landing/`; styles in `landing.css`. `PublicNavbar` / `PublicFooter` wrap all `PublicLayout` routes (marketing + auth). Demo form logs locally — **no public enquiry API** yet (`POST .../enquiries` requires org auth). Auth: `/login`, `/request-access`, `/forgot-password`, `/reset-password`. Full screen reference: §7.1.

### 18.5 SAP GUI shell — roadmap paths

The SAP GUI department tree (`config/sap-gui/departments.ts`) includes nav entries **beyond** the legacy sidebar. Paths in `roadmapRoutes.ts` render **`PlaceholderPage` with a Roadmap badge** (navigable, not blank):

| Path | Notes |
|------|-------|
| `/dashboard/launchpad` | Customisable launchpad widgets |
| `/meetings/agenda-templates` | Reusable meeting agendas |
| `/meetings/action-items` | Cross-meeting action tracker |
| `/notifications/scheduled-alerts` | Scheduled notification rules UI |
| `/audit-logs/portal` | Client-portal audit stream |
| `/audits/programs` | Audits — audit programs (**implemented**) |
| `/audits/working-papers` | Audits — working papers (**implemented**) |
| `/audits/findings` | Audits — findings (**implemented**) |
| `/audits/reviews` | Audits — review & sign-off (**implemented**) |
| `/audits/deliverables` | Audits — reports & deliverables (**implemented**) |
| `/audits/calendar` | Audits Phase 2 — audit calendar |
| `/audits/analytics` | Audits Phase 2 — analytics |
| `/audits/settings` | Audits Phase 2 — module settings |

`/meetings/minutes` redirects to `/calendar/meetings?tab=mom` (implemented).

All other SAP GUI paths are implemented or redirect to a canonical route. Full machine-readable list: [`frontend/scripts/route-inventory.json`](frontend/scripts/route-inventory.json) · [`frontend/docs/route-inventory.md`](frontend/docs/route-inventory.md)

### 18.6 Backend CLI utilities

| Command | Location | Purpose |
|---------|----------|---------|
| `go run ./cmd/api` | `backend/cmd/api/main.go` | Main HTTP server — config, DB, S3, routes, schedulers |
| `go run ./cmd/seedtasks` | `backend/cmd/seedtasks/main.go` | Insert sample tasks for first organisation (dev/demo) |
| `go run ./cmd/genlicense` | `backend/cmd/genlicense/main.go` | Generate dev license keys for `/system/license` activation |

DB inspection/migrations via **system API** (`/api/system/database/*`) or Cockpit.

### 18.7 Tools — Python backend (`PracWebTools/pybackend`)

**Entry:** `python run.py` · **Port:** `8100` (env `APP_PORT`) · **Framework:** FastAPI

Routers registered in `app/main.py`: `health`, `invoice_extractor`, `gstr1`, `sbi_statement_extractor`, `pdf_tools` (OCR), `income_tax`, `pdf_basic_tools`, `document_pack`, `conversions`.

| Method | Route | Router file | Purpose | Status |
|--------|-------|-------------|---------|--------|
| GET | `/health` | `app/routers/health.py` | Health check | Implemented |
| POST | `/api/tools/invoice-extractor/extract` | `app/routers/invoice_extractor.py` | Phoenix/Tally PDF → invoice fields | Implemented |
| POST | `/api/tools/gstr1/build` | `app/routers/gstr1.py` | Multi-PDF → GSTR-1 JSON | Implemented |
| POST | `/api/tools/bankstatement-extractor/sbi-v1/extract` | `app/routers/sbi_statement_extractor.py` | SBI PDF → transactions (SQLite) | Implemented |
| GET/PATCH/DELETE | `.../sbi-v1/extractions…` | same | List / get / PDF / remarks / delete | Implemented |
| POST | `/api/tools/bank-statements/extract` | `app/routers/conversions.py` | HDFC / ICICI / Axis PDF extract | Implemented |
| POST | `/api/tools/pdf-tools/ocr-to-docx` (+ jobs) | `app/routers/pdf_tools.py` | Scanned PDF → DOCX job | Implemented |
| POST | `/api/tools/pdf-tools/*` | `app/routers/pdf_basic_tools.py` | Merge, split, compress, images, security, redact, compare, PDF/A, duplex, extract, … | Implemented |
| POST | `/api/tools/ocr/image-to-text` | `conversions.py` | Image OCR | Implemented |
| POST | `/api/tools/word/docx-to-pdf` | same | Word → PDF | Implemented |
| POST | `/api/tools/convert` | same | File format conversion | Implemented |
| POST | `/api/tools/pdf-tools/court-filing-optimise` | same | Court filing size optimise | Implemented |
| POST | `/api/tools/income-tax/*` | `income_tax.py` | Form 16 / 26AS / AIS-TIS extract | Implemented |
| POST | `/api/tools/document-pack/*` | `document_pack.py` | Board resolution + name-change packs | Implemented |

**Pybackend scaffold:**

```text
PracWebTools/pybackend/
├── app/
│   ├── main.py              # FastAPI app, CORS, router registration
│   ├── config.py            # Settings from .env
│   ├── db/session.py        # SQLite init (SBI extractions)
│   ├── routers/             # health, invoice, gstr1, sbi, pdf_tools, pdf_basic_tools,
│   │                        # income_tax, document_pack, conversions
│   ├── services/            # OCR, PDF ops, GSTR-1, SBI, bank_statement_extractors, conversions
│   └── utils/
├── data/                    # SQLite DB + OCR debug output
├── tests/                   # incl. test_conversions.py
├── requirements.txt
└── run.py
```

### 18.8 Tools — frontend routes (`PracWebTools/toolsFrontend`)

**Entry:** `pnpm dev` · **Port:** `4000` · **Proxy:** unset `VITE_PYBACKEND_URL` → Vite proxies `/api/tools` → pybackend `:8100` (5-minute timeout)

**Catalog:** `src/data/toolsRegistry.ts` — ~**125 active** tools across **14** categories (`pdf`, `ocr`, `word`, `spreadsheet`, `gst`, `income_tax`, `tds`, `banking`, `accounting`, `compliance`, `payroll`, `registrations`, `legal`, `utilities`). Full route table: [PracWebTools/README.md](PracWebTools/README.md). Amber “Backend Needed” / “Coming Soon” badges are **not** used in the shipped catalog; tools needing server work set `backendRequired` and call pybackend.

**Jul–31 Jul 2026:** AppShell + registry; spreadsheet suite; **catalog activation** (PDF basic ops live; banking HDFC/ICICI/Axis + universal; accounting/TDS/payroll/registrations/legal/compliance pages; Nivah GST; conversions). Phoenix GSTR-1 + SBI + OCR remain CRM-`toolproxy` primary flows; other pybackend routes are tools-SPA direct unless proxied.

**Dev tunnel / reverse proxy (`vite.config.ts`):** Vite 6 blocks unknown `Host` headers with **403**. `server.allowedHosts` includes `tools.db2.in`. `server.cors` allows `tools.db2.in` + localhost/`127.0.0.1` `:4000`.

**Branding:** `index.html` links `public/favicon.ico` + `public/favicon.svg`.

| Route area | Examples | Pybackend | Status |
|------------|----------|-----------|--------|
| `/`, `/tools`, `/jobs` | Catalog, favourites, jobs metadata | — | Active |
| `/pdf-tools/*` | OCR, merge–split–compress, duplex, PDF/A, redact, compare, … | `pdf_tools` + `pdf_basic_tools` | Active |
| `/ocr-tools/*`, `/word-tools/*` | Image OCR, Word→PDF, document builder | conversions (+ frontend) | Active |
| `/spreadsheet-tools/*` | Merge, split, clean, map, validate, CSV↔Excel | Frontend | Active |
| `/gst-tools/*`, `/clientSpecificTools/pheonix` | GSTR toolkit, Nivah, Phoenix | invoice + gstr1 (Phoenix/Nivah) | Active |
| `/invoice-bulk-to-gst-json` | Bulk invoice → GST JSON | Related extract/build | Active (legacy `/invoiceBulkToGSTJosn` redirects) |
| `/bankstatement-extractor/sbi…`, `/banking-tools/*` | SBI + HDFC/ICICI/Axis + universal + analysis | SBI + `bank-statements/extract` | Active |
| `/income-tax-tools/*` | Calculators, Form 16/26AS/AIS, Quicko | income_tax (+ frontend) | Active |
| `/tds-tools/*` | Return validator, challan matcher, Form 16/16A prep | Mostly frontend | Active |
| `/accounting-tools/*` | Invoice extractors, Tally XML, FAR, ageing, … | Partial / frontend | Active |
| `/compliance-tools/*` | MCA packs, DIN/KYC, due dates, … | document_pack (+ frontend) | Active |
| `/payroll-tools/*`, `/registration-tools/*` | Salary/PF/ESI; GST/PAN/Udyam/DSC | Frontend | Active |
| `/legal-tools/*` | Notices, court formatter, filing PDF optimiser | court-filing + frontend | Active |
| `/utility-tools/*` | Text case, QR, file format converter | `/convert` (+ frontend) | Active |
| `/accounts` | Accounts dashboard | — | Active |

**Tools frontend scaffold:**

```text
PracWebTools/toolsFrontend/
├── public/
│   ├── favicon.ico
│   └── favicon.svg
├── src/
│   ├── App.tsx                 # React Router routes (lazy pages)
│   ├── data/toolsRegistry.ts   # Source of truth (~125 tools, 14 categories)
│   ├── pages/                  # Category dashboards + per-tool pages
│   ├── features/               # Phoenix/Nivah GST workspaces, SBI analysis, …
│   ├── lib/api/                # pybackend HTTP clients (ocr, conversions, …)
│   └── components/             # AppShell, ToolCard, shared workspaces
├── src-tauri/                  # Desktop shell (WiX MSI / NSIS)
├── index.html
├── vite.config.ts              # Port 4000, /api/tools proxy, allowedHosts + cors
└── package.json
```
### 18.9 CRM ↔ Tools integration

**Embedded (primary):** CRM pages call Go proxy `GET/POST /api/organisations/{orgId}/tools/*` (`frontend/src/api/tools.ts`). Go forwards to pybackend (`TOOLS_API_URL`).

**External fallback:** `frontend/src/config/toolsApp.ts` (`VITE_TOOLS_APP_URL`, default `http://localhost:4000`):

| CRM path | Tools app path (fallback) | Transaction code |
|----------|---------------------------|------------------|
| `/tools/pdf-ocr` | `/pdf-tools/ocr-to-docx` | OCR |
| `/tools/sbi-bank-statement` | `/bankstatement-extractor/sbiBankStatementExtractorV1` | SBI |
| `/tools/gstr1` | `/gst-return-json-converter` | GSTR1 |
| `/tools/invoice-extractor` | `/invoice-extractor` | TOOLIE |

---

## 19. Quick Reference Links

| Document | Path |
|----------|------|
| Extended handover doc | [aboutProjectDetailed.md](aboutProjectDetailed.md) |
| Backend README | [backend/README.md](backend/README.md) |
| Frontend README | [frontend/README.md](frontend/README.md) |
| Tools README | [PracWebTools/README.md](PracWebTools/README.md) |
| Client portal deploy | [deploy/client-portal/DEPLOYMENT.md](deploy/client-portal/DEPLOYMENT.md) |
| **Production deploy** | [deploy/production/README.md](deploy/production/README.md) · [HARDENING.md](deploy/production/HARDENING.md) · [.env.production.example](.env.production.example) |
| Production Nginx | [deploy/nginx/pracsphere.conf.example](deploy/nginx/pracsphere.conf.example) · [proxy-params.conf](deploy/nginx/proxy-params.conf) |
| Config validation | [backend/platform/config/validate.go](backend/platform/config/validate.go) |
| Portal URL config (staff CRM) | [frontend/src/config/portalUrl.ts](frontend/src/config/portalUrl.ts) |
| Backend Dockerfile | [backend/Dockerfile](backend/Dockerfile) |
| CI workflow | [.github/workflows/go.yml](.github/workflows/go.yml) |
| Migrations | [backend/platform/db/migrations/](backend/platform/db/migrations/) |
| Route registration | [backend/routes/routes.go](backend/routes/routes.go) |
| Frontend routes | [frontend/src/config/routes.tsx](frontend/src/config/routes.tsx) |
| Navigation config | [frontend/src/config/navigation.ts](frontend/src/config/navigation.ts) |
| SAP GUI departments | [frontend/src/config/sap-gui/departments.ts](frontend/src/config/sap-gui/departments.ts) |
| Route inventory JSON | [frontend/scripts/route-inventory.json](frontend/scripts/route-inventory.json) |
| Mobile / PWA notes | [MOBILE.md](MOBILE.md) |
| Staff mobile app (Expo) | [mobileapps/pracca/README.md](mobileapps/pracca/README.md) |
| Performance notes | [PERFORMANCE.md](PERFORMANCE.md) · README §15.1 |
| Performance indexes (phase 2) | [backend/platform/db/migrations/175_performance_indexes_phase2.sql](backend/platform/db/migrations/175_performance_indexes_phase2.sql) |
| Communication message list cap | [backend/internal/communication/repository.go](backend/internal/communication/repository.go), [frontend/src/pages/communication/MessageLogsListPage.tsx](frontend/src/pages/communication/MessageLogsListPage.tsx) |
| **Testing guide** | [TESTING.md](TESTING.md) — `go test ./...`, `pnpm test`, CI matrix, coverage map (§15.2) |
| Client 360 backend | [backend/internal/clients/client360_*.go](backend/internal/clients/) |
| Client 360 frontend | [frontend/src/pages/clients/Client360Page.tsx](frontend/src/pages/clients/Client360Page.tsx) |
| Manager portfolio | [backend/internal/clients/managers_*.go](backend/internal/clients/), [frontend/src/pages/clients/ManagerPortfolioPage.tsx](frontend/src/pages/clients/ManagerPortfolioPage.tsx) |
| Client agreements backend | [backend/internal/agreements/](backend/internal/agreements/) |
| Client agreements frontend | [frontend/src/pages/agreements/](frontend/src/pages/agreements/), [frontend/src/api/agreements.ts](frontend/src/api/agreements.ts) |
| Agreements migration | [backend/platform/db/migrations/139_client_agreements.sql](backend/platform/db/migrations/139_client_agreements.sql) |
| **Audits (engagements) backend** | [backend/internal/audits/](backend/internal/audits/) |
| **Audits (engagements) frontend** | [frontend/src/pages/audits/](frontend/src/pages/audits/), [frontend/src/api/audits.ts](frontend/src/api/audits.ts), [frontend/src/types/audits.ts](frontend/src/types/audits.ts) |
| Audits migrations | [192_audits_module.sql](backend/platform/db/migrations/192_audits_module.sql) … [198_audit_findings_hardening.sql](backend/platform/db/migrations/198_audit_findings_hardening.sql) |
| Public landing site | [frontend/src/components/public/landing/](frontend/src/components/public/landing/), [frontend/src/pages/public/](frontend/src/pages/public/) |
| SSE logging middleware | [backend/platform/middleware/logging.go](backend/platform/middleware/logging.go) |
| Task dashboard backend | [backend/internal/tasks/dashboard.go](backend/internal/tasks/dashboard.go), [dashboard_entity.go](backend/internal/tasks/dashboard_entity.go), [filters.go](backend/internal/tasks/filters.go) |
| Task dashboard frontend | [frontend/src/pages/tasks/TaskDashboardPage.tsx](frontend/src/pages/tasks/TaskDashboardPage.tsx), [taskDashboardNavigation.ts](frontend/src/pages/tasks/taskDashboardNavigation.ts) |
| Task board backend | [backend/internal/tasks/board_repository.go](backend/internal/tasks/board_repository.go), [extensions_handler.go](backend/internal/tasks/extensions_handler.go), [extensions_service.go](backend/internal/tasks/extensions_service.go), [dependency_test.go](backend/internal/tasks/dependency_test.go) |
| Task board frontend | [frontend/src/pages/tasks/TaskBoardPage.tsx](frontend/src/pages/tasks/TaskBoardPage.tsx), [components/TaskDetailDrawer.tsx](frontend/src/pages/tasks/components/TaskDetailDrawer.tsx), [components/TaskCommentsTimeline.tsx](frontend/src/pages/tasks/components/TaskCommentsTimeline.tsx), [TaskDetailPage.tsx](frontend/src/pages/tasks/TaskDetailPage.tsx) |
| Task bulk assign UI | [frontend/src/components/bulk/BulkAssignModal.tsx](frontend/src/components/bulk/BulkAssignModal.tsx), [frontend/src/components/bulk/BulkAssignResultModal.tsx](frontend/src/components/bulk/BulkAssignResultModal.tsx), [frontend/src/pages/tasks/TaskListPage.tsx](frontend/src/pages/tasks/TaskListPage.tsx) |
| Entity notes backend | [backend/internal/notes/repository.go](backend/internal/notes/repository.go), [routes.go](backend/internal/notes/routes.go), [repository_test.go](backend/internal/notes/repository_test.go) |
| Entity notes frontend | [frontend/src/components/notes/EntityNotesPanel.tsx](frontend/src/components/notes/EntityNotesPanel.tsx) |
| Enquiries frontend | [frontend/src/pages/enquiries/EnquiryDetailPage.tsx](frontend/src/pages/enquiries/EnquiryDetailPage.tsx), [LeadPipelinePage.tsx](frontend/src/pages/enquiries/LeadPipelinePage.tsx), [LeadAnalyticsPage.tsx](frontend/src/pages/enquiries/LeadAnalyticsPage.tsx), [components/ConvertEnquiryModal.tsx](frontend/src/pages/enquiries/components/ConvertEnquiryModal.tsx) |
| Enquiries pipeline backend | [backend/internal/enquiries/pipeline_repository.go](backend/internal/enquiries/pipeline_repository.go), [pipeline_handler.go](backend/internal/enquiries/pipeline_handler.go) |
| Billing create invoice frontend | [frontend/src/pages/billing/InvoicePage.tsx](frontend/src/pages/billing/InvoicePage.tsx), [ProformaPage.tsx](frontend/src/pages/billing/ProformaPage.tsx), [components/InvoiceFormFields.tsx](frontend/src/pages/billing/components/InvoiceFormFields.tsx), [components/InvoiceItemsTable.tsx](frontend/src/pages/billing/components/InvoiceItemsTable.tsx), [components/BillingSectionTabBar.tsx](frontend/src/pages/billing/components/BillingSectionTabBar.tsx), [billingInvoiceTabNav.ts](frontend/src/pages/billing/billingInvoiceTabNav.ts) |
| Billing dashboard | [backend/internal/billing/dashboard.go](backend/internal/billing/dashboard.go), [dashboard_entity.go](backend/internal/billing/dashboard_entity.go), [dashboard_test.go](backend/internal/billing/dashboard_test.go), [frontend/src/pages/billing/BillingDashboardPage.tsx](frontend/src/pages/billing/BillingDashboardPage.tsx), [frontend/src/api/billingDashboard.ts](frontend/src/api/billingDashboard.ts) |
| Billing invoice list + export | [backend/internal/billing/export.go](backend/internal/billing/export.go), [export_test.go](backend/internal/billing/export_test.go), [frontend/src/pages/billing/InvoiceListPage.tsx](frontend/src/pages/billing/InvoiceListPage.tsx), [components/InvoicePreviewDrawer.tsx](frontend/src/pages/billing/components/InvoicePreviewDrawer.tsx), [components/ReceiptVoucherModal.tsx](frontend/src/pages/billing/components/ReceiptVoucherModal.tsx) |
| Billing tax invoice document | [backend/internal/billing/invoice_preview_export.go](backend/internal/billing/invoice_preview_export.go), [invoice_preview_export_test.go](backend/internal/billing/invoice_preview_export_test.go), [frontend/src/pages/billing/components/InvoiceDocument.tsx](frontend/src/pages/billing/components/InvoiceDocument.tsx), [invoiceDocumentActions.ts](frontend/src/pages/billing/components/invoiceDocumentActions.ts), [printInvoiceDocument.tsx](frontend/src/pages/billing/components/printInvoiceDocument.tsx), [InvoiceDataTable.tsx](frontend/src/pages/billing/components/InvoiceDataTable.tsx) |
| Billing receipt list | [frontend/src/pages/billing/ReceiptPage.tsx](frontend/src/pages/billing/ReceiptPage.tsx), [components/CreateReceiptModal.tsx](frontend/src/pages/billing/components/CreateReceiptModal.tsx), [components/ReceiptDetailDrawer.tsx](frontend/src/pages/billing/components/ReceiptDetailDrawer.tsx), [frontend/src/api/payments.ts](frontend/src/api/payments.ts) |
| Billing client ledger | [backend/internal/billing/ledger_repository.go](backend/internal/billing/ledger_repository.go), [ledger_repository_test.go](backend/internal/billing/ledger_repository_test.go), [ledger_export.go](backend/internal/billing/ledger_export.go), [frontend/src/pages/billing/LedgerPage.tsx](frontend/src/pages/billing/LedgerPage.tsx), [frontend/src/api/ledger.ts](frontend/src/api/ledger.ts) |
| Billing opening balance voucher | [backend/internal/billing/opening_balance_preview.go](backend/internal/billing/opening_balance_preview.go), [opening_balance_preview_export.go](backend/internal/billing/opening_balance_preview_export.go), [opening_balance_preview_export_test.go](backend/internal/billing/opening_balance_preview_export_test.go), [frontend/src/pages/billing/OpeningBalancePage.tsx](frontend/src/pages/billing/OpeningBalancePage.tsx), [components/OpeningBalancePreviewDrawer.tsx](frontend/src/pages/billing/components/OpeningBalancePreviewDrawer.tsx), [frontend/src/api/openingBalances.ts](frontend/src/api/openingBalances.ts) |
| Fee quotes backend | [backend/internal/feequotes/](backend/internal/feequotes/), [repository_test.go](backend/internal/feequotes/repository_test.go), migration [140_fee_quotes.sql](backend/platform/db/migrations/140_fee_quotes.sql) |
| Fee quotes frontend | [frontend/src/pages/billing/fee-quotes/](frontend/src/pages/billing/fee-quotes/), [frontend/src/api/feeQuotes.ts](frontend/src/api/feeQuotes.ts), [frontend/src/types/feeQuotes.ts](frontend/src/types/feeQuotes.ts) |
| Org services hook | [frontend/src/hooks/useOrgServices.ts](frontend/src/hooks/useOrgServices.ts) |
| Linked entity chat | [frontend/src/components/chat/LinkedChatPanel.tsx](frontend/src/components/chat/LinkedChatPanel.tsx), [frontend/src/hooks/chat/useEntityChatThread.ts](frontend/src/hooks/chat/useEntityChatThread.ts), [frontend/src/pages/communication/chat/ChatHeader.tsx](frontend/src/pages/communication/chat/ChatHeader.tsx) |
| Chat popup / calls | [frontend/src/components/chat/ChatPopup.tsx](frontend/src/components/chat/ChatPopup.tsx), [frontend/src/context/chat/CallContext.tsx](frontend/src/context/chat/CallContext.tsx) |
| Auth session context | [frontend/src/context/AuthContext.tsx](frontend/src/context/AuthContext.tsx) |
| Task board migration | [backend/platform/db/migrations/120_tasks_professional_board.sql](backend/platform/db/migrations/120_tasks_professional_board.sql) |
| Employee 360 backend | [backend/internal/hrms/employee360_*.go](backend/internal/hrms/) |
| Employee 360 frontend | [frontend/src/pages/hrms/employees/Employee360Page.tsx](frontend/src/pages/hrms/employees/Employee360Page.tsx) |
| My Expense frontend | [frontend/src/pages/expenses/](frontend/src/pages/expenses/), [frontend/src/api/hrms/expenses.ts](frontend/src/api/hrms/expenses.ts), [frontend/src/config/navigation.ts](frontend/src/config/navigation.ts), [frontend/src/config/sap-gui/departments.ts](frontend/src/config/sap-gui/departments.ts) |
| HRMS settings read access | [backend/internal/hrms/routes.go](backend/internal/hrms/routes.go) — `GET .../hrms/settings` |
| Attendance Control Center backend | [backend/internal/hrms/handlers_attendance_ext.go](backend/internal/hrms/handlers_attendance_ext.go), [routes.go](backend/internal/hrms/routes.go) |
| Attendance Control Center frontend | [frontend/src/pages/employee-dashboard/EmployeeAttendancePage.tsx](frontend/src/pages/employee-dashboard/EmployeeAttendancePage.tsx), [attendance-control-center.css](frontend/src/pages/employee-dashboard/attendance-control-center.css), [frontend/src/pages/employee-dashboard/components/](frontend/src/pages/employee-dashboard/components/), [frontend/src/api/hrms/attendanceDashboard.ts](frontend/src/api/hrms/attendanceDashboard.ts), [frontend/src/types/hrms.types.ts](frontend/src/types/hrms.types.ts) |
| System license + genlicense | [backend/cmd/genlicense/main.go](backend/cmd/genlicense/main.go), [backend/internal/system/license.go](backend/internal/system/license.go), [frontend/src/pages/system/SystemLicensePage.tsx](frontend/src/pages/system/SystemLicensePage.tsx) |
| SLA backend | [backend/internal/sla/](backend/internal/sla/) |
| SLA frontend | [frontend/src/pages/sla/](frontend/src/pages/sla/), [frontend/src/api/sla.ts](frontend/src/api/sla.ts) |
| SLA migration | [backend/platform/db/migrations/110_sla_module.sql](backend/platform/db/migrations/110_sla_module.sql) |
| AI backend | [backend/internal/ai/](backend/internal/ai/) |
| AI security notes | [backend/internal/ai/SECURITY.md](backend/internal/ai/SECURITY.md) |
| AI frontend | [frontend/src/pages/settings/AiSettingsPage.tsx](frontend/src/pages/settings/AiSettingsPage.tsx), [frontend/src/components/ai/](frontend/src/components/ai/), [frontend/src/api/ai.ts](frontend/src/api/ai.ts) |
| AI migration | [backend/platform/db/migrations/111_ai_module.sql](backend/platform/db/migrations/111_ai_module.sql) |
| Mail client backend | [backend/internal/mailclient/](backend/internal/mailclient/) |
| Mail client frontend | [frontend/src/pages/communication/mail/](frontend/src/pages/communication/mail/) |
| Mail migrations | [backend/platform/db/migrations/072_mail_client.sql](backend/platform/db/migrations/072_mail_client.sql), [073_mail_shared_inbox.sql](backend/platform/db/migrations/073_mail_shared_inbox.sql) |
| Visitors backend | [backend/internal/visitors/](backend/internal/visitors/) |
| Visitors frontend | [frontend/src/pages/visitors/](frontend/src/pages/visitors/) |
| Metrics history migration | [backend/platform/db/migrations/083_system_metrics_history.sql](backend/platform/db/migrations/083_system_metrics_history.sql) |
| Office visitors migration | [backend/platform/db/migrations/084_office_visitors.sql](backend/platform/db/migrations/084_office_visitors.sql) |
| **Chat backend** | [backend/internal/chat/](backend/internal/chat/) |
| **Chat frontend** | [frontend/src/pages/communication/chat/](frontend/src/pages/communication/chat/), [frontend/src/components/chat/](frontend/src/components/chat/), [frontend/src/context/chat/](frontend/src/context/chat/) |
| **Chat migrations** | [086_create_chat_module.sql](backend/platform/db/migrations/086_create_chat_module.sql), [087_create_chat_attachments.sql](backend/platform/db/migrations/087_create_chat_attachments.sql) |
| Permission audit doc | [backend/docs/permission-audit.md](backend/docs/permission-audit.md) |
| **API overview** | [backend/docs/api-overview.md](backend/docs/api-overview.md) |
| **Frontend route inventory** | [frontend/docs/route-inventory.md](frontend/docs/route-inventory.md) |
| Audit coverage doc | [backend/docs/audit-coverage.md](backend/docs/audit-coverage.md) |
| Retention migration | [114_retention_module.sql](backend/platform/db/migrations/114_retention_module.sql) |
| Licensing migration | [115_subscription_licensing.sql](backend/platform/db/migrations/115_subscription_licensing.sql) |
| Support desk migration | [113_support_desk.sql](backend/platform/db/migrations/113_support_desk.sql) |
| Tools pybackend | [PracWebTools/pybackend/README.md](PracWebTools/pybackend/README.md) |
| Tools frontend routes | [PracWebTools/toolsFrontend/src/App.tsx](PracWebTools/toolsFrontend/src/App.tsx) |

---

## License

Private / internal use.

