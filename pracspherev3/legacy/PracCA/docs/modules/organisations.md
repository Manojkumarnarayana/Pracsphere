# Organisations & users

**Status:** Implemented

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
