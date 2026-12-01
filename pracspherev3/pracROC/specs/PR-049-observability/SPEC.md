# PR-049-observability — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-049 |
| Name | Observability |
| Product | PracROC |
| Status | Partial — data module built; instrumentation built outside the module; collection, tracing, queue visibility and System Health UI planned |
| Priority | High (enterprise readiness; prerequisite for PR-050 / PR-051 evidence) |
| Type | Platform / operations module |
| Dependencies | PR-001 foundation, PR-002 authentication, PR-003 tenancy, PR-004 / PR-047 roles; downstream PR-050, PR-051 |

---

## 2. Purpose

Give operators and the release-acceptance process a tenant-scoped, queryable record of how the
platform behaves: which services exist and how healthy they are, what metrics were observed, which
background jobs ran and how they ended, which errors occurred and where, which alerts were raised
and how they were handled, and a ledger of those state changes. Combine that recorded evidence with
the live instrumentation of the API process (request IDs, structured logs, health probes) so that an
incident can be followed from a user-visible `request_id` to a log line, an error record and an alert.

---

## 3. Objectives

1. Persist service, metric, job-run, error, alert and history records per tenant (Built).
2. Expose them through tenant-scoped REST endpoints with admin-only mutations (Built).
3. Record a history row for every lifecycle transition (Partial — service and alert only).
4. Correlate every request, log line and error body through one request ID (Built, `core/middleware.py`).
5. Emit structured, redacted logs configurable by `LOG_LEVEL` / `LOG_FORMAT` (Built, `core/logging.py`).
6. Provide liveness, readiness and dependency probes (Built, `health.py`, `settings.py:get_system_health`).
7. Show health, alerts and errors in the frontend (Built read-only; System Health page Planned).
8. Collect metrics, traces, errors and job runs automatically from the running system (Planned).
9. Enforce a single status / severity vocabulary end to end (Planned).

---

## 4. Scope

### In

- Tables `observability_services`, `observability_metrics`, `observability_job_runs`,
  `observability_errors`, `observability_alerts`, `observability_history` (migration `0049_observability`).
- Router `backend/app/api/v1/observability.py`: 14 routes (see `API.md`).
- Schemas `backend/app/schemas/observability.py`.
- Frontend `#observability` dashboard and `#observability/<id>` details, client `frontend/src/api/observability.ts`.
- Documentation of the related instrumentation so readers know what already exists.

### Out

- The instrumentation code itself (owned by PR-001 and hardening batches).
- Audit / security events (PR-048), production-readiness assessments (PR-050), release evidence (PR-051).
- External monitoring stacks, log shipping, APM agents, paging integrations, notification delivery.

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | Table | Identity within tenant | Notes |
|---|---|---|---|
| Service | `observability_services` | `service_code` (unique per tenant, stored upper-case) | A component that can be healthy or not: API, database, worker, external MCA endpoint. Carries latest health, latency, uptime and timestamps. |
| Metric snapshot | `observability_metrics` | none (append-only series) | One observed value of a named metric, optionally attached to a service, with `dimensions_json` free text. |
| Job run | `observability_job_runs` | none | One execution of a background job: queue, status, timings, attempt / retry counters, error, worker. |
| Error record | `observability_errors` | none; `fingerprint` groups repeats | One error occurrence with trace / request / user / route / stack references. |
| Alert | `observability_alerts` | none | A raised condition with severity, status lifecycle, assignee, resolution and an optional link to another record. |
| History event | `observability_history` | none | Ledger of state changes; `subject_type` + `subject_reference` point at the subject. |

### 5.2 Vocabularies

These are the values the batch intends. **As built, none is enforced**: the columns are
`String(40)`, the router applies `.upper()` and stores any string. The frontend recognises only the
values marked with an asterisk (health colour map and counters; `OPEN` for the open-alert counter).

| Field | Intended values | Default (model + migration) |
|---|---|---|
| `observability_services.health_status` | `HEALTHY`\*, `DEGRADED`\*, `UNHEALTHY`\*, `UNKNOWN` | `UNKNOWN` |
| `observability_job_runs.status` | `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `RETRYING`, `CANCELLED` (proposal; only `PENDING` appears in code) | `PENDING` |
| `observability_errors.severity` | `INFO`, `WARNING`, `ERROR`, `CRITICAL` | `ERROR` |
| `observability_alerts.severity` | `INFO`, `WARNING`, `ERROR`, `CRITICAL` | `WARNING` |
| `observability_alerts.status` | `OPEN`\*, `ACKNOWLEDGED`, `RESOLVED`, `SUPPRESSED` | `OPEN` |
| `observability_history.event_type` | `SERVICE_CREATED`, `SERVICE_HEALTH_CHANGED`, `ALERT_CREATED`, `ALERT_STATUS_CHANGED` (the four the router writes) | — |
| `observability_history.subject_type` | `SERVICE`, `ALERT` (as written by the router) | — |

Related vocabularies outside the module: `GET /api/v1/settings/system-health` components use
`Literal["HEALTHY", "DOWN"]` (`backend/app/schemas/settings.py:SystemHealthComponent`); the mock
screen shows Healthy / Degraded / Down / Maintenance. Reconciling these is Known Gap 3 in `README.md`.

### 5.3 Rules enforced by the code

- `service_code`, `component_type`, `environment`, `health_status` are upper-cased on create; on
  update `component_type`, `environment`, `health_status` are upper-cased when supplied as non-empty strings.
- Duplicate `(tenant_id, service_code)` → `409 "Observability service code already exists"`
  (`IntegrityError` on `uq_observability_service_tenant_code`, session rolled back).
- A `service_id` supplied on metric / error / alert creation must resolve inside the caller's tenant,
  otherwise `404 "Observability service not found"`.
- `service_code` cannot be changed after creation (`ObservabilityServiceUpdate` has no such field).
- `uptime_percent` must be within `0..100`; `latency_ms`, `duration_ms`, `retry_count` ≥ 0;
  `attempt_number` ≥ 1 (Pydantic `Field` constraints).
- Alert `PATCH` may change only `severity`, `status`, `acknowledged_at`, `resolved_at`,
  `assigned_to_reference`, `resolution_notes`, `notes`.
- A history row is written when a service is created, when a `PATCH` changes `health_status`, when
  an alert is created and when a `PATCH` changes alert `status`.

### 5.4 Rules the target requires but the code does not enforce (Planned)

- Alert status transitions (`OPEN → ACKNOWLEDGED → RESOLVED`, `OPEN → SUPPRESSED`) and
  auto-stamping `acknowledged_at` / `resolved_at` on transition.
- `last_healthy_at` / `last_failure_at` derived from health changes instead of client-supplied.
- Deduplication of errors by `fingerprint` with an occurrence counter.
- Retention windows for metrics and errors.

---

## 6. Architecture and flow

```text
Browser (#observability, #observability/<id>)
   │  axios client: Authorization: Bearer <jwt>, X-Tenant-ID: <tenant uuid>
   ▼
FastAPI app (backend/app/main.py)
   ├─ RequestContextMiddleware  → X-Request-ID in/out, access-log line   (core/middleware.py)
   ├─ security headers, CORS
   ├─ exception handlers        → {detail, error{code,message,request_id}} (core/exceptions.py)
   └─ /api/v1/observability/*   (api/v1/observability.py)
        ├─ get_tenant_context   → TenantContext(tenant, membership_role, user, membership)
        ├─ require_observability_admin (POST/PATCH only)
        └─ SQLAlchemy session   → observability_* tables  (+ observability_history on 4 events)

Live instrumentation (not routed through the module):
   /health, /api/v1/health, /api/v1/health/live, /api/v1/health/ready   (api/v1/health.py)
   /api/v1/settings/system-health → probe_database / probe_redis / probe_storage
   stderr ← JSON or text log lines with request_id, redacted secrets    (core/logging.py)

Not present: collector, exporter, tracer, worker, queue, scheduler, alert notifier.
```

---

## 7. Data model summary

Six tables, all with `id UUID PK`, `tenant_id UUID NOT NULL FK tenants.id ON DELETE CASCADE`
(indexed), `created_at` / `updated_at` (`TimestampMixin`). `observability_metrics`,
`observability_errors` and `observability_alerts` carry an optional `service_id FK
observability_services.id ON DELETE SET NULL`. One unique constraint:
`uq_observability_service_tenant_code (tenant_id, service_code)`. Full column tables in `DATABASE.md`.

---

## 8. API summary

Base `/api/v1/observability`. Reads (`GET`) need a valid tenant membership; writes (`POST`, `PATCH`)
need `membership_role ∈ {owner, admin, superuser}`.

| Resource | Routes |
|---|---|
| services | `GET /services`, `POST /services`, `GET /services/{service_id}`, `PATCH /services/{service_id}` |
| metrics | `GET /metrics`, `POST /metrics` |
| jobs | `GET /jobs`, `POST /jobs` |
| errors | `GET /errors`, `POST /errors` |
| alerts | `GET /alerts`, `POST /alerts`, `PATCH /alerts/{alert_id}` |
| history | `GET /history` (latest 500) |

No `DELETE` routes. Detail in `API.md`.

---

## 9. Frontend summary

- `#observability` → `ObservabilityDashboardPage` (wired): five `Statistic` cards (services, healthy,
  degraded, unhealthy, open alerts), search box, services table linking to details.
- `#observability/<id>` → `ObservabilityServiceDetailsPage` (wired): service descriptions, alerts
  table, errors table.
- `#settings/system-health` → `SystemHealthPage` (`PendingScreen` placeholder).
- Sidebar: Settings group entries "System Health" and "Observability".
- Client: `frontend/src/api/observability.ts` — list / get functions only. Detail in `FRONTEND.md`.

---

## 10. Platform-rule compliance

| Rule | How this batch meets it | Where it does not yet |
|---|---|---|
| 1 No MCA form logic in UI | Not applicable; no form definitions involved | — |
| 2 Configurable compliance rules | Not applicable | — |
| 3 Tenant isolation | Every query filters `tenant_id == context.tenant.id`; `service_id` references are validated inside the tenant; `tenant_id` indexed on all six tables | Platform-level telemetry (process health) is inherently shared; the module has no "platform tenant" concept |
| 4 Audit sensitive mutations | `observability_history` records service create / health change and alert create / status change | No history for metric, job, error creation or for non-status alert edits; no `SecurityAuditEvent` (PR-048) is written; no actor on history rows |
| 5 Human review of AI data | Not applicable | — |
| 6 Never overwrite filing evidence | Not applicable (no filing evidence here) | History rows are not DB-immutable |
| 7 Migrations | `0049_observability` creates all DDL | Model / migration index drift (five indexes only in the migration) |
| 8 Integration adapters | No external calls | Future exporters must go through `backend/app/integrations/*` (placeholders) |
| 9 Preserve versions / provenance | `version_reference`, `worker_reference`, `trace_reference` columns exist | No provenance of who posted a record (`created_by` absent) |
| 10 Maker-checker | Not applicable to telemetry | Alert resolution has no reviewer step |
| 11 Acceptance checklist | `ACCEPTANCE.md` present, not accepted | Runtime checks not executed in this review |

---

## 11. Non-functional requirements

- Reads must stay bounded: add pagination (`limit` / `offset` or cursor) to all five list endpoints
  (Planned; today only history is capped).
- Writes are single-row inserts inside one transaction with their history row (Built for service / alert).
- Log lines are one JSON object per line on stderr, UTC timestamps, request ID on every line, secrets
  redacted by key name (`password`, `secret`, `token`, `authorization`, `cookie`, `api_key`) (Built).
- Probes answer within `PROBE_TIMEOUT_SECONDS = 1.0` per dependency and never leak connection details (Built).
- Health endpoints are unauthenticated and static except readiness (`SELECT 1`) (Built).
- Telemetry tables should have a retention / archival policy before production volumes (Planned).

---

## 12. Risks and open questions

1. Who writes the data? Without a collector the dashboard shows only what an operator posts;
   stale `last_check_at` values could be mistaken for live status.
2. Vocabulary split (module `UNHEALTHY` vs probe `DOWN` vs mock `Down / Maintenance`).
3. `user_reference`, `request_reference`, `metadata_json` and `error_message` can carry PII or
   secrets; no redaction applies to stored telemetry (only to log lines).
4. Unbounded list endpoints on tables designed for high write rates.
5. Should observability be a platform (cross-tenant) concern for the operator role rather than a
   per-tenant store? The current design duplicates platform health per tenant.
6. Should alerts raise notifications (PR-015 / PR-037) and should job runs be fed by the eventual
   worker (`backend/app/workers/*`)?

---

## 13. Definition of done

- [x] Six models, migration, schemas and router exist and are registered (static check).
- [x] All queries tenant-scoped; mutations guarded by `require_observability_admin` (static check).
- [x] Dashboard and details pages wired to the API.
- [ ] Status / severity vocabularies enforced in schemas and `CheckConstraint`s.
- [ ] Pagination on all list endpoints.
- [ ] History rows for every create and every status-bearing update, with actor and `event_at`.
- [ ] Permission codes (`observability.read`, `observability.manage` — proposal) wired through PR-047 RBAC.
- [ ] `SystemHealthPage` wired to `GET /api/v1/settings/system-health`.
- [ ] Automatic population: unhandled errors → `observability_errors`; worker runs → `observability_job_runs`; probe results → `observability_services`.
- [ ] API, authorization, tenant-isolation and frontend tests; acceptance checklist signed.
