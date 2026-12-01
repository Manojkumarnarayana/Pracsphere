# PR-054-api-contract-validation — TESTING.md

## 1. Purpose

This document inventories the tests that belong to **PR-054 — API Contract & Validation Hardening**, the tests from other batches it depends on, the gaps between them and a real contract-test suite, and the commands a reviewer runs. Nothing was executed in this static review of 2026-10-03; "passes" statements in `scripts/P054.ps1` output or the committed report are not reproduced here.

---

## 2. Test inventory as built

### 2.1 `backend/tests/test_api_contract_hardening.py` (written by PR-054)

| Test | Asserts |
| --- | --- |
| `test_openapi_generation_succeeds` | `app.openapi()` returns a dict with truthy `openapi` and `paths` |
| `test_hardening_routes_exist_in_openapi` | at least one path starts with each of `/api/v1/rbac`, `/api/v1/security`, `/api/v1/observability`, `/api/v1/production-readiness`, `/api/v1/release-acceptance` |
| `test_no_duplicate_method_path_pairs` | iterating `schema["paths"]` × methods (GET / POST / PUT / PATCH / DELETE) never yields the same `(method, path)` twice — structurally always true for a dictionary (see §3) |
| `test_pr054_audit_runner_exists` | `scripts/audit/api_contract_audit.py` exists and its text contains `generate_openapi`, `audit_openapi`, `audit_route_source`, `audit_schemas` |

The module imports `app.main` at import time; the fixtures in `backend/tests/conftest.py` are not used.

### 2.2 `backend/tests/test_validation_contracts.py` (written by PR-054)

| Test | Asserts |
| --- | --- |
| `test_observability_uptime_rejects_above_100` | `ObservabilityServiceCreate(service_code="API", service_name="API", uptime_percent=Decimal("101"))` raises `ValidationError` |
| `test_production_readiness_score_rejects_above_100` | `ProductionReadinessAssessmentCreate(assessment_code="RC1", release_reference="rc1", environment="PRODUCTION", readiness_score=Decimal("100.1"))` raises |
| `test_release_acceptance_score_rejects_negative` | `ReleaseAcceptanceCreate(acceptance_code="REL1", release_reference="rel1", environment="PRODUCTION", acceptance_score=Decimal("-1"))` raises |

### 2.3 Tests from other batches the audit depends on

| File | Relevant tests | Why it matters here |
| --- | --- | --- |
| `backend/tests/test_audit_rules.py` | `test_only_pre_tenant_modules_are_exempt`, `test_tenant_data_modules_have_no_exemption`, `test_exempt_modules_meet_their_replacement_control`, `test_every_other_route_module_resolves_tenant_context`, `test_health_exemption_allows_a_database_connectivity_probe`, `test_health_exemption_fails_when_module_can_reach_tenant_data`, `test_exemption_controls_cover_routes_on_secondary_routers`, `test_auth_exemption_fails_for_undeclared_unauthenticated_route`, `test_tenants_exemption_fails_without_authentication`, `test_tenants_exemption_fails_without_membership_check` | the `TENANT_ISOLATION` logic the runner imports; the fourth test is the pytest form of the HIGH rule |
| `backend/tests/test_foundation.py` | `test_http_error_keeps_detail_and_adds_error_object`, `test_http_error_preserves_headers`, `test_structured_detail_is_preserved`, `test_unknown_route_uses_error_format`, `test_validation_error_never_echoes_submitted_values`, `test_unhandled_error_returns_generic_500`, `test_every_response_carries_a_request_id` | the error contract (`detail` + `error{code,message,request_id}`) the audit assumes but does not check |
| `backend/tests/test_privileged_route_guards.py` | `test_recent_privileged_modules_have_guard_markers` | same guard-marker heuristic as the `AUTHORIZATION` rule, for the five hardening modules |
| `backend/tests/test_frontend_route_hygiene.py` | `test_recent_hardening_routes_are_present`, `test_app_has_no_basic_corruption_markers` | pytest form of part of the generator's frontend corruption scan |
| `backend/tests/test_*_tenant_isolation.py` (observability, production_readiness, rbac, release_acceptance, security) | per-module row-level tenancy | the `tenant_filter` property the audit records but does not enforce |

### 2.4 Frontend

No test is added. `frontend/src/App.test.tsx` (`renders login when unauthenticated`) is the only vitest; `frontend/e2e/pr053-*.spec.ts` are PR-053's Playwright specs. The generator runs `npx tsc --noEmit`, not `npm run test`.

---

## 3. Coverage gaps

1. **Duplicate-route test cannot fail.** `schema["paths"]` is a dict keyed by path, and each value a dict keyed by method; the `seen` set can never see a repeat. A meaningful test iterates `app.routes` and counts `(method, route.path)` pairs.
2. **No per-route contract test.** Nothing asserts, for a given route, the status code of a successful mutation (201 / 204), the response model, or the exact error body for 400 / 403 / 404 / 409 / 422.
3. **Runner rules are untested.** `test_pr054_audit_runner_exists` checks names only. There is no test that a module without `get_tenant_context` yields a HIGH finding, that a decorator without `response_model` yields MEDIUM, or that a 204 route is handled. Fixture-based tests exist for `audit_rules` and should be mirrored for the runner.
4. **Schema validation sampled at three fields.** No systematic test that every `Decimal` percentage field, every `str` code field and every `*_id` field is bounded or typed.
5. **Report freshness untested.** No test compares `generated_at` with the newest router / schema file, so a stale report passes.
6. **Frontend contract untested.** No test for the request interceptor headers, the 401 refresh path or the `detail` readers.

---

## 4. Required tests for acceptance (Planned)

| Test | Type | Status |
| --- | --- | --- |
| `test_app_routes_have_no_duplicate_method_path` — iterate `app.routes`, `APIRoute.methods × path` | API / structure | Planned |
| `test_runner_reports_module_without_tenant_context` — write a temp module under a temp API dir and assert the HIGH finding (requires making `API_DIR` injectable) | unit (runner) | Planned |
| `test_runner_skips_204_routes_for_response_model` | unit (runner) | Planned |
| `test_runner_inventories_secondary_routers` | unit (runner) | Planned |
| `test_runner_reports_user_scoped_mutation_as_ok` — `get_current_user` dependency accepted | unit (runner) | Planned |
| `test_every_id_path_param_is_uuid` — walk `app.routes`, inspect `endpoint.__annotations__` for `*_id` parameters | API / validation | Planned |
| `test_every_mutation_route_declares_status_code_or_response_model` | API / structure | Planned |
| `test_error_body_shape_per_status` — parametrised over 400 (`X-Tenant-ID` missing), 403 (non-admin mutation), 404, 409 (`create_tenant` slug clash), 422 | API / error contract | Planned |
| `test_report_is_newer_than_sources` | repository | Planned |
| vitest: `client.ts` sets `Authorization` and `X-Tenant-ID`; refreshes once on 401; does not refresh for `/api/v1/auth/` | frontend | Planned |
| Playwright: a failed mutation shows the backend `detail` text | e2e | Planned |

---

## 5. Commands

```bash
# backend (from repository root; the generator uses backend/.venv/Scripts/python.exe when present)
cd backend && python -m pytest tests/test_api_contract_hardening.py tests/test_validation_contracts.py -q
cd backend && python -m pytest tests/test_audit_rules.py -q
cd backend && python -m pytest tests/test_foundation.py tests/test_privileged_route_guards.py tests/test_frontend_route_hygiene.py -q
cd backend && python ../scripts/audit/api_contract_audit.py        # regenerates docs/audits/pr054-*

# frontend
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

`backend/pyproject.toml` sets `pythonpath = ["."]` and `testpaths = ["tests"]`, so the tests resolve `app.*` without installation. None of these commands was executed in this review.

---

## 6. Manual smoke script

1. Start the backend locally (`python -m uvicorn app.main:app --reload --port 8010` from `backend/`, as the root `README.MD` documents) with a local `.env`; open `http://127.0.0.1:8010/openapi.json` (served in local environments only) and confirm it loads.
2. `GET /api/v1/clients` without `X-Tenant-ID` → 400 with `error.code = "bad_request"`.
3. `GET /api/v1/clients` with an unknown tenant UUID → 404 `not_found`.
4. As a `member`, `POST /api/v1/clients` → 403 `forbidden` (`require_client_admin` in `clients.py`).
5. `POST /api/v1/auth/login` with a 3-character password → 422, `error.code = "validation_error"`, no `input` key in `detail[]`.
6. Run the audit; compare the new Markdown report with the committed one; record every new or removed finding in CHECKLIST.md §7.
7. Run `python scripts/audit/final_release_gate.py` and confirm PR-054 contributes no CRITICAL / HIGH and is not listed as missing.

---

## 7. Test data needs

- A local PostgreSQL with migrations applied is needed only for the error-body smoke steps and the `*_tenant_isolation.py` tests; the seven PR-054 tests and the audit need none.
- One tenant with an `owner` and a `member` user (`backend/scripts/create_tenant.py`, `backend/scripts/create_admin.py`) for the authorization smoke steps.
- No statutory or filing data is required.
