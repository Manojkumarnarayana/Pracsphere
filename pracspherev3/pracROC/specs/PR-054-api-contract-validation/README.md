# PR-054-api-contract-validation — README.md

## Overview

**PR-054 — API Contract & Validation Hardening** is the third hardening batch (after PR-052 Enterprise Audit and PR-053 Integration / E2E Hardening). It adds no domain feature, model, migration or screen. It adds a static audit runner that generates the FastAPI OpenAPI document, reads every router module and every Pydantic schema module as a syntax tree, and reports contract defects: missing `response_model`, POST routes that answer 200 instead of 201, mutating routes with no authorization marker, route modules that never resolve `X-Tenant-ID`, duplicate method/path pairs, schema modules without field constraints, and hardening API prefixes missing from OpenAPI. It also adds seven focused pytest checks and the JSON / Markdown evidence reports under `docs/audits/`.

This folder states what the batch must deliver (target) and records what exists in the working tree as of the static review on 2026-10-03. The audit report quoted here was regenerated on 2026-10-03T11:31:17 UTC (`PASS_WITH_REVIEW`: 0 critical, 0 high, 23 medium, 27 low, 3 info; 600 OpenAPI operations, 597 route functions, 59 schema modules). The earlier report of 2026-10-02T19:23:26 UTC (11 medium, 5 low, 3 info; 470 / 467 / 55) is kept below as dated history where a comparison is useful.

---

## Specification ID

```text
PR-054
```

Requirement code used in this folder: `APIC` (for example `REQ-APIC-BE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Audit runner (OpenAPI generation, route source scan, schema scan, hardening-prefix check) | Built | `scripts/audit/api_contract_audit.py` |
| Shared syntax-tree rules for tenant-context exemptions | Built | `scripts/audit/audit_rules.py` (`TENANT_CONTEXT_EXEMPTIONS`, `tenant_context_violations`) |
| JSON and Markdown evidence reports | Built | `docs/audits/pr054-api-contract-validation.json`, `docs/audits/pr054-api-contract-validation.md` |
| Focused regression tests | Built | `backend/tests/test_api_contract_hardening.py` (4 tests), `backend/tests/test_validation_contracts.py` (3 tests) |
| Generator and verification script | Built | `scripts/P054.ps1` (writes the files above, then runs `tsc`, a corruption scan, `import app.main`, `alembic upgrade head`, the two test files, the audit, and a report-existence check) |
| Standard error body audited by the batch | Built (by PR-001) | `backend/app/core/exceptions.py` — `detail` + `error{code,message,request_id}` |
| Consumption by the final release gate | Built | `scripts/audit/final_release_gate.py` lists `pr054-api-contract-validation.json` as a prior report |
| `REQUEST_VALIDATION` and `ERROR_CONTRACT` finding categories | Planned | Named in the original SPEC; the runner never emits them (UUID / datetime / Decimal use is counted in inventory rows only) |
| Duplicate-route detection that can actually fire | Planned | `audit_openapi()` counts keys of the OpenAPI `paths` dictionary, which cannot hold two entries for one method/path pair |
| Generated TypeScript types from OpenAPI | Planned | `frontend/src/api/generated/` is empty; `frontend/src/api/errors.ts` is a one-line `ApiError` stub |
| Contract tests that call the endpoints (status codes, error bodies per route) | Planned | None in `backend/tests/` beyond `test_foundation.py` error-shape tests |
| Acceptance sign-off | Not accepted | [ACCEPTANCE.md](ACCEPTANCE.md) |

---

## Scope

- Generate the OpenAPI document from `app.main:app` and fail CRITICAL when it cannot be generated or has no paths.
- Inventory every OpenAPI operation (method, path, `operationId`, response codes, tags).
- Inventory every route function declared on a module-level `router` in `backend/app/api/v1/*.py`: HTTP method, explicit `response_model`, explicit `status_code`, module-level tenant-context and tenant-filter markers.
- Inventory every module in `backend/app/schemas/*.py`: class count, `Field(...)` constraint count, `UUID` / `datetime` / `Decimal` reference counts.
- Report findings in the categories `OPENAPI`, `ROUTE_CONTRACT`, `DUPLICATE_ROUTE`, `RESPONSE_MODEL`, `AUTHORIZATION`, `TENANT_ISOLATION`, `SCHEMA_HYGIENE` with severities `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`.
- Verify the five hardening prefixes `/api/v1/rbac`, `/api/v1/security`, `/api/v1/observability`, `/api/v1/production-readiness`, `/api/v1/release-acceptance` are present in OpenAPI.
- Keep the three pre-tenant modules (`health.py`, `auth.py`, `tenants.py`) exempt from the tenant-context rule only while their replacement control holds.
- Write `docs/audits/pr054-api-contract-validation.{json,md}` and derive an overall status (`BLOCKED` when any CRITICAL or HIGH finding exists, otherwise `PASS_WITH_REVIEW`).
- Focused tests: OpenAPI generation, hardening prefixes present, no duplicate method/path pairs, runner file present, three numeric-bound schema validations.

## Out of Scope

- Changing any router, schema or frontend page to clear findings (remediation belongs to the owning feature batch).
- Database schema changes; there is no migration for this batch (see [MIGRATION.md](MIGRATION.md)).
- Frontend screens, hash routes or sidebar entries (none are added; see [FRONTEND.md](FRONTEND.md)).
- Runtime contract testing against a running server, load testing, or fuzzing.
- Security (PR-056), performance (PR-057), database integrity (PR-055) and UX / accessibility (PR-058) audits, which have their own runners and reports.

---

## Dependencies

**Upstream (this batch reads their output):**

- PR-001-foundation — `backend/app/main.py`, `backend/app/api/router.py` (`/api/v1` prefix), `backend/app/core/exceptions.py` (error body).
- PR-002-authentication, PR-003-tenancy — `auth.py`, `tenants.py`, `health.py` are the only modules allowed to run without `get_tenant_context`.
- PR-047-enterprise-rbac, PR-048-audit-security, PR-049-observability, PR-050-production-readiness, PR-051-release-acceptance — the five hardening prefixes the runner requires.
- PR-052-enterprise-audit — introduced `scripts/audit/` and the report convention; PR-053 introduced the "hardening routes present" tests this batch repeats for OpenAPI.

**Downstream (relies on this batch):**

- PR-060-final-release-gate — `scripts/audit/final_release_gate.py` aggregates `pr054-api-contract-validation.json`; a malformed report counts as CRITICAL.
- `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` — item "PR-054 API contract audit reviewed".
- PR-055, PR-056 and PR-057 import the same `scripts/audit/audit_rules.py` as this batch's runner (with PR-052); the PR-058 and PR-059 runners do not use it.

---

## As-Built Implementation Map

| Artefact | Path | Notes |
| --- | --- | --- |
| Audit runner | `scripts/audit/api_contract_audit.py` | 463 lines; functions `generate_openapi`, `audit_openapi`, `decorator_name`, `audit_route_source`, `audit_schemas`, `audit_required_hardening_routes`, `summary`, `markdown`, `main` |
| Shared rules | `scripts/audit/audit_rules.py` | `TENANT_CONTEXT_EXEMPTIONS`, `tenant_context_exemption()`, `tenant_context_violations()`, `route_functions()` |
| Backend tests | `backend/tests/test_api_contract_hardening.py`, `backend/tests/test_validation_contracts.py` | 4 + 3 test functions |
| Related tests (other batches) | `backend/tests/test_audit_rules.py`, `backend/tests/test_foundation.py`, `backend/tests/test_privileged_route_guards.py`, `backend/tests/test_frontend_route_hygiene.py` | exemption rules, error-body contract, guard markers, hash-route markers |
| Reports | `docs/audits/pr054-api-contract-validation.json` (13 433 lines), `docs/audits/pr054-api-contract-validation.md` (441 lines), `docs/audits/PR054-README.md` | regenerated 2026-10-03T11:31:17 UTC (previous: 2026-10-02T19:23:26 UTC) |
| Shared audit context | `docs/audits/README.md` | documents the tenant-context exemptions and regeneration warning |
| Audited inputs | `backend/app/api/v1/*.py` (69 files, 57 with routes, 12 one-line placeholders), `backend/app/schemas/*.py` (59 files), `backend/app/main.py`, `backend/app/api/router.py` | working-tree counts on 2026-10-03 |
| Models / migration / schemas | none | hardening batch |
| Frontend pages / API client | none added | `frontend/src/api/client.ts` and `frontend/src/api/errors.ts` are described in FRONTEND.md as the consumers of the contract |
| Generator script | `scripts/P054.ps1` | 855 lines; do not re-run — it would overwrite the runner with the pre-`audit_rules` version (see `docs/audits/README.md`) |

---

## Known Gaps

Numbered so that CHECKLIST.md and the other documents can refer to them.

1. **Nothing keeps the report current.** The report was regenerated on 2026-10-03T11:31:17 UTC and covers the routes and schemas added since 2026-10-02 (`document_templates.py`, `mca_intelligence.py`, `notifications.py`, `search.py`, `settings.py`, `schemas/{document_templates,notifications,search,settings}.py`, and the new routes in `auth.py`, `access.py`, `rbac.py`, `directors_kmp.py` and others). The tree is still changing and no check compares `generated_at` with the sources, so the audit must be re-run before sign-off.
2. **Open MEDIUM findings (23) and LOW findings (27) are untriaged.** Fourteen `AUTHORIZATION` MEDIUMs (`auth.py` 9, `notifications.py` 4, `tenants.py` 1) and nine `RESPONSE_MODEL` MEDIUMs (`auth.py` 4, `health.py`, `tenant_context.py`, `documents.py`, and the two 204 routes in `access.py` and `rbac.py`); 23 LOW `ROUTE_CONTRACT` findings are action POST routes returning 200 (8 in `auth.py`, 4 in `notifications.py`, 11 elsewhere) and four LOW `SCHEMA_HYGIENE` findings (item 10). Each needs either a code change (add `response_model`, add a guard marker) or a documented convention exception. See [API.md](API.md) §6.
3. **The authorization rule is a module-level text check.** A single `require_admin(` anywhere in a file clears every mutating route in it; conversely, user-scoped routes (`auth.py`, and the four `notifications.py` POST routes, which only mark the caller's own notifications through `own_notifications(context)`) are reported although they are scoped by `get_current_user` / `get_tenant_context`. A per-function dependency check (as `audit_rules._dependency_names` already does for the exemptions) is needed. PR-056's similar rule rates `notifications.py` HIGH and is the single blocker of the PR-060 gate (`BLOCKED`, 2026-10-03T11:31:30 UTC); resolving it (an audited owner-scoped exemption or another control) is an open security decision owned by PR-056.
4. **The `RESPONSE_MODEL` rule reports 204 routes.** `DELETE /teams/{team_id}` in `access.py` and `DELETE /rbac/roles/{role_id}/permissions/{grant_id}` in `rbac.py` (`status_code=204`, no body) are reported MEDIUM in the 2026-10-03 report although a 204 has no body to model.
5. **Duplicate-route detection cannot fire.** Both `audit_openapi()` and `test_no_duplicate_method_path_pairs` iterate the OpenAPI `paths` dictionary, in which a second handler on the same method/path overwrites the first before the audit runs. Shadowed routes must be detected from `app.routes`.
6. **Routes on secondary routers are not inventoried.** `decorator_name()` accepts only `router.<method>`; the three `probe_router` routes in `health.py` (`api_health`, `liveness`, `readiness`) appear in the OpenAPI inventory (600 operations in the 2026-10-03 report) but not in the route-source inventory (597). `audit_rules.route_functions()` already accepts `*_router` and should be reused.
7. **`REQUEST_VALIDATION` and `ERROR_CONTRACT` are never emitted.** The runner counts `UUID` / `datetime` / `Decimal` substrings and `Field(` calls but does not check path parameters are typed `UUID`, that string fields carry length limits, or that handlers raise through `HTTPException` so the standard error body applies. Original SPEC items 5, 7 and 9 are therefore not implemented.
8. **No contract tests exercise endpoints.** The seven tests inspect the OpenAPI document, the runner file and three schema bounds. No test asserts, per route, the status code, the `response_model` shape, or the `detail` + `error{code,message,request_id}` body (only `test_foundation.py` covers the body generically).
9. **No OpenAPI-derived client types.** `frontend/src/api/generated/` is empty and `frontend/src/api/errors.ts` contains only `export class ApiError extends Error {}`; pages read `error.response.data.detail` ad hoc and none read `error.code` or `request_id`.
10. **Schema-hygiene drift.** `schemas/auth.py` declares `CurrentUserRead` and `AuthSessionRead` without `ConfigDict(from_attributes=True)` anywhere in the module, `schemas/document_templates.py` and `schemas/settings.py` likewise lack it, and `schemas/search.py` has three classes and no `Field(...)`; the 2026-10-03 report lists all four as LOW `SCHEMA_HYGIENE`.
11. **Generator overwrites the fixed runner.** Re-running `scripts/P054.ps1` restores the embedded runner, which lacks the `audit_rules` import and would report `auth.py`, `health.py` and `tenants.py` as HIGH `TENANT_ISOLATION` again (`docs/audits/README.md` warns about this).

---

## Mock Screens

PR-054 has no screens. No folder under `specs/mockscreens/` and no prompt under `specs/mockscreens/prompts/` belongs to this batch. The frontend checks the generator runs (`npx tsc --noEmit` and the corruption scan) apply to every page and are described in [FRONTEND.md](FRONTEND.md).

---

## Document Index

| File | Content |
| --- | --- |
| [README.md](README.md) | This overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Audit categories, severity logic, status derivation, architecture, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | `REQ-APIC-*` requirements with Built / Partial / Planned status and evidence |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Human acceptance criteria, verification commands, sign-off table (not accepted) |
| [API.md](API.md) | What the audit inspects about the API surface, the error contract as built, the committed findings by path |
| [DATABASE.md](DATABASE.md) | No schema change; what the batch reads about schemas and tenancy |
| [FRONTEND.md](FRONTEND.md) | No screens; `tsc` and corruption scan, the axios client as contract consumer |
| [BACKEND.md](BACKEND.md) | Runner layout, every function and rule, report format, generator verification steps |
| [SECURITY.md](SECURITY.md) | Tenant-context exemptions and their replacement controls, authorization-marker rule, threats to the audit itself |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | No migration; why, and what the runner does and does not import |
| [CHECKLIST.md](CHECKLIST.md) | Static-review checklist and remediation backlog |

---

## Related Documentation

- `docs/audits/README.md` — shared audit rules, tenant-context exemption table, regeneration warning (team-maintained).
- `docs/audits/PR054-README.md` — evidence note written by the generator.
- `docs/audits/pr054-api-contract-validation.md` — the report (status `PASS_WITH_REVIEW`, regenerated 2026-10-03T11:31:17 UTC).
- `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` — sign-off item for this audit.
- `docs/api/errors.md`, `docs/api/conventions.md`, `docs/api/versioning.md` — API reference documents for the error body, naming conventions and versioning.
- Root `SECURITY.md` — authorization and tenant-isolation rules the audit markers approximate; root `CHANGELOG.md` records the move of the runners to syntax-tree rules.
- Sibling hardening specs: [PR-052-enterprise-audit](../PR-052-enterprise-audit/README.md), [PR-053-integration-e2e-hardening](../PR-053-integration-e2e-hardening/README.md), [PR-055-database-integrity](../PR-055-database-integrity/README.md), [PR-060-final-release-gate](../PR-060-final-release-gate/README.md).
- Foundation of the audited contract: [PR-001-foundation](../PR-001-foundation/API.md), [PR-002-authentication](../PR-002-authentication/README.md), [PR-003-tenancy](../PR-003-tenancy/README.md).
