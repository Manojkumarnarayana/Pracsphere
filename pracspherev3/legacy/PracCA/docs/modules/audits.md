# Audits (engagements)

**Status:** Implemented (Phase 1–2 core).
**Planned / Placeholder UI:** `/audits/calendar`, `/audits/analytics`, `/audits/settings` only.

Distinct from system Audit Logs (`internal/auditlogs`, `/audit-logs`).

> Excerpted from former §5.3 (includes surrounding client context — trim when editing).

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
