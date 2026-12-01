# PR-036-schemes — BACKEND.md

## 1. Purpose

Backend reference for the schemes module: file layout, models, schemas, every router handler and helper,
the rules the code enforces, authorization, history recording, error handling, and the target-state pieces
that are not built. Read from the working tree on 2026-10-03; nothing executed.

---

## 2. Module Layout

```text
backend/
  app/
    api/
      router.py                      # line 44 import, line 126 include_router(prefix=/api/v1)
      v1/schemes.py                  # 537 lines: 3 helpers + 13 handlers
    models/
      scheme.py                      # Scheme            -> schemes
      scheme_entity.py               # SchemeEntity      -> scheme_entities
      scheme_milestone.py            # SchemeMilestone   -> scheme_milestones
      scheme_history.py              # SchemeHistory     -> scheme_history
      __init__.py                    # lines 216-219 export the four models
    schemas/schemes.py               # 11 Pydantic models
  migrations/versions/
      0036_schemes.py                # four tables, eleven indexes
      0052_documents_slice.py        # + six relief columns on schemes (lines 90-95)
  tests/
      test_scheme_models.py          # 4 model tests
      test_documents_slice_listings.py  # 1 test for list_all_scheme_entities
```

There is no `backend/app/services/schemes*.py`, no repository, no event, no worker and no audit hook. The
placeholder packages `backend/app/audit/`, `backend/app/compliance/`, `backend/app/workflows/` (1–2 line
files) are not used by this module.

---

## 3. Models

All four inherit `TimestampMixin, Base` from `backend/app/models/base.py` and use `UUID(as_uuid=True)`
primary keys with `default=uuid.uuid4`. Columns are listed in DATABASE.md. Points worth noting:

- `Scheme` has no relationships declared (`relationship()` is not used); children are fetched by explicit
  selects on `scheme_id`.
- `Scheme.potential_saving_amount` is `Numeric(14, 2)` mapped to `Decimal`.
- `SchemeHistory.event_at` is the business timestamp; system-written rows leave it `None`.
- No model defines `__table_args__`, so there are no unique or check constraints.

---

## 4. Schemas — `backend/app/schemas/schemes.py`

| Schema | Role | Notable rules |
| --- | --- | --- |
| `SchemeCreate` | `POST /schemes` body | `scheme_type` 2–80, `title` 2–320, `potential_saving_amount ge=0`, defaults `stage="DRAFTING"`, `status="DRAFT"` |
| `SchemeUpdate` | `PATCH /schemes/{id}` body | all optional; excludes `scheme_type`, `title`, `primary_entity_id` |
| `SchemeRead` | response | `SchemeCreate` + `id`, `from_attributes=True`; no `tenant_id`, `created_at`, `updated_at` |
| `SchemeEntityCreate` | `POST …/entities` body | `entity_role` 2–80; `model_validator` requires `entity_id` or `external_entity_name` |
| `SchemeEntityUpdate` | `PATCH /scheme-entities/{id}` | all optional; excludes `entity_id` |
| `SchemeEntityRead` | response | + `id`, `scheme_id` |
| `SchemeMilestoneCreate` | `POST …/milestones` body | `code` 2–100, `title` 2–260, `sort_order=0`, `required=True`, `completed=False`, `status="PENDING"` |
| `SchemeMilestoneUpdate` | `PATCH /scheme-milestones/{id}` | `stage`, dates, `completed`, `status`, references, `notes` only |
| `SchemeMilestoneRead` | response | + `id`, `scheme_id` |
| `SchemeHistoryCreate` | `POST …/history` body | `event_type` ≤ 80 (no min length) |
| `SchemeHistoryRead` | response | + `id`, `scheme_id` |

Because `*Read` extends `*Create`, the response echoes exactly the writable fields; the `model_validator` on
`SchemeEntityCreate` also runs when a `SchemeEntityRead` is built from a row (a row with neither `entity_id`
nor `external_entity_name` — only possible outside the API — would fail serialisation).

---

## 5. Router — `backend/app/api/v1/schemes.py`

`router = APIRouter(tags=["schemes"])`; every handler depends on `get_db` and `get_tenant_context`.

### 5.1 Helpers

| Function | Behaviour |
| --- | --- |
| `require_admin(context)` | raises 403 `Scheme administration permission required` unless `context.membership_role in {"owner", "admin", "superuser"}` |
| `get_scheme_or_404(db, tenant_id, scheme_id)` | `select(Scheme)` by id **and** `tenant_id`; 404 `Scheme not found` |
| `validate_entity(db, tenant_id, entity_id)` | `select(Entity)` by id and `tenant_id`; 400 `Invalid entity` |

### 5.2 Handlers (router order)

| Handler | Route | What it does |
| --- | --- | --- |
| `list_schemes` | `GET /schemes` | tenant filter; optional `ILIKE` across five text columns; `scheme_type` / `stage` / `status` upper-cased equality; `primary_entity_id` equality; `ORDER BY created_at DESC`; no limit |
| `create_scheme` | `POST /schemes` | `require_admin`; `validate_entity` when `primary_entity_id` given; builds `Scheme` with `scheme_type`, `authority`, `stage`, `status` upper-cased; `flush()`; adds `SchemeHistory(SCHEME_CREATED, to_status)`; `commit()`; `refresh()`; 201 |
| `get_scheme` | `GET /schemes/{scheme_id}` | `get_scheme_or_404` |
| `update_scheme` | `PATCH /schemes/{scheme_id}` | `require_admin`; `get_scheme_or_404`; `model_dump(exclude_unset=True)`; upper-cases `authority`, `stage`, `status`; `setattr` loop; if `status` changed adds `SchemeHistory(STATUS_CHANGED, from, to)`; commit |
| `list_scheme_entities` | `GET /schemes/{scheme_id}/entities` | `get_scheme_or_404`; select by tenant + scheme; `ORDER BY created_at` |
| `create_scheme_entity` | `POST /schemes/{scheme_id}/entities` | `require_admin`; `get_scheme_or_404`; `validate_entity` when `entity_id` given; upper-cases `entity_role`, `status`; commit; 201 |
| `list_all_scheme_entities` | `GET /scheme-entities` | tenant filter; optional `scheme_id`, `entity_id`, upper-cased `entity_role`; `ORDER BY created_at`; docstring: "Tenant-wide list of entities linked to schemes (participants and eligible entities)" |
| `update_scheme_entity` | `PATCH /scheme-entities/{scheme_entity_id}` | `require_admin`; select by id + tenant (404 `Scheme entity not found`); upper-cases `entity_role`, `status`; `setattr` loop; commit |
| `list_scheme_milestones` | `GET /schemes/{scheme_id}/milestones` | `get_scheme_or_404`; `ORDER BY sort_order, created_at` |
| `create_scheme_milestone` | `POST /schemes/{scheme_id}/milestones` | `require_admin`; `get_scheme_or_404`; upper-cases `code`, `stage`, `status`; commit; 201 |
| `update_scheme_milestone` | `PATCH /scheme-milestones/{milestone_id}` | `require_admin`; select by id + tenant (404 `Scheme milestone not found`); upper-cases `stage`, `status`; `setattr` loop; commit |
| `list_scheme_history` | `GET /schemes/{scheme_id}/history` | `get_scheme_or_404`; `ORDER BY created_at DESC` |
| `create_scheme_history` | `POST /schemes/{scheme_id}/history` | `require_admin`; `get_scheme_or_404`; upper-cases `event_type`, `from_status`, `to_status`; commit; 201 |

---

## 6. Validation and Business Rules Enforced

1. Tenant scoping on every read and write (section 5).
2. Entity references must exist in the tenant (`validate_entity`), for the primary entity and each linked
   entity.
3. Case normalisation of classifiers on write and of filter values on read, so `?status=draft` matches
   `DRAFT`.
4. Field presence / length constraints from the schemas (section 4); `entity_id` or `external_entity_name`
   required on a scheme entity; `potential_saving_amount ≥ 0`.
5. Immutability of `scheme_type`, `title`, `primary_entity_id`, `entity_id`, milestone `code` / `title` /
   `sort_order` / `required` after creation (by omission from the update schemas).
6. Automatic history on create and on `status` change.

Not enforced: classifier vocabularies, date ordering, duplicate entity links or milestone codes, stage →
status consistency, `completed` ↔ `completed_date` ↔ `status`, relief fields only on relief types,
restructuring fields only on restructuring types. The update schemas also accept an explicit `null` for the
`NOT NULL` fields `stage` / `status` (schemes), `entity_role` / `status` (scheme entities) and `status` /
`completed` (milestones); the `setattr` loop writes the `null` to the column, which would surface as a
database error (500) on commit rather than a 422 (static reading; not executed).

---

## 7. Authorization as Built

Reads: any tenant member (membership verified by `get_tenant_context`; superusers bypass membership).
Writes: `require_admin`. The module does not call `backend/app/core/permissions.py:require_permission` or
`backend/app/core/rbac.py:require_permission_code`, and `backend/scripts/seed_permissions.py` defines no
scheme permission. PR-056's audit lists this guard as an INFO "privileged membership-role bypass/guard
present; confirm this is intentional".

---

## 8. History and Audit Recording

| Event | Written by | Row |
| --- | --- | --- |
| scheme created | `create_scheme` | `event_type=SCHEME_CREATED`, `to_status=<status>`, `event_at=None` |
| `status` changed via PATCH | `update_scheme` | `event_type=STATUS_CHANGED`, `from_status`, `to_status` |
| anything else | manual `POST …/history` by an admin | caller-supplied |

Not recorded: stage changes, relief-field edits, entity and milestone creation / updates, the acting user,
the request id. There is no central audit log (`backend/app/audit/service.py` is a 2-line placeholder).

---

## 9. Error Handling

Handlers raise `HTTPException` only (400 / 403 / 404); Pydantic produces 422. `backend/app/core/exceptions.py`
converts all of them to `{"detail", "error": {"code", "message", "request_id"}}`. Database errors (for
example a FK violation if an entity disappears between validation and commit) surface as 500 through the
generic handler; no `IntegrityError` is caught in this module.

---

## 10. Target-State Items Not Built (Planned)

| Item | Proposal |
| --- | --- |
| Service layer | `backend/app/services/scheme_service.py` holding create / transition / eligibility logic; router becomes thin |
| Repository | `backend/app/repositories/schemes.py` with tenant-scoped query builders and pagination |
| Vocabularies | `SchemeType`, `SchemeStatus`, `SchemeEntityRole` enums (or lookup table) validated in schemas; type-specific required fields |
| Relief status derivation | computed property or scheduled job setting `ACTIVE` / `CLOSING_SOON` / `EXPIRED` from `valid_until`; configurable "closing soon" window |
| Eligibility evaluator | compares `entities.entity_type` and pending filings (PR-019 / PR-020 / PR-021 data) with the scheme; writes reviewable `ELIGIBLE` rows and an evaluation record |
| Fee-rule link | `fee_rule_id` / `rule_version` referencing PR-014 compliance rules instead of free-text `fee_benefit` |
| Summary endpoint | counts and savings for the dashboard cards |
| Task creation | `POST /schemes/{id}/tasks` creating PR-016 `work_tasks` with a back-reference |
| Audit | actor + request id on `scheme_history`; rows for all mutations; hook into the central audit log when it exists |
| Events / workers | `scheme.closing_soon` notification via PR-015 reminders / PR-037 communications; no worker infrastructure exists yet |
| Pagination | `limit` / `offset` with a maximum on all five list handlers |
