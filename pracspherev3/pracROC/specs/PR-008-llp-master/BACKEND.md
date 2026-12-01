# PR-008-llp-master — BACKEND.md

## 1. Purpose

This document describes the backend of the LLP Master module as it exists in `backend/app`: files, models,
schemas, every router function, the rules actually enforced, and the target-state components that are not built.

The batch was to implement: the LLP profile model, partner model, contribution profile model, agreement model,
MCA sync model, schemas, routes, migration and tests. All nine items exist in source.

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                     # include_router(llp_master_router, prefix=settings.api_prefix)
│   │   └── v1/
│   │       ├── llp_master.py             # the module: 3 helpers + 11 route handlers (472 lines on 2026-10-03)
│   │       └── llps.py                   # placeholder comment, not registered
│   ├── models/
│   │   ├── llp_profile.py                # LlpProfile
│   │   ├── llp_partner.py                # LlpPartner
│   │   ├── llp_contribution_profile.py   # LlpContributionProfile
│   │   ├── llp_agreement.py              # LlpAgreement
│   │   ├── llp_mca_sync_state.py         # LlpMcaSyncState
│   │   ├── llp.py                        # placeholder comment, unused
│   │   └── __init__.py                   # imports and exports the five classes
│   ├── schemas/
│   │   └── llp_master.py                 # 11 Pydantic classes (incl. LlpOverviewRead)
│   └── services/
│       └── llps/                         # empty package (no logic)
├── migrations/versions/0008_llp_master.py
└── tests/
    ├── test_llp_master_models.py         # 5 model tests
    └── test_meetings_registers_llp.py    # includes 2 tests of list_llp_overview
```

Shared code the module depends on: `app/api/deps.py` (`get_db`), `app/core/tenancy.py` (`TenantContext`,
`get_tenant_context`), `app/models/entity.py` (`Entity`), `app/models/base.py` (`Base`, `TimestampMixin`),
`app/core/exceptions.py` (error body).

---

## 3. Models

Each model inherits `TimestampMixin` and `Base`, has a UUID primary key with `default=uuid.uuid4`, and carries
`tenant_id` and `entity_id` foreign keys (`ondelete="CASCADE"`, `index=True`). Column-level detail is in
[DATABASE.md](DATABASE.md).

| Model | Table | `__table_args__` | Notable fields |
|---|---|---|---|
| `LlpProfile` | `llp_profiles` | `UniqueConstraint("tenant_id", "entity_id", name="uq_llp_profiles_tenant_entity")` | `llp_name`, `llpin`, `roc_jurisdiction`, `business_activity`, `total_partners`, `designated_partners`, `total_contribution_text`, `status_detail` |
| `LlpPartner` | `llp_partners` | none | `name`, `din_dpin`, `pan`, `email`, `phone`, `is_designated_partner`, `appointment_date`, `cessation_date`, `contribution_amount`, `profit_share_percent`, `status` (default `ACTIVE`) |
| `LlpContributionProfile` | `llp_contribution_profiles` | `uq_llp_contribution_profiles_tenant_entity` | `total_obligation`, `total_contribution_received`, `monetary_contribution`, `non_monetary_contribution` |
| `LlpAgreement` | `llp_agreements` | `uq_llp_agreements_tenant_entity` | `agreement_date`, `effective_date`, `last_amended_date`, `form_3_status`, `form_3_srn`, `document_reference`, `summary` |
| `LlpMcaSyncState` | `llp_mca_sync_states` | `uq_llp_mca_sync_states_tenant_entity` | `sync_status` (default `NOT_SYNCED`), `last_synced_at`, `last_source`, `last_error`, `external_reference`, `raw_snapshot_json` |

No model declares a `relationship()`; the router joins nothing and loads each record with its own query.
Numeric columns are annotated `Mapped[float | None]` while the column type is `Numeric`.

---

## 4. Schemas

`backend/app/schemas/llp_master.py` defines one input class and one read class per record. Each read class
subclasses its input class, sets `model_config = ConfigDict(from_attributes=True)` and adds `id: UUID` and
`entity_id: UUID`. No read class exposes `tenant_id`, `created_at` or `updated_at`.

An eleventh class, `LlpOverviewRead` (a plain `BaseModel`, not `from_attributes`), is the response row of the
overview route: `entity_id`, `entity_code`, `legal_name`, `status`, `llpin`, `incorporation_date`, `roc_jurisdiction`,
`assigned_manager_id`, `business_activity`, `has_profile`, `partner_count`, `designated_partner_count`,
`total_contribution` (`Decimal | None`), `partner_changes` (`int | None`), `sync_status`, `last_synced_at`.

| Input class | Read class | Validation present |
|---|---|---|
| `LlpProfileUpsert` | `LlpProfileRead` | `max_length` on each string field; all optional |
| `LlpPartnerCreate` | `LlpPartnerRead` | `name` `min_length=2`, `max_length=180`; `profit_share_percent` `ge=0`, `le=100`; `status` default `ACTIVE`, `max_length=40`; other strings `max_length` only |
| `LlpContributionProfileUpsert` | `LlpContributionProfileRead` | Four optional `Decimal` fields, no bounds |
| `LlpAgreementUpsert` | `LlpAgreementRead` | Dates optional; `max_length` on `form_3_status`, `form_3_srn`, `document_reference`; `summary` unbounded |
| `LlpMcaSyncStateUpsert` | `LlpMcaSyncStateRead` | `sync_status` default `NOT_SYNCED`, `max_length=40`; `last_error`, `raw_snapshot_json` unbounded |

There are no `field_validator` or `model_validator` functions. `email` is a plain `str`, not `EmailStr`.

---

## 5. Router

`router = APIRouter(tags=["llp-master"])`. Every handler takes `db: Session = Depends(get_db)` and
`context: TenantContext = Depends(get_tenant_context)`.

### 5.1 Helpers

| Function | Behaviour |
|---|---|
| `require_llp_admin(context)` | Raises 403 `LLP master administration permission required` unless `context.membership_role` is in `{"owner", "admin", "superuser"}`. |
| `get_llp_entity(db, tenant_id, entity_id) -> Entity` | Selects `Entity` by `id` and `tenant_id`. Raises 404 `Entity not found` if absent, 400 `Entity is not an LLP` if `entity.entity_type != "LLP"`. Returns the entity (callers ignore the return value). |
| `partner_is_active(partner) -> bool` | True when `(partner.status or "").upper() == "ACTIVE"` and `partner.cessation_date is None`. Used only by the overview. |

### 5.2 Handlers

| Handler | Route | What it does |
|---|---|---|
| `list_llp_overview` | `GET /llp-master/overview?changes_since=` | No admin check, no entity guard. Selects the tenant's entities with `entity_type == "LLP"` ordered by `legal_name`; returns `[]` immediately if none. Otherwise loads profiles, partners, contribution profiles and sync states for those entity IDs (four more tenant-filtered queries, five in total) and builds one `LlpOverviewRead` per entity: active-partner and designated-partner counts, `total_contribution` (profile `total_contribution_received`, else the sum of active partners' `contribution_amount`), `partner_changes` when `changes_since` is given, and `llpin` / `roc_jurisdiction` / `business_activity` merged from entity and profile. |
| `get_llp_profile` | `GET /entities/{entity_id}/llp-profile` | Entity guard; selects the profile by tenant + entity; 404 `LLP profile not found` if none. |
| `upsert_llp_profile` | `PUT …/llp-profile` | Admin check; entity guard; selects the row, creates `LlpProfile(tenant_id, entity_id)` if absent; sets every field from `payload.model_dump()`; commit; refresh; returns the row. |
| `list_llp_partners` | `GET …/llp-partners` | Entity guard; selects all partners for tenant + entity ordered by `is_designated_partner.desc()`, `name`; returns the full list. |
| `create_llp_partner` | `POST …/llp-partners` (201) | Admin check; entity guard; builds `LlpPartner` with `name.strip()`, `din_dpin.upper()`, `pan.upper()`, `email.lower()`, `status.upper()` and the remaining fields as supplied; commit; refresh. |
| `get_llp_contribution_profile` | `GET …/llp-contribution-profile` | Entity guard; 404 `LLP contribution profile not found` if none. |
| `upsert_llp_contribution_profile` | `PUT …/llp-contribution-profile` | Same upsert pattern as the profile. |
| `get_llp_agreement` | `GET …/llp-agreement` | Entity guard; 404 `LLP agreement not found` if none. |
| `upsert_llp_agreement` | `PUT …/llp-agreement` | Same upsert pattern. |
| `get_llp_mca_sync_state` | `GET …/llp-mca-sync-state` | Entity guard; 404 `LLP MCA sync state not found` if none. |
| `upsert_llp_mca_sync_state` | `PUT …/llp-mca-sync-state` | Same upsert pattern; `sync_status` is stored exactly as supplied. |

The four upsert handlers are structurally identical apart from the model and schema they use.

---

## 6. Validation and business rules enforced

| Rule | Where |
|---|---|
| Entity exists in the active tenant | `get_llp_entity` |
| Entity type is exactly `LLP` | `get_llp_entity` (entities are stored upper-case by the PR-006 router, so the comparison is against the stored value) |
| One row per tenant + entity for the four single-row records | Upsert lookup, backed by the unique constraints |
| String lengths, partner name minimum, profit share 0–100 | Pydantic schemas |
| Case normalisation of partner identifiers, email and status | `create_llp_partner` |
| Partner ordering | `list_llp_partners` |

Not enforced anywhere: LLPIN / DIN / PAN format, email format, duplicate partners, date ordering, non-negative
amounts, total profit share, consistency between the profile and the entity row, allowed status values,
minimum partner or designated-partner counts, and that `raw_snapshot_json` is JSON. `llp_profiles.llpin` is not
upper-cased, unlike `entities.llpin`.

Behaviours worth knowing:

- **Full replace on `PUT`.** `payload.model_dump()` includes unset fields, so omitted fields are overwritten with `None` or the schema default.
- **No conflict handling.** The upsert is a read followed by an insert. If two first-time `PUT`s for the same entity
  overlap, the second insert would violate the unique constraint; the router does not catch `IntegrityError`,
  so the request would end in the generic 500 handler.
- **No delete or update for partners.** A mistaken partner row cannot be corrected through the API.

---

## 7. Authorization as built

- Reads (`GET`, including the overview): any caller for whom `get_tenant_context` succeeds — an active member of the tenant, or a superuser.
- Writes (`PUT`, `POST`): `require_llp_admin` — membership role `owner`, `admin`, or the synthetic role
  `superuser` that `get_tenant_context` assigns to a superuser who has no membership in the tenant.
- The module does not use `require_permission(code)` from `backend/app/core/permissions.py` or
  `require_permission_code` from `backend/app/core/rbac.py`, and no permission code for LLP master is seeded by
  `backend/scripts/seed_permissions.py`.

The PR-056 audit report lists this file under `AUTHORIZATION` (info): "Privileged membership-role bypass/guard present; confirm this is intentional."

---

## 8. History and audit recording as built

None. The router writes no history row and no audit event; the models have no `created_by` / `updated_by`.
`backend/app/audit/*` (`events.py`, `middleware.py`, `service.py`) contain only placeholder comments, so there is no
central audit service to call. The only trace of a change is `updated_at` and the platform access log line for the request.

---

## 9. Error handling

Handlers raise `fastapi.HTTPException` with a string `detail`. The global handlers registered by
`register_exception_handlers` (`backend/app/core/exceptions.py`) convert these, validation errors and unexpected
exceptions into the standard body (`detail` plus `error{code,message,request_id}`). The module defines no
exception classes and catches nothing itself. Status codes are listed in [API.md](API.md).

---

## 10. Performance notes

Each entity-scoped request runs one query for the entity plus one for the record; `create_llp_partner` runs the entity query and an insert.
The overview runs a fixed five queries regardless of the number of LLPs (one when there are none), with `IN` lists of entity IDs.
Neither the partner list nor the overview has a `LIMIT`. The PR-057 audit report lists this file under `UNBOUNDED_QUERY` (medium),
`PAGINATION` (medium) and `QUERY_EXECUTION` (low, evidence `db.execute=10`; the file now has 15 `db.execute` calls, so the
committed report predates the overview route). `backend/app/core/pagination.py` is a placeholder,
so there is no shared pagination helper to adopt yet.

---

## 11. Target state (not yet implemented)

| Item | Description | Status |
|---|---|---|
| Service layer | `backend/app/services/llps/` holding upsert, partner lifecycle and validation logic, called by the router | Planned |
| Repository | Tenant-scoped query functions for the five tables (`backend/app/repositories/` currently has logic only for tenants and users) | Planned |
| Partner lifecycle | Update, change of designation and cessation operations that write history rows | Planned |
| Validation | Format validators for LLPIN / DIN / PAN, cross-field and cross-row checks, defined status value sets | Planned |
| Rule evaluation | Partner and designated-partner findings produced by versioned compliance rules (PR-014), never hard-coded in the router | Planned |
| Audit | Audit event per mutation with session actor and before / after values (PR-048) | Planned |
| MCA adapter | Sync performed by an integration adapter under `backend/app/integrations/mca/` (PR-033), staging the snapshot for human review before master data changes | Planned |
| Permission codes | Route guards based on named permissions through `require_permission_code` (PR-047) | Planned |
| Conflict handling | 409 on unique-constraint collisions; `PATCH` for partial updates | Planned |
| Pagination | Bounded, filterable partner list | Planned |
