# SLA

**Status:** Implemented (Partial: approximate business-hours)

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
