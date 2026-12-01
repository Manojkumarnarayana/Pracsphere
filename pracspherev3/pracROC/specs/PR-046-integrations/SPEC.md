# PR-046-integrations — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-046 |
| Name | Integrations |
| Product | PracROC |
| Status | Partial — connection register built; adapters, vocabularies, state machines, secret handling and UI actions planned |
| Priority | Medium (enterprise extra; after the first usable milestone) |
| Type | Feature batch (backend + migration + frontend) |
| Dependencies | PR-001, PR-002, PR-003, PR-045 (previous revision); consumed by PR-047, PR-048, PR-049, PR-053 |

---

## 2. Purpose

Give every tenant a single, auditable register of its external connections so that MCA data pulls, e-mail / SMS / WhatsApp delivery, Tally and accounting imports, cloud-drive document sync, outbound webhooks and generic API clients are configured once, referenced by stable codes, monitored for health and traced through run and history records. The register must never hold the secret itself; it points at a credential held elsewhere.

---

## 3. Objectives

1. Record each integration connection per tenant with a unique `integration_code`, provider, type and health status.
2. Store credential, OAuth and webhook material only as opaque references and never return a stored reference verbatim.
3. Record synchronisation runs with timing, counters, error and request / response references.
4. Record a history of connection events (creation, status change, run creation, manual notes).
5. Expose a tenant-scoped REST API with administrator-only mutations.
6. Provide a dashboard (health summary + connection list) and a details screen (connection, runs, history).
7. Target: define one adapter interface and implement provider adapters behind it, executed by workers, with retries and schedules.

---

## 4. Scope

### In

- Tables `integration_connections`, `integration_runs`, `integration_history` (migration `0046_integrations`).
- Router `backend/app/api/v1/integrations.py` (9 routes) and schemas `backend/app/schemas/integrations.py`.
- Reference masking in responses and mask-echo protection on update.
- Frontend `#integrations`, `#integrations/<id>`, `#integrations/tally`; sidebar group `integrations`.
- Tests listed in TESTING.md.

### Out

- Live provider calls, OAuth flows, inbound webhook receivers, signature verification.
- MCA-specific connection profiles and sync jobs (PR-033), message records (PR-037), automation triggers (PR-045), RBAC permission codes (PR-047), central audit log (PR-048).

---

## 5. Domain model and business rules

### 5.1 Concepts

- **IntegrationConnection** — one configured link between a tenant and a provider. Identity is `(tenant_id, integration_code)` (unique constraint `uq_integration_connection_tenant_code`). `integration_code`, `integration_type` and `status` are stored upper-cased by the router.
- **IntegrationRun** — one unit of work recorded against a connection (`run_type` default `SYNC`, optional `direction`), with status, timing, counters, references and error fields.
- **IntegrationHistory** — an append-only event row against a connection.

### 5.2 Vocabularies

Values actually produced or defaulted by the code:

| Field | Defaults / values written by code | Enforced? |
| --- | --- | --- |
| `integration_connections.status` | default `DRAFT` (model and migration) | No — any string, upper-cased |
| `integration_connections.enabled` | default `false` | Boolean |
| `integration_runs.run_type` | default `SYNC` | No — any string, upper-cased |
| `integration_runs.status` | default `PENDING` | No — any string, upper-cased |
| `integration_history.event_type` | `INTEGRATION_CREATED`, `INTEGRATION_STATUS_CHANGED`, `INTEGRATION_RUN_CREATED` (automatic); any upper-cased string via `POST .../history` | No |
| `integration_history.related_reference_type` | `RUN` (automatic on run creation) | No |

Target vocabularies carried over from the original stub (to be enforced as `Planned` constants or `Enum` columns):

```text
integration_type : API, WEBHOOK, OAUTH, EMAIL, CALENDAR, STORAGE, ACCOUNTING, COMMUNICATION, GOVERNMENT, OTHER
connection status: DRAFT, CONNECTED, DEGRADED, ERROR, DISCONNECTED, DISABLED
run status       : PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, CANCELLED
```

The frontend already colours `CONNECTED` (green), `DEGRADED` (gold), `ERROR` (red), `SUCCEEDED` (green) and `FAILED` (red); other values render as default tags.

### 5.3 Rules enforced as built

1. Every row carries the caller's `tenant_id`; every query filters on it.
2. A connection code is unique per tenant; a duplicate `POST` yields `409 "Integration code already exists"`.
3. Mutations require `membership_role` in `{owner, admin, superuser}` (`require_admin`).
4. `credential_reference`, `oauth_connection_reference`, `webhook_reference` are serialised as `********` when set and `null` when unset; a `PATCH` carrying `********` for any of them leaves the stored value unchanged.
5. A connection status change via `PATCH` appends an `INTEGRATION_STATUS_CHANGED` history row with `from_status` / `to_status`.
6. Creating a run appends an `INTEGRATION_RUN_CREATED` history row referencing the run id.
7. Run counters (`records_processed`, `records_succeeded`, `records_failed`) must be `>= 0` (Pydantic `ge=0`).

### 5.4 Target lifecycle (not enforced)

```text
Connection: DRAFT → CONNECTED ↔ DEGRADED → ERROR → DISCONNECTED
            any   → DISABLED (enabled=false)   DISABLED → DRAFT/CONNECTED on re-enable
Run:        PENDING → RUNNING → SUCCEEDED | PARTIAL | FAILED
            PENDING | RUNNING → CANCELLED
```

Transitions, the coupling between `status = DISABLED` and `enabled = false`, and the rule that a run may only be created against an `enabled` connection are `Planned`.

---

## 6. Architecture and flow

```text
Browser (#integrations, #integrations/<id>)
   │  frontend/src/api/integrations.ts  (axios: Authorization, X-Tenant-ID)
   ▼
FastAPI  /api/v1/integrations*  (backend/app/api/v1/integrations.py)
   │  get_current_user → get_tenant_context → require_admin (mutations)
   ▼
SQLAlchemy models  integration_connections ─1:n─ integration_runs
                                          └─1:n─ integration_history
   ▼
PostgreSQL (migration 0046_integrations)

Planned:  workers → adapter interface → backend/app/integrations/<provider>/ → external API
          secret store resolves *_reference → credential (never persisted here)
          central audit log receives every mutation with actor
```

As built the flow stops at the database: nothing reads the register to perform work.

---

## 7. Data model summary

| Table | Purpose | Key columns |
| --- | --- | --- |
| `integration_connections` | connection register | `tenant_id`, `integration_code`, `integration_type`, `provider_name`, `*_reference` ×3, `status`, `enabled`, `last_sync_at`, `next_sync_at` |
| `integration_runs` | run records | `tenant_id`, `integration_id`, `run_type`, `direction`, `status`, `records_*`, `error_code` |
| `integration_history` | event trail | `tenant_id`, `integration_id`, `event_type`, `from_status`, `to_status`, `related_reference_*` |

All three have UUID primary keys, `tenant_id → tenants.id ON DELETE CASCADE`, `created_at` / `updated_at`. Full column tables are in DATABASE.md.

---

## 8. API summary

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/integrations` | list connections (filters `q`, `integration_type`, `provider_name`, `status`, `enabled`) |
| POST | `/api/v1/integrations` | create connection (admin) |
| GET | `/api/v1/integrations/runs` | newest runs across the tenant (`status`, `limit` 1–500, default 100) |
| GET | `/api/v1/integrations/{integration_id}` | read connection |
| PATCH | `/api/v1/integrations/{integration_id}` | update connection (admin) |
| GET | `/api/v1/integrations/{integration_id}/runs` | list runs of a connection |
| POST | `/api/v1/integrations/{integration_id}/runs` | record a run (admin) |
| GET | `/api/v1/integrations/{integration_id}/history` | list history |
| POST | `/api/v1/integrations/{integration_id}/history` | append history (admin) |

---

## 9. Frontend summary

| Hash | Component | State |
| --- | --- | --- |
| `#integrations` | `IntegrationsDashboardPage` | wired, read-only (4 `Statistic` cards, search, table) |
| `#integrations/<uuid>` | `IntegrationDetailsPage` | wired, read-only (connection details, runs table, history table) |
| `#integrations/tally` | `TallyIntegrationPage` | `PendingScreen` |

Sidebar group **Integrations** (`Plug` icon) lists Integrations Dashboard, MCA Integration (`#mca-integration`, PR-033) and Tally Integration.

---

## 10. Platform-rule compliance

| Rule | As built | Gap |
| --- | --- | --- |
| 3 Tenant isolation | every select / insert scoped by `context.tenant.id`; child lookups verify the parent connection belongs to the tenant | none for the API; FK `tenant_id` on child tables is not checked for consistency with the parent's `tenant_id` at the database level |
| 4 Audit sensitive mutations | module-local `integration_history` on create, status change, run creation | no actor, no history for `enabled` toggles, reference rotation, config edits, manual history edits; no central audit log |
| 7 Migrations | `0046_integrations` creates all three tables | none |
| 8 Integration adapters, never portal HTML | register is provider-neutral; no HTML coupling exists | adapters not implemented |
| 9 Source provenance | runs carry `request_reference`, `response_reference`, `external_reference` | nothing populates them automatically |
| 10 Maker-checker | — | not applicable yet; enabling a production connection should require a second administrator (`Planned`) |
| 1, 2, 5, 6 | not applicable to this batch (no form logic, due dates, AI output or filing evidence) | — |

---

## 11. Non-functional requirements

- Responses must never contain a stored reference verbatim (built for the three reference columns; `Planned` for JSON / notes columns via content scanning or a dedicated secret store).
- List endpoints must be bounded (`Planned`: `limit` / `offset` on all three list routes; built only on `GET /integrations/runs`).
- Indexes on `tenant_id`, `status`, `enabled`, `integration_id` exist for the expected filters.
- Timestamps are `timestamptz`; the `TimestampMixin` default is `datetime.utcnow` (naive) while the migration default is `now()`.

---

## 12. Risks and open questions

1. Operators may paste a raw API key into `credential_reference` or `config_json`; without a secret store the register becomes a secret store by accident.
2. Free-text statuses will diverge across tenants and break dashboard counts that match exact strings.
3. Without an actor on history rows, a disputed reference rotation cannot be attributed.
4. Where should the adapter interface live — `backend/app/integrations/base.py` (proposal) — and should PR-033's MCA tables be folded into this register or remain separate?
5. Should `GET /integrations/runs` be exposed in the UI as the "recent integration activity" feed the mock screen asks for?

---

## 13. Definition of done

- [ ] Vocabularies enforced for `integration_type`, connection status, run status, `run_type`, `direction` and automatic `event_type` values.
- [ ] Connection and run state machines enforced; `DISABLED` ↔ `enabled=false` kept consistent.
- [ ] Reference columns validated as references (scheme allow-list such as `vault://`, `env://`, `kms://`) and resolved through a secret-store adapter; JSON / notes columns scanned or masked.
- [ ] Every mutation writes a history row with actor and reaches the central audit log.
- [ ] Adapter interface plus at least one provider adapter executed by a worker and recording runs.
- [ ] Pagination on all list routes.
- [ ] Dashboard actions (Add Integration, Configure, Test Connection, Sync Now, View Logs), filters and loading / empty / error states; Tally screen wired.
- [ ] API, tenant-isolation, authorization and frontend tests present and passing in CI (not executed in this review).
- [ ] ACCEPTANCE.md signed off.
