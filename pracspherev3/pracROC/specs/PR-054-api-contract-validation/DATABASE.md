# PR-054-api-contract-validation — DATABASE.md

## 1. Purpose

PR-054 creates no table, column, index, constraint or enum and ships no Alembic migration. This document records that fact, describes what the batch reads about the schema layer (Pydantic request / response schemas, not database tables), explains how the runner relates to the database at run time, and lists the data-integrity questions the audit leaves to other batches.

---

## 2. Table list

None. `backend/app/models/` is untouched by `scripts/P054.ps1`; the generator writes only `scripts/audit/api_contract_audit.py`, two test files, three spec stubs and `docs/audits/PR054-README.md`.

For orientation, the working tree's migration chain on 2026-10-03 runs `0002_authentication` … `0051_release_acceptance`, then nine parallel `0052_*` mock-screen alignment migrations merged by `0053_mockscreen_merge` (an empty merge revision). None of them is owned by PR-054 or any other hardening batch.

---

## 3. What the audit inspects in the schema layer

The runner's `audit_schemas()` walks `backend/app/schemas/*.py` (59 files in the report regenerated on 2026-10-03T11:31:17 UTC; 55 in the 2026-10-02 report). These are Pydantic models, one module per API module, not SQLAlchemy tables. For each file it records one inventory row:

| Field | How it is computed | Meaning |
| --- | --- | --- |
| `file` | path relative to the repository root | schema module |
| `classes` | number of top-level `ClassDef` nodes | request / response / nested classes |
| `field_constraints` | number of `Field(...)` calls anywhere in the module | fields that declare bounds, lengths, defaults or descriptions |
| `uuid_refs` | `text.count("UUID")` | how often the module refers to UUID types (foreign-key-style references) |
| `datetime_refs` | `text.count("datetime")` | temporal fields |
| `decimal_refs` | `text.count("Decimal")` | money / percentage fields |

Two LOW `SCHEMA_HYGIENE` findings can follow: at least two classes and no `Field(...)`; or `BaseModel` and `Read` present without `ConfigDict(from_attributes=True)`. In the 2026-10-02 report neither fired. The 2026-10-03 report lists four: `schemas/search.py` (3 classes, 0 `Field`), and `schemas/auth.py` (`CurrentUserRead`, `AuthSessionRead`), `schemas/document_templates.py` and `schemas/settings.py` (`Read` classes, no `from_attributes` config in the module).

The three bounds exercised by `backend/tests/test_validation_contracts.py` are real constraints on the schemas, mirrored on the `*Update` classes:

| Schema class | Field | Constraint |
| --- | --- | --- |
| `ObservabilityServiceCreate` (`schemas/observability.py`) | `uptime_percent: Decimal \| None` | `Field(default=None, ge=0, le=100)` |
| `ProductionReadinessAssessmentCreate` (`schemas/production_readiness.py`) | `readiness_score: Decimal \| None` | `Field(default=None, ge=0, le=100)` |
| `ReleaseAcceptanceCreate` (`schemas/release_acceptance.py`) | `acceptance_score: Decimal \| None` | `Field(default=None, ge=0, le=100)` |

---

## 4. Relationship to the database at run time

- The runner imports `app.main`, which imports `backend/app/core/database.py`. That module calls `create_engine(settings.database_url, pool_pre_ping=True)`; SQLAlchemy does not connect until a session is used, and `app/main.py` registers no startup or lifespan hook, so the audit runs without PostgreSQL.
- `audit_route_source()` records `tenant_filter = "context.tenant.id" in text` per module. This is the only place the audit touches row-level tenancy, and it is inventory only: no finding is raised when a module reads tenant data without that filter. Row-level tenant scoping is audited by PR-052 and PR-056 and tested per module by the `*_tenant_isolation.py` tests.
- `scripts/P054.ps1` runs `python -m alembic upgrade head` as one of its gates. That step needs a reachable PostgreSQL (dev port 5436) but is unrelated to anything PR-054 writes.

---

## 5. Primary / foreign keys, unique constraints, indexes

Not applicable: no schema objects are created. The audit does not inspect SQLAlchemy models, foreign keys or indexes; PR-055 (`scripts/audit/database_integrity_audit.py`) does.

---

## 6. Tenant-isolation statement

No tenant-owned table is introduced. The batch contributes to tenant isolation at the API layer only: a route module without `get_tenant_context` is HIGH unless exempt, and each of the three exemptions is verified route by route (`scripts/audit/audit_rules.py`). The report's JSON `route_source` rows carry `tenant_context` and `tenant_filter` booleans for every inventoried route function.

---

## 7. Status / enum values

The only enumerations are the report's own: severities `CRITICAL | HIGH | MEDIUM | LOW | INFO`; statuses `BLOCKED | PASS_WITH_REVIEW`; categories `OPENAPI | ROUTE_CONTRACT | DUPLICATE_ROUTE | TENANT_ISOLATION | RESPONSE_MODEL | AUTHORIZATION | SCHEMA_HYGIENE`; exemption controls `NO_TENANT_DATA | USER_SCOPED`. They are string literals in the runner, not database enums.

---

## 8. History tables

None. Report history is the git history of `docs/audits/pr054-api-contract-validation.{json,md}`; each run overwrites both files.

---

## 9. Integrity gaps left open by this batch

1. Pydantic string fields are not checked against the column lengths in the SQLAlchemy models (original SPEC item 5). A request may be accepted by the schema and rejected by PostgreSQL with a 500 instead of a 422.
2. `uuid_refs` counts substrings; it does not confirm that `*_id` path and body fields are typed `UUID`, so a free-text identifier would pass unnoticed.
3. `tenant_filter` is recorded but never enforced; a route that resolves `TenantContext` and then queries without `tenant_id == context.tenant.id` is not reported here.
4. No check relates response schemas to model columns (for example a `Read` schema exposing a column that should be redacted).

---

## 10. Data retention and immutability

The reports are regenerated artefacts and may be overwritten by every run. They are not filing evidence and are not subject to the "never overwrite filing evidence" rule; they are kept in git for traceability, and PR-060's gate reads whichever version is on disk.
