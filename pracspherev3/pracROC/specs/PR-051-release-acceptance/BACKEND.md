# PR-051-release-acceptance — BACKEND.md

## 1. Purpose

Describe the backend of the Release Acceptance module as it exists on 2026-10-03: file layout,
models, schemas, every router function, the rules actually enforced, authorization, history
recording, error handling, and the service-layer items that remain Planned. Static review only.

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                      # line 60 import, line 142 include_router(prefix=/api/v1)
│   │   └── v1/release_acceptance.py       # 406 lines, 11 routes, 2 helpers
│   ├── models/
│   │   ├── __init__.py                    # lines 305–309 import the five models
│   │   ├── release_acceptance.py          # ReleaseAcceptance
│   │   ├── release_acceptance_criterion.py
│   │   ├── release_acceptance_decision.py
│   │   ├── release_acceptance_evidence.py
│   │   └── release_acceptance_history.py
│   └── schemas/release_acceptance.py      # 130 lines, 10 Pydantic classes
├── migrations/versions/0051_release_acceptance.py
└── tests/
    ├── test_release_acceptance_models.py
    └── test_release_acceptance_tenant_isolation.py
```

There is no `services/release_acceptance*.py`, no repository, no worker and no audit hook. The
generator record is `scripts/P051.ps1`; the working tree is authoritative.

---

## 3. Models

All inherit `TimestampMixin, Base` from `backend/app/models/base.py` (metadata naming convention
`ix_%(column_0_label)s`, `uq_%(table_name)s_%(column_0_name)s`, …). None declares a
`relationship()`; `__table_args__` is used only on `ReleaseAcceptance` for the named unique
constraint. Columns are listed in `DATABASE.md`.

| Class | Table | Notable declarations |
|---|---|---|
| `ReleaseAcceptance` | `release_acceptances` | `UniqueConstraint("tenant_id","acceptance_code", name="uq_release_acceptance_tenant_code")`; `status` default `"DRAFT"`; `acceptance_score Numeric(8,4)` |
| `ReleaseAcceptanceCriterion` | `release_acceptance_criteria` | `status` default `"NOT_TESTED"`, `required` default `"YES"` |
| `ReleaseAcceptanceDecision` | `release_acceptance_decisions` | `decision_status` default `"PENDING"` |
| `ReleaseAcceptanceEvidence` | `release_acceptance_evidence` | `metadata_json Text` |
| `ReleaseAcceptanceHistory` | `release_acceptance_history` | no `acceptance_id`; `subject_reference` text |

---

## 4. Schemas (`backend/app/schemas/release_acceptance.py`)

| Class | Role | Constraints |
|---|---|---|
| `ReleaseAcceptanceCreate` | POST body | `acceptance_code` 2–100, `release_reference` 1–160, `environment` 1–80, `status` default `DRAFT`, `acceptance_score` `ge=0 le=100`, references ≤180 |
| `ReleaseAcceptanceUpdate` | PATCH body | all optional; excludes `acceptance_code`, `release_reference`, `environment` |
| `ReleaseAcceptanceRead` | response | `ReleaseAcceptanceCreate` + `id`; `from_attributes=True` |
| `ReleaseAcceptanceCriterionCreate` / `Read` | criteria | `criterion_code` 1–120, `criterion_name` 2–300, `category` ≤80, `status` default `NOT_TESTED`, `required` default `YES`; Read adds `id`, `acceptance_id` |
| `ReleaseAcceptanceDecisionCreate` / `Read` | decisions | `decision_type` ≤80, `decision_status` default `PENDING`; Read adds `id`, `acceptance_id` |
| `ReleaseAcceptanceEvidenceCreate` / `Read` | evidence | `evidence_type` ≤80, `evidence_name` 2–280, `reference` ≤300; Read adds `id`, `acceptance_id` |
| `ReleaseAcceptanceHistoryRead` | history response | all ledger columns except `tenant_id`, timestamps |

Read models inherit from Create models, so the responses expose every stored field including
`notes`. `tenant_id`, `created_at`, `updated_at` are never serialised.

---

## 5. Router functions (`backend/app/api/v1/release_acceptance.py`)

| Function | Route | What it does |
|---|---|---|
| `require_admin(context)` | helper | raises 403 unless `context.membership_role in {"owner","admin","superuser"}` |
| `get_acceptance_or_404(db, tenant_id, acceptance_id)` | helper | `select(ReleaseAcceptance).where(id == …, tenant_id == …)`; 404 `Release acceptance not found` |
| `list_acceptances` | `GET /release-acceptance` | tenant filter; optional `q` (`ILIKE` over `acceptance_code`, `release_reference`, `summary`), `environment` and `status` (`alias="status"`, compared upper-cased); `order_by(created_at.desc())` |
| `create_acceptance` | `POST /release-acceptance` | `require_admin`; builds row with `acceptance_code.upper()`, `environment.upper()`, `status.upper()`; `flush()` inside `try/except IntegrityError` → `rollback()` + 409; adds history `ACCEPTANCE_CREATED`; `commit()`, `refresh()`; 201 |
| `list_history` | `GET /release-acceptance/history` | tenant filter; `order_by(created_at.desc()).limit(500)`; declared before the `{acceptance_id}` routes (comment `# Registered before /{acceptance_id} so "history" is not parsed as an id.`; see `API.md` §6) |
| `get_acceptance` | `GET /release-acceptance/{acceptance_id}` | returns `get_acceptance_or_404` |
| `update_acceptance` | `PATCH /release-acceptance/{acceptance_id}` | `require_admin`; `payload.model_dump(exclude_unset=True)`; upper-cases `status` when truthy; `setattr` loop; history `ACCEPTANCE_STATUS_CHANGED` only if status changed; commit |
| `list_criteria` | `GET …/{id}/criteria` | parent 404 check; tenant + `acceptance_id` filter; `order_by(category, criterion_name)` |
| `create_criterion` | `POST …/{id}/criteria` | `require_admin`; parent check; upper-cases `criterion_code`, `category`, `status`, `required`; commit; 201 |
| `list_decisions` | `GET …/{id}/decisions` | parent check; `order_by(created_at.desc())` |
| `create_decision` | `POST …/{id}/decisions` | `require_admin`; parent check; upper-cases `decision_type`, `decision_status`; commit; 201 |
| `list_evidence` | `GET …/{id}/evidence` | parent check; `order_by(created_at.desc())` |
| `create_evidence` | `POST …/{id}/evidence` | `require_admin`; parent check; upper-cases `evidence_type`; commit; 201 |

Dependencies on every handler: `db: Session = Depends(get_db)` (`backend/app/api/deps.py`),
`context: TenantContext = Depends(get_tenant_context)` (`backend/app/core/tenancy.py`).

---

## 6. Validation and business rules enforced

- Pydantic field lengths / ranges (§4); `acceptance_score` 0–100.
- Upper-casing of codes and categorical strings before persistence and in filters.
- Per-tenant uniqueness of `acceptance_code` via the database constraint, surfaced as 409.
- Parent must exist in the caller's tenant before any child read or write.
- Status change detection for history.

Not enforced: status transition rules; relation between criteria outcomes, decisions and
`ACCEPTED`; `uat_end_date >= uat_start_date`; `decided_at` present when `decision_status` is
`APPROVED` / `REJECTED`; distinct approver; JSON validity of `metadata_json`; uniqueness of
`criterion_code` within an acceptance.

---

## 7. Authorization as built

Membership-role check only. Reads: any active member of the tenant (or superuser). Writes
(`create_acceptance`, `update_acceptance`, `create_criterion`, `create_decision`, `create_evidence`):
`owner`, `admin` or `superuser`. `backend/app/core/rbac.py` (`effective_permission_codes`,
`require_permission_code`) and `backend/app/core/permissions.py` are not imported; no
`release_acceptance.*` permission codes exist in `backend/scripts/seed_permissions.py`.
`backend/tests/test_privileged_route_guards.py` only asserts that a guard marker string is present
in the file.

---

## 8. History and audit recording as built

| Event | Written by | Fields set |
|---|---|---|
| `ACCEPTANCE_CREATED` | `create_acceptance` | `tenant_id`, `event_type`, `subject_type="ACCEPTANCE"`, `subject_reference=str(row.id)`, `to_status` |
| `ACCEPTANCE_STATUS_CHANGED` | `update_acceptance` | as above plus `from_status`; only when status differs |

`actor_reference`, `event_at`, `details_json`, `notes` are never populated. Non-status PATCH edits,
criteria, decisions and evidence leave no trace. No `SecurityAuditEvent` (PR-048) or central audit
record is written; `backend/app/audit/*` are placeholders.

---

## 9. Error handling

All failures are `HTTPException`s rendered by `backend/app/core/exceptions.py` with `detail` and
`error{code,message,request_id}`. `create_acceptance` is the only handler with explicit exception
handling (IntegrityError → 409). Other database errors propagate to the generic 500 handler, which
logs server-side and returns a fixed body. `get_db` manages the session lifecycle; handlers call
`commit()` explicitly.

---

## 10. Target-state items (Planned)

| Item | Proposal |
|---|---|
| Service layer | `backend/app/services/release_acceptance_service.py` owning create / transition / add-child with the lifecycle guards in `SPEC.md` §5.4; router becomes thin |
| Transition endpoint | `POST /release-acceptance/{id}/transition` computing `acceptance_score`, setting `accepted_at` / `released_at`, refusing invalid transitions with 409 |
| Actor provenance | set `owner_reference` on create and `actor_reference` on history from `context.user`; add `*_user_id` FK columns |
| Child updates | PATCH criteria / decisions with history; evidence remains append-only (supersede with a new row linking the old `id`) |
| History | add `acceptance_id` FK + index; per-record `/release-acceptance/{acceptance_id}/history` endpoint |
| Permissions | seed `release_acceptance.read`, `release_acceptance.manage`, `release_acceptance.approve`; guard with `require_permission_code` |
| Audit | emit `SecurityAuditEvent` on create / transition / decision |
| Evidence linkage | optional FKs to `production_readiness_evidence.id` and `documents`; checksum verification |
| Pagination | `limit` / `offset` on list routes consistent with `docs/api/pagination.md` |
