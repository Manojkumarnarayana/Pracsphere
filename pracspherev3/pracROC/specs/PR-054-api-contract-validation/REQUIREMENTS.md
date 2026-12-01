# PR-054-api-contract-validation — REQUIREMENTS.md

## 1. Purpose

This document lists the requirements for **PR-054 — API Contract & Validation Hardening**. Each requirement is one testable statement with an ID `REQ-APIC-<AREA>-NNN`. The status column records what a static read of the working tree found on 2026-10-03 (`Built`, `Partial`, `Planned`) with the evidence path. No command was executed; the committed report's status is quoted, not reproduced.

---

## 2. Scope

The audit runner, its shared rules, its tests, its reports, and the generator's verification steps. Not in scope: fixing the routers and schemas the audit reports on.

---

## 3. Backend / runner requirements (`REQ-APIC-BE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-BE-001 | The runner must generate the OpenAPI document from `app.main:app` and record a CRITICAL `OPENAPI` finding when generation raises or yields no paths. | Built | `scripts/audit/api_contract_audit.py` `generate_openapi()` |
| REQ-APIC-BE-002 | The runner must inventory every GET / POST / PUT / PATCH / DELETE operation with method, path, `operationId`, response codes and tags. | Built | `audit_openapi()` → `report["openapi_operations"]` |
| REQ-APIC-BE-003 | The runner must inventory every route function in `backend/app/api/v1/*.py` with method, `response_model` presence, `status_code` presence and module-level tenant markers. | Partial | `audit_route_source()`; `decorator_name()` ignores routes on `probe_router` (3 routes in `health.py`) |
| REQ-APIC-BE-004 | The runner must inventory every module in `backend/app/schemas/*.py` with class count, `Field(...)` count and `UUID` / `datetime` / `Decimal` reference counts. | Built | `audit_schemas()` → `report["schemas"]` |
| REQ-APIC-BE-005 | The runner must report routes on secondary routers (`*_router`) in the same way as routes on `router`. | Planned | `audit_rules.route_functions()` accepts `*_router`; the runner does not call it |
| REQ-APIC-BE-006 | The runner must derive `status = BLOCKED` when any CRITICAL or HIGH finding exists and `PASS_WITH_REVIEW` otherwise, and must record `blocking_findings`. | Built | `summary()` |
| REQ-APIC-BE-007 | The runner must write `docs/audits/pr054-api-contract-validation.json` and `.md` and print the paths, status and counts. | Built | `main()`; committed files present |
| REQ-APIC-BE-008 | The runner must be executable from `backend/` with the backend interpreter and must not need a database connection. | Built | `sys.path.insert(0, BACKEND)`; `scripts/P054.ps1` runs it with `Push-Location backend`; `create_engine` is lazy |
| REQ-APIC-BE-009 | The runner must share tenant-exemption logic with the other audit runners rather than duplicate it. | Built | `from audit_rules import tenant_context_exemption, tenant_context_violations` |

---

## 4. Contract-rule requirements (`REQ-APIC-API`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-API-001 | Every route function without an explicit `response_model` must produce a MEDIUM `RESPONSE_MODEL` finding. | Built | `audit_route_source()`; the 2026-10-03T11:31:17 UTC report lists 9 (`logout`, `password_reset_request`, `password_reset_confirm`, `health`, `tenant_context`, as on 2026-10-02, plus `change_password`, `access.delete_team`, `rbac.revoke_role_permission`, `documents.download_document`; see API.md §6.2) |
| REQ-APIC-API-002 | Routes declared with `status_code=204` must not be reported for a missing `response_model`. | Planned | Rule has no 204 exception; `access.py` `DELETE /teams/{team_id}` and `rbac.py` `DELETE /rbac/roles/{role_id}/permissions/{grant_id}` are reported MEDIUM in the 2026-10-03 report |
| REQ-APIC-API-003 | Every POST operation whose responses include `200` and not `201` must produce a LOW `ROUTE_CONTRACT` finding. | Built | `audit_openapi()`; the 2026-10-03T11:31:17 UTC report lists 23 (8 `auth.py`, 4 `notifications.py`, 11 others; the 2026-10-02 report listed the 5 public auth POST routes; see API.md §6.1) |
| REQ-APIC-API-004 | Every operation without an `operationId` must produce a LOW `ROUTE_CONTRACT` finding. | Built | `audit_openapi()` (none reported; FastAPI generates IDs) |
| REQ-APIC-API-005 | Two handlers registered on the same method and path must produce a CRITICAL `DUPLICATE_ROUTE` finding. | Partial | Check exists in `audit_openapi()` but iterates `schema["paths"]`, a dictionary that cannot hold duplicates; detection from `app.routes` is required |
| REQ-APIC-API-006 | Each of the prefixes `/api/v1/rbac`, `/api/v1/security`, `/api/v1/observability`, `/api/v1/production-readiness`, `/api/v1/release-acceptance` must be present in OpenAPI or produce a HIGH `OPENAPI` finding. | Built | `audit_required_hardening_routes()`; all five registered in `backend/app/api/router.py` |
| REQ-APIC-API-007 | Every error response must carry `detail` and `error{code,message,request_id}`, and a validation error must not echo the submitted value. | Built (PR-001) | `backend/app/core/exceptions.py`; `backend/tests/test_foundation.py::test_http_error_keeps_detail_and_adds_error_object`, `::test_validation_error_never_echoes_submitted_values` |
| REQ-APIC-API-008 | The runner must verify that handlers return errors through `HTTPException` or the registered handlers so the standard body applies (`ERROR_CONTRACT`). | Planned | Category named in the original SPEC; no rule emits it |
| REQ-APIC-API-009 | The runner must verify that `{..._id}` path parameters are typed `UUID` in the handler signature (`REQUEST_VALIDATION`). | Planned | Only `text.count("UUID")` is recorded per schema module |
| REQ-APIC-API-010 | All routers except `health.py` must be registered under `settings.api_prefix` (`/api/v1`). | Built (by PR-001); not audited | `backend/app/api/router.py`; no `OPENAPI` rule checks prefix consistency |

---

## 5. Tenancy requirements (`REQ-APIC-TEN`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-TEN-001 | A module containing `@router.` that lacks `get_tenant_context` and has no exemption must produce a HIGH `TENANT_ISOLATION` finding. | Built | `audit_route_source()`; emitted once per route function in the module |
| REQ-APIC-TEN-002 | Only `health.py`, `auth.py` and `tenants.py` may be exempt. | Built | `audit_rules.TENANT_CONTEXT_EXEMPTIONS`; `test_audit_rules.py::test_only_pre_tenant_modules_are_exempt` |
| REQ-APIC-TEN-003 | An exempt module must be verified route by route against its replacement control; a violation is HIGH, a verified exemption is INFO with its reason. | Built | `audit_rules.tenant_context_violations()`; report has 3 INFO findings |
| REQ-APIC-TEN-004 | The runner must verify that each query in a tenant route filters by `context.tenant.id`. | Planned | Only `module_has_tenant_filter = "context.tenant.id" in text` is recorded in inventory; no finding |

---

## 6. Security / authorization requirements (`REQ-APIC-SEC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-SEC-001 | A mutating route in a module with none of the guard markers `require_admin(`, `require_rbac_admin(`, `require_security_admin(`, `require_observability_admin(`, `require_permission`, `membership_role` must produce a MEDIUM `AUTHORIZATION` finding. | Built | `audit_route_source()`; the 2026-10-03T11:31:17 UTC report lists 14 (6 on 2026-10-02; see API.md §6.3) |
| REQ-APIC-SEC-002 | The authorization check must be evaluated per route function (its `Depends(...)` and guard calls), not per module text. | Planned | Current check is `any(marker in text ...)` over the whole file |
| REQ-APIC-SEC-003 | A route authenticated with `get_current_user` and acting only on the caller must not be reported as unguarded. | Planned | the 2026-10-03 report lists 4 authenticated `auth.py` mutations and the 4 owner-scoped `notifications.py` POST routes as MEDIUM `AUTHORIZATION` |
| REQ-APIC-SEC-004 | The runner must not read `.env`, secrets or tenant data; it reads source files and the in-memory OpenAPI document only. | Partial | Direct file reads are limited to `API_DIR` and `SCHEMA_DIR` and no DB session is opened, but `from app.main import app` evaluates `Settings` (`backend/app/core/config.py`, `env_file="../.env"`), so the environment file is loaded indirectly |

---

## 7. Schema requirements (`REQ-APIC-DB`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-DB-001 | No database table, column or migration may be introduced by this batch. | Built | No `0054_*` migration in `backend/migrations/versions/`; the files after `0051_release_acceptance.py` are nine `0052_*` mock-screen alignment migrations merged by `0053_mockscreen_merge.py`, none owned by a hardening batch |
| REQ-APIC-DB-002 | A schema module with two or more classes and no `Field(...)` call must produce a LOW `SCHEMA_HYGIENE` finding. | Built | `audit_schemas()`; `schemas/search.py` (3 classes, 0 `Field`) now matches |
| REQ-APIC-DB-003 | A module containing `BaseModel` and `Read` but no `ConfigDict(from_attributes=True)` must produce a LOW `SCHEMA_HYGIENE` finding. | Built | `audit_schemas()`; `schemas/auth.py` now matches |
| REQ-APIC-DB-004 | Numeric percentage fields must be bounded `ge=0, le=100`. | Built (sampled) | `schemas/observability.py` `uptime_percent`, `schemas/production_readiness.py` `readiness_score`, `schemas/release_acceptance.py` `acceptance_score` — all `Field(default=None, ge=0, le=100)` |
| REQ-APIC-DB-005 | The runner must report string fields without a length constraint where a column limit exists. | Planned | Original SPEC item 5; not implemented |

---

## 8. Frontend requirements (`REQ-APIC-FE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-FE-001 | The batch verification must run `npx tsc --noEmit` in `frontend/` and fail on errors. | Built (script) | `scripts/P054.ps1` "Frontend TypeScript" check |
| REQ-APIC-FE-002 | The batch verification must fail when any `frontend/src/**/*.ts(x)` line matches `^\s*/api/`, `=\s*#` or `https?:/(?!/)`. | Built (script) | `scripts/P054.ps1` "Frontend corruption scan" |
| REQ-APIC-FE-003 | The frontend must send `Authorization: Bearer` and `X-Tenant-ID` on every API request and refresh once on 401. | Built (PR-002 / PR-003) | `frontend/src/api/client.ts` interceptors |
| REQ-APIC-FE-004 | The frontend must have a typed `ApiError` helper that exposes `error.code` and `request_id` from the standard body. | Planned | `frontend/src/api/errors.ts` is `export class ApiError extends Error {}`; no page reads `error.code` |
| REQ-APIC-FE-005 | Response types must be generated from the OpenAPI document. | Planned | `frontend/src/api/generated/` is empty |

---

## 9. Test requirements (`REQ-APIC-TEST`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-TEST-001 | A test must assert OpenAPI generation succeeds and has paths. | Built | `test_api_contract_hardening.py::test_openapi_generation_succeeds` |
| REQ-APIC-TEST-002 | A test must assert the five hardening prefixes are in OpenAPI. | Built | `::test_hardening_routes_exist_in_openapi` |
| REQ-APIC-TEST-003 | A test must assert there are no duplicate method/path pairs. | Partial | `::test_no_duplicate_method_path_pairs` — same dictionary limitation as REQ-APIC-API-005 |
| REQ-APIC-TEST-004 | A test must assert the runner file exists and defines the four audit functions. | Built | `::test_pr054_audit_runner_exists` |
| REQ-APIC-TEST-005 | Tests must assert bounded numeric schema fields reject out-of-range values. | Built | `test_validation_contracts.py` (3 tests) |
| REQ-APIC-TEST-006 | Tests must pin the tenant-context exemption set and verify each replacement control. | Built | `test_audit_rules.py` (the 10 tenant-context exemption tests) |
| REQ-APIC-TEST-007 | Per-route contract tests must assert status code and response shape for every mutation. | Planned | None present |

---

## 10. Documentation requirements (`REQ-APIC-DOC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-APIC-DOC-001 | The batch must publish JSON and Markdown reports with a header stating generation time, overall status and severity counts. | Built | `docs/audits/pr054-api-contract-validation.md` lines 1–13 |
| REQ-APIC-DOC-002 | The tenant-context exemptions and the regeneration warning must be documented. | Built | `docs/audits/README.md` |
| REQ-APIC-DOC-003 | This spec folder must hold the 12 standard files with Built / Partial / Planned status. | Built | this folder (2026-10-03) |
| REQ-APIC-DOC-004 | MEDIUM / LOW findings must have a recorded triage decision. | Planned | No triage record exists; see CHECKLIST.md §7 |

---

## 11. Traceability summary

| Group | Built | Partial | Planned |
| --- | --- | --- | --- |
| BE | 7 | 1 | 1 |
| API | 6 | 1 | 3 |
| TEN | 3 | 0 | 1 |
| SEC | 1 | 1 | 2 |
| DB | 4 | 0 | 1 |
| FE | 3 | 0 | 2 |
| TEST | 5 | 1 | 1 |
| DOC | 3 | 0 | 1 |
