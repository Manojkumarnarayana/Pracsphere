# PR-054-api-contract-validation — BACKEND.md

## 1. Purpose

This document describes the backend-side artefacts of **PR-054 — API Contract & Validation Hardening** as they exist in the working tree on 2026-10-03: the audit runner, the shared rules it imports, the generator's verification sequence, the report format, and the rules' known blind spots. There is no model, schema, repository, service, worker or router for this batch; the runner lives under `scripts/audit/`, outside the FastAPI package, and imports the application read-only.

---

## 2. Module layout

```text
scripts/
  P054.ps1                                  generator + verification (855 lines; embeds the original runner source)
  audit/
    api_contract_audit.py                   runner (463 lines)
    audit_rules.py                          shared syntax-tree rules (296 lines; used by PR-052, PR-054 … PR-057)
backend/
  app/main.py                               `app` imported by the runner; docs/openapi served only in local env
  app/api/router.py                         58 include_router calls; prefix settings.api_prefix = "/api/v1"
  app/api/v1/*.py                           69 files scanned (57 with routes, 12 one-line placeholders)
  app/schemas/*.py                          59 files scanned
  app/core/exceptions.py                    error body the contract relies on (not checked by the runner)
  tests/test_api_contract_hardening.py      4 tests
  tests/test_validation_contracts.py        3 tests
  tests/test_audit_rules.py                 18 tests on audit_rules (exemptions, loop queries, drop_column)
docs/audits/
  pr054-api-contract-validation.json        inventories + findings + summary (10 434 lines)
  pr054-api-contract-validation.md          human-readable report (177 lines)
  PR054-README.md                           evidence note
  README.md                                 shared rules and exemption table (team-maintained)
```

---

## 3. Runner constants and entry point

```python
ROOT = Path(__file__).resolve().parents[2]      # repository root
BACKEND = ROOT / "backend"
API_DIR = BACKEND / "app" / "api" / "v1"
SCHEMA_DIR = BACKEND / "app" / "schemas"
OUTPUT = ROOT / "docs" / "audits"
sys.path.insert(0, str(BACKEND))                 # so `from app.main import app` resolves
```

`main()` runs `generate_openapi` → `audit_openapi` → `audit_route_source` → `audit_schemas` → `audit_required_hardening_routes` → `summary`, writes the JSON (`indent=2`) and the Markdown, and prints the two paths, `Status:` and `Severity counts:`. It takes no arguments and exits 0 whenever it completes (a `BLOCKED` status is signalled in the output, not the exit code; an uncaught exception such as a `SyntaxError`, see §10, exits non-zero without writing a report).

---

## 4. Functions and the rule each one enforces

| Function | Input | Output / side effect | Findings |
| --- | --- | --- | --- |
| `add(findings, severity, category, path, message, evidence=None)` | — | appends a finding dict | — |
| `generate_openapi(findings)` | — | `app.openapi()` dict, `{}` on failure | CRITICAL `OPENAPI` "OpenAPI generation failed." (evidence = exception text, path `backend/app/main.py`); CRITICAL `OPENAPI` "OpenAPI schema contains no paths." |
| `audit_openapi(schema, findings)` | OpenAPI dict | list of `{method, path, operation_id, responses[], tags[]}` for GET / POST / PUT / PATCH / DELETE | LOW `ROUTE_CONTRACT` "OpenAPI operation has no operationId."; LOW `ROUTE_CONTRACT` "POST route returns 200 rather than explicit 201." (when `"200"` in responses and `"201"` not); CRITICAL `DUPLICATE_ROUTE` "Duplicate HTTP method/path pair detected." when a `"METHOD path"` key repeats |
| `decorator_name(node)` | decorator AST node | lower-cased attribute when the decorator is `router.<attr>(...)`; `None` otherwise (so `probe_router.get` is ignored) | — |
| `audit_route_source(findings)` | files in `API_DIR` | rows `{file, function, method, response_model, status_code, tenant_context, tenant_filter}` | see §5 |
| `audit_schemas(findings)` | files in `SCHEMA_DIR` | rows `{file, classes, field_constraints, uuid_refs, datetime_refs, decimal_refs}` | LOW `SCHEMA_HYGIENE` ×2 rules (see DATABASE.md §3) |
| `audit_required_hardening_routes(schema, findings)` | OpenAPI dict | — | HIGH `OPENAPI` "Expected hardening API prefix is missing from OpenAPI." for each absent prefix among `/api/v1/rbac`, `/api/v1/security`, `/api/v1/observability`, `/api/v1/production-readiness`, `/api/v1/release-acceptance` |
| `summary(findings)` | findings | `{severity_counts, blocking_findings, status}` | — |
| `markdown(report)` | report dict | Markdown text (header, severity summary, inventory, one `### SEVERITY - CATEGORY` block per finding, interpretation) | — |

---

## 5. `audit_route_source()` in detail

For each `*.py` in `backend/app/api/v1/` (sorted; text read as `utf-8-sig`, parsed with `ast`):

1. `module_has_tenant_context = "get_tenant_context" in text`; `module_has_tenant_filter = "context.tenant.id" in text`.
2. `exemption = tenant_context_exemption(path.name)` (from `audit_rules`). If the module is exempt, contains `@router.`, and lacks `get_tenant_context`: `tenant_context_violations(path.name, text)` is evaluated — each violation is HIGH `TENANT_ISOLATION` "Tenant-context exemption control is not met." (evidence = violation text); no violation gives one INFO `TENANT_ISOLATION` "Tenant-context exemption applied; replacement control verified." (evidence = the exemption `reason`).
3. For each top-level `FunctionDef` / `AsyncFunctionDef` with at least one `router.<get|post|put|patch|delete>` decorator, per decorator:
   - append the inventory row;
   - no `response_model=` keyword → MEDIUM `RESPONSE_MODEL` "Route function `<name>` has no explicit response_model." (evidence = METHOD);
   - method in post / put / patch / delete and none of the markers `require_admin(`, `require_rbac_admin(`, `require_security_admin(`, `require_observability_admin(`, `require_permission`, `membership_role` anywhere in the **module** text → MEDIUM `AUTHORIZATION` "Mutating route `<name>` has no obvious authorization marker.";
   - module contains `@router.`, lacks `get_tenant_context`, and `exemption is None` → HIGH `TENANT_ISOLATION` "Route module lacks get_tenant_context." (repeated for every route in the module).

Replacement controls verified by `audit_rules.tenant_context_violations()`:

| Module | Control | Violations reported when |
| --- | --- | --- |
| `health.py` | `NO_TENANT_DATA` | an import starts with `app.models`, `app.repositories` or `app.services`; or the text contains `select(`, `.query(` or `.scalars(` (`db.execute(text("SELECT 1"))` in `readiness` does not match) |
| `auth.py` | `USER_SCOPED` | a route other than `login`, `refresh`, `logout`, `password_reset_request`, `password_reset_confirm` has no `Depends(get_current_user)` default |
| `tenants.py` | `USER_SCOPED` | any route lacks `Depends(get_current_user)`; a route with a `tenant_id` parameter never calls `get_membership(...)` |

`audit_rules.route_functions()` yields routes on `router` **and** any `*_router`, so the exemption check sees `probe_router` routes even though the inventory in step 3 does not.

---

## 6. Report format

Shape, with excerpt rows from the 2026-10-02 report (the regenerated 2026-10-03 report has the same keys):

```json
{
  "generated_at": "2026-10-02T19:23:26.010569+00:00",
  "openapi_operations": [{"method": "GET", "path": "/health", "operation_id": "health_health_get", "responses": ["200"], "tags": ["health"]}],
  "route_source":       [{"file": "backend\\app\\api\\v1\\access.py", "function": "list_permissions", "method": "GET",
                          "response_model": true, "status_code": false, "tenant_context": true, "tenant_filter": true}],
  "schemas":            [{"file": "backend\\app\\schemas\\access.py", "classes": 7, "field_constraints": 2,
                          "uuid_refs": 10, "datetime_refs": 0, "decimal_refs": 0}],
  "findings":           [{"severity": "MEDIUM", "category": "AUTHORIZATION", "path": "backend\\app\\api\\v1\\tenants.py",
                          "message": "Mutating route create_tenant has no obvious authorization marker.", "evidence": "POST"}],
  "summary": {"severity_counts": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 11, "LOW": 5, "INFO": 3},
              "blocking_findings": 0, "status": "PASS_WITH_REVIEW"}
}
```

Current report (regenerated 2026-10-03T11:31:17 UTC): 600 operations, 597 route functions, 59 schema modules, 53 findings (23 medium, 27 low, 3 info). Method distribution across both inventories: 617 GET, 394 POST, 152 PATCH, 28 PUT, 6 DELETE. The previous report (2026-10-02T19:23:26 UTC) had 470 operations, 467 route functions, 55 schema modules, 19 findings and no DELETE route.

---

## 7. Generator verification sequence (`scripts/P054.ps1`)

After writing its seven files the script runs, stopping the overall result (not the sequence) on any failure:

1. `npx tsc --noEmit` (cwd `frontend/`).
2. Frontend corruption scan (regexes `^\s*/api/`, `=\s*#`, `https?:/(?!/)` over `frontend/src/**/*.ts(x)`).
3. `python -c "import app.main"` (cwd `backend/`; interpreter `backend\.venv\Scripts\python.exe` if present, else `python`).
4. `python -m alembic upgrade head`.
5. `python -m pytest tests/test_api_contract_hardening.py tests/test_validation_contracts.py`.
6. `python <repo>/scripts/audit/api_contract_audit.py` (cwd `backend/`).
7. Existence of both report files.

Any failure prints `PR-054 APPLIED WITH VERIFICATION FAILURES` and exits 1; success prints the review path and "HIGH/CRITICAL findings should be fixed before release." The embedded runner in the script predates the `audit_rules` import (it reports the three exempt modules as HIGH), so re-running the script regresses the working-tree runner.

---

## 8. Validation and business rules actually enforced

The runner enforces nothing at request time. It is a build-time inspector; the rules it applies are those in §4–§5. The request-time contract it checks for is implemented elsewhere: Pydantic schemas (`backend/app/schemas/`), `get_current_user` / `get_tenant_context` dependencies, per-module `require_admin`, and the exception handlers in `backend/app/core/exceptions.py`.

---

## 9. Authorization and audit recording

- The runner needs no credentials and performs no authenticated call.
- It writes no audit row; the reports in git are its only record. There is no central audit-log service in the codebase (`backend/app/audit/*` are placeholders), so no module could record "audit executed" even if required.

---

## 10. Error handling in the runner

- OpenAPI failure is converted to a CRITICAL finding, not an exception, so a report is always produced.
- A `SyntaxError` in a router or schema file propagates (`ast.parse` is not guarded) and aborts the run without a report; PR-060 then sees a stale or missing file.
- `summary()` tolerates an unknown severity via `counts.get(..., 0) + 1`, but `final_release_gate.py` maps unrecognised severities to HIGH when aggregating.

---

## 11. Target-state items not yet built

| Item | Status |
| --- | --- |
| Per-route authorization check using `audit_rules._dependency_names` (accept `get_current_user` for user-scoped modules, require an admin dependency or guard call for admin mutations) | Planned |
| `RESPONSE_MODEL` exception for `status_code=204` and for routes returning `Response` / `StreamingResponse` | Planned |
| Inventory and rules applied to `*_router` routes (reuse `audit_rules.route_functions`) | Planned |
| `DUPLICATE_ROUTE` computed from `app.routes` (method set × path), not from `schema["paths"]` | Planned |
| `REQUEST_VALIDATION`: path parameters named `*_id` typed `UUID`; `str` fields in `*Create` / `*Update` schemas carrying `max_length` when the model column has a length | Planned |
| `ERROR_CONTRACT`: handlers that return a `JSONResponse` with a non-2xx status and no `error` object (`readiness` today) | Planned |
| Non-zero exit code when `status == BLOCKED`, for CI use | Planned |
| Unit tests for the runner's own rules (currently only the file's existence and function names are tested) | Planned |
| Service layer, repository, events, workers | Not applicable to an audit batch |
