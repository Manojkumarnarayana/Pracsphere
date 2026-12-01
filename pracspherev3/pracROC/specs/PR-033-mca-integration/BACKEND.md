# PR-033-mca-integration — BACKEND.md

## 1. Purpose

Backend reference for the MCA integration layer: file layout, models, schemas, every router handler and helper, the rules actually enforced, authorization, history recording, error handling, and the service / adapter / worker pieces that remain planned. Static review of the working tree on 2026-10-03.

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                      # include_router(mca_integration_router, prefix=settings.api_prefix)
│   │   └── v1/
│   │       ├── mca_integration.py         # 432 lines: router, require_admin, get_job_or_404, 11 handlers
│   │       └── mca_intelligence.py        # separate read-only view over company/llp sync states (not this batch)
│   ├── models/
│   │   ├── __init__.py                    # exports McaConnection, McaSyncJob, McaSnapshot, McaSyncHistory
│   │   ├── mca_connection.py              # 42 lines
│   │   ├── mca_sync_job.py                # 50 lines
│   │   ├── mca_snapshot.py                # 45 lines
│   │   └── mca_sync_history.py            # 38 lines
│   ├── schemas/
│   │   └── mca_integration.py             # 122 lines: masking helpers + 10 Pydantic models
│   └── integrations/
│       └── mca/
│           ├── __init__.py                # empty
│           ├── client.py                  # "# MCA client"            (placeholder)
│           ├── company_master.py          # "# MCA company_master"    (placeholder)
│           ├── directors.py               # "# MCA directors"         (placeholder)
│           ├── public_documents.py        # "# MCA public_documents"  (placeholder)
│           ├── srn.py                     # "# MCA srn"               (placeholder)
│           └── adapters/__init__.py       # empty (+ .gitkeep)
├── migrations/versions/0033_mca_integration.py
└── tests/
    ├── test_mca_integration_models.py
    └── test_access_ai_review_and_secrets.py   # two MCA connection masking tests
```

There is no service module (`backend/app/services/` sub-packages are placeholders), no repository, no worker and no event emission for this batch.

---

## 3. Models

All four inherit `TimestampMixin, Base` from `backend/app/models/base.py` and use `UUID(as_uuid=True)` primary keys with `default=uuid.uuid4`.

- `McaConnection` (`mca_connections`): `tenant_id` FK CASCADE indexed; `provider_name`, `environment="PRODUCTION"`, `connection_type="MANUAL"`, `active=True`, `account_label`, `external_account_reference`, `configuration_reference`, `notes`.
- `McaSyncJob` (`mca_sync_jobs`): `tenant_id`; `connection_id` FK `mca_connections.id` SET NULL indexed; `entity_id` FK `entities.id` SET NULL indexed; `sync_type`, `source="MANUAL"`, `status="PENDING"`, `requested_at`, `started_at`, `completed_at`, `external_reference`, `error_code`, `error_message`, `notes`.
- `McaSnapshot` (`mca_snapshots`): `tenant_id`; `sync_job_id` FK `mca_sync_jobs.id` CASCADE indexed; `snapshot_type`, `external_reference`, `effective_at`, `summary_json`, `raw_payload_json`, `parsed_status="CAPTURED"`, `document_reference`, `notes`.
- `McaSyncHistory` (`mca_sync_history`): `tenant_id`; `sync_job_id` FK CASCADE indexed; `event_type`, `from_status`, `to_status`, `event_at`, `external_reference`, `notes`.

No SQLAlchemy `relationship()` is declared on any of them; the router queries children explicitly.

---

## 4. Schemas — `backend/app/schemas/mca_integration.py`

- `MASKED_REFERENCE = "********"` and `mask_reference(value)` → mask when truthy, else `None`.
- `McaConnectionCreate` / `McaConnectionUpdate` / `McaConnectionRead` — `Read` extends `Create`, adds `id`, `created_at`, `updated_at`, and a `@field_serializer("external_account_reference", "configuration_reference")` that applies `mask_reference`. The module comment states the intent: "Connection references point at credentials. They are write-only: responses say that a value is set, never what it is."
- `McaSyncJobCreate` / `McaSyncJobUpdate` / `McaSyncJobRead` — `Read` adds `id`, `started_at`, `completed_at`, `error_code`, `error_message`, `created_at`.
- `McaSnapshotCreate` / `McaSnapshotRead` — `Read` adds `id`, `sync_job_id`.
- `McaSyncHistoryCreate` / `McaSyncHistoryRead` — `Read` adds `id`, `sync_job_id`, `created_at`.

All `Read` models set `model_config = ConfigDict(from_attributes=True)`. Length limits mirror the columns; `provider_name` additionally has `min_length=2`. No `Literal`/`Enum` types and no validators beyond length.

---

## 5. Router — `backend/app/api/v1/mca_integration.py`

`router = APIRouter(tags=["mca-integration"])`. Dependencies on every handler: `db: Session = Depends(get_db)`, `context: TenantContext = Depends(get_tenant_context)`.

### Helpers

| Function | Behaviour |
| --- | --- |
| `require_admin(context)` | Raises 403 "MCA integration administration permission required" unless `context.membership_role in {"owner", "admin", "superuser"}` |
| `get_job_or_404(db, tenant_id, job_id)` | `select(McaSyncJob)` by `id` and `tenant_id`; 404 "MCA sync job not found" |

### Handlers (router order)

| Handler | Route | What it does |
| --- | --- | --- |
| `list_connections` | `GET /mca/connections` | Tenant filter, optional `active`, order by `provider_name` |
| `create_connection` | `POST /mca/connections` | `require_admin`; builds `McaConnection` with `environment.upper()`, `connection_type.upper()`; commit, refresh, return |
| `update_connection` | `PATCH /mca/connections/{connection_id}` | `require_admin`; load by id + tenant (404); `model_dump(exclude_unset=True)`; delete keys equal to `MASKED_REFERENCE`; delete `active` when `None`; upper-case non-empty `environment` / `connection_type`; `setattr` loop; commit |
| `list_sync_jobs` | `GET /mca/sync-jobs` | Tenant filter; optional `entity_id`, `sync_type.upper()`, `status.upper()` (parameter `sync_status`, alias `status`); order `created_at DESC` |
| `create_sync_job` | `POST /mca/sync-jobs` | `require_admin`; verify `connection_id` in tenant (400 "Invalid MCA connection"); verify `entity_id` in tenant (400 "Invalid entity"); insert job with upper-cased `sync_type`, `source`, `status`; `flush`; insert `McaSyncHistory(event_type="SYNC_JOB_CREATED", to_status=row.status, external_reference=row.external_reference)`; commit |
| `get_sync_job` | `GET /mca/sync-jobs/{job_id}` | `get_job_or_404` |
| `update_sync_job` | `PATCH /mca/sync-jobs/{job_id}` | `require_admin`; `get_job_or_404`; remember `previous_status`; apply `exclude_unset` fields with `status.upper()`; if status changed insert `McaSyncHistory(event_type="SYNC_STATUS_CHANGED", from_status, to_status, external_reference)`; commit |
| `list_snapshots` | `GET /mca/sync-jobs/{job_id}/snapshots` | `get_job_or_404`; select by tenant + job; `created_at DESC` |
| `create_snapshot` | `POST /mca/sync-jobs/{job_id}/snapshots` | `require_admin`; `get_job_or_404`; insert with `snapshot_type.upper()`, `parsed_status.upper()`, `tenant_id` from context, `sync_job_id` from path |
| `list_sync_history` | `GET /mca/sync-jobs/{job_id}/history` | `get_job_or_404`; select by tenant + job; `created_at DESC` |
| `create_sync_history` | `POST /mca/sync-jobs/{job_id}/history` | `require_admin`; `get_job_or_404`; insert with upper-cased `event_type`, `from_status`, `to_status` |

Every mutation ends with `db.commit()` then `db.refresh(row)`; there is no explicit rollback (the session dependency in `backend/app/api/deps.py:get_db` closes the session).

---

## 6. Validation and business rules actually enforced

1. Tenant scoping on every select and insert (`context.tenant.id`).
2. Cross-tenant reference check for `connection_id` and `entity_id` on job creation only (not on job update — the update schema has no such fields, so this is sufficient).
3. Upper-casing of vocabulary columns.
4. Mask-echo protection and `active: null` protection on connection update.
5. Automatic history rows on job create and on status change.
6. Pydantic length limits; `provider_name` ≥ 2 characters.

Not enforced: vocabulary membership, status transitions, required `completed_at` on terminal states, uniqueness of connections, that a `connection_type=API` connection has a `configuration_reference`, that `effective_at` is not in the future.

---

## 7. Authorization as built

- Reads (`list_*`, `get_sync_job`): any authenticated member of the tenant (or superuser).
- Writes (`create_connection`, `update_connection`, `create_sync_job`, `update_sync_job`, `create_snapshot`, `create_sync_history`): `require_admin`.
- `backend/app/core/permissions.py:require_permission` (PR-004) and `backend/app/core/rbac.py` (PR-047) are **not** used by this router, and no MCA permission code is seeded.

---

## 8. History and audit recording as built

- `mca_sync_history` is written by the router in two places (`create_sync_job`, `update_sync_job`) and by administrators through `POST …/history`.
- Automatic rows set `tenant_id`, `sync_job_id`, `event_type`, `from_status` (update only), `to_status`, `external_reference`. They do **not** set `event_at` (null) or any actor; `context.user` is available on `TenantContext` but unused.
- Connections and snapshots produce no history or audit record. There is no central audit log (`backend/app/audit/*` are placeholders).

---

## 9. Error handling

`HTTPException` with 400 / 403 / 404 as listed in section 5; schema failures surface as 422 from FastAPI. All are rendered by `backend/app/core/exceptions.py` as `{"detail": …, "error": {"code", "message", "request_id"}}`. Database errors are not caught in the router and become 500 `internal_error` through `unhandled_exception_handler`.

---

## 10. Target state — not yet built (all `Planned`)

| Item | Proposed location | Notes |
| --- | --- | --- |
| Adapter protocol `McaAdapter` with `get_company_master(cin)`, `get_director_master(din)`, `get_din_status(din)`, `get_kyc_status(din, fy)`, `get_charge_data(cin)`, `get_srn_status(srn)`, `get_filing_status(cin, fy)`, `get_public_documents(cin)` returning typed DTOs | `backend/app/integrations/mca/client.py` (interface) + `adapters/manual_import.py`, `adapters/mca_v3.py` | Each result carries `source`, `fetched_at`, `raw_payload` for snapshot provenance |
| Adapter registry resolving a `McaConnection` (`provider_name`, `connection_type`, `configuration_reference`) to an adapter instance | `backend/app/integrations/mca/adapters/__init__.py` | Secrets fetched from the configured store at call time, never persisted |
| `McaSyncService` with `create_job`, `transition(job, to_status, actor)`, `record_snapshot`, `run(job)` enforcing the state machine and vocabularies | `backend/app/services/mca_integration/` | Router becomes thin |
| Worker that executes `PENDING` jobs and writes snapshots | `backend/app/workers/` | Requires a queue; Redis is configured but `core/redis.py` is a placeholder |
| Snapshot review: `parsed_status` → `REVIEW_REQUIRED` → `APPLIED` / `REJECTED` with reviewer and timestamp, invoked by PR-007 / PR-009 / PR-022 / PR-034 | service + new columns (`reviewed_by`, `reviewed_at`) | Platform rules 5 and 10 |
| `actor_user_id` on history; audit events for connection changes | migration + router | Platform rule 4 |
| Permission codes `mca_integration.read` / `mca_integration.manage` through PR-047 RBAC | `backend/scripts/seed_permissions.py`, router | Replace local `require_admin` |
| Pagination (`limit`, `offset`) on list routes | router | Per `docs/api/pagination.md` |
