# PR-053-integration-e2e-hardening — BACKEND.md

## 1. Purpose

This document describes the backend-side artefacts of **PR-053 — Integration & End-to-End Hardening** as built: the audit runner `scripts/audit/integration_e2e_audit.py` function by function, the two pytest files, and the verification block of the generator `scripts/P053.ps1`. PR-053 adds no model, schema, router, service, repository, worker or migration to `backend/app/`. Where a reader might expect those, the section says so.

---

## 2. Module layout

```text
scripts/
  P053.ps1                                   generator: writes the files below, then verifies
  audit/
    integration_e2e_audit.py                 the PR-053 runner (437 lines, stdlib only)
    audit_rules.py                           shared syntax-tree rules — NOT used by PR-053
    final_release_gate.py                    PR-060 gate that consumes pr053-integration-e2e.json
backend/
  tests/
    test_integration_hardening.py            3 tests (module inventory, 0051 chain, tenant markers)
    test_cross_module_reference_conventions.py  2 tests (entity_id / reference substrings)
    test_frontend_route_hygiene.py           3 tests — written by scripts/P058.ps1, not PR-053
docs/
  audits/
    pr053-integration-e2e.json               machine-readable report
    pr053-integration-e2e.md                 human-readable report
```

The working-tree runner differs from the copy embedded in `scripts/P053.ps1`: on 2026-10-03 its `BACKEND_MODULES` was corrected (`filing_references.py` instead of `filing_register.py` and `srn.py`, with an explanatory comment) and flows 3 and 4 were changed to name `filings.py` and `filing_references.py`. The rest of the file matches the generator copy. Re-running the generator would restore the uncorrected lists.

---

## 3. Models, schemas, repositories, services

None added. The audit reads `backend/app/models/*.py` names (eleven expected) and `backend/app/api/v1/*.py` names (thirty-one expected) and opens router files only to search for three substrings. It does not import `app.main`; that is done separately by the generator (`python -c "import app.main"`).

---

## 4. The audit runner, function by function

### 4.1 Paths and constants

```python
ROOT = Path(__file__).resolve().parents[2]      # repository root
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
API = BACKEND / "app" / "api" / "v1"
MODELS = BACKEND / "app" / "models"
MIGRATIONS = BACKEND / "migrations" / "versions"
OUTPUT = ROOT / "docs" / "audits"
```

`BACKEND_MODULES` (31 names), `FRONTEND_ROUTE_MARKERS` (17 hashes) and `FLOW_REQUIREMENTS` (10 dicts with `flow` and `modules`) are module-level lists; the eleven expected model names are a local list inside `check_model_references()`. Full contents are in [SPEC.md](SPEC.md) §5.1.

### 4.2 `add(findings, severity, category, message, evidence=None)`

Appends `{"severity", "category", "message", "evidence"}` to the shared list. Only `check_flows()` passes evidence.

### 4.3 `check_backend_modules(findings) -> list[row]`

For each name in `BACKEND_MODULES`:

1. `exists = (API / name).exists()`. If false → `HIGH BACKEND_MODULE` "Critical backend API module missing: {name}".
2. If it exists, `text = path.read_text(encoding="utf-8-sig")`, then
   `row["tenant_context"] = "get_tenant_context" in text`,
   `row["tenant_filter"] = "context.tenant.id" in text`.
3. If `"@router." in text` and not `tenant_context` → `HIGH TENANT_ISOLATION` "{name} exposes routes without get_tenant_context."
4. If `"@router." in text` and not `tenant_filter` → `MEDIUM TENANT_ISOLATION` "{name} has no explicit context.tenant.id marker."

Returns one row per name (`module, exists, tenant_context, tenant_filter`) which becomes `report["backend_modules"]`. Consequences: a two-line placeholder (`companies.py`, `directors.py`) counts as present with both markers false and no finding; a router that resolves the tenant in one handler but not another still passes.

### 4.4 `check_frontend_routes(findings) -> list[row]`

If `frontend/src/App.tsx` is missing → `CRITICAL FRONTEND` and an empty list. Otherwise reads the file once and, per marker, records `{"route", "present"}`; an absent marker → `MEDIUM FRONTEND_ROUTE` "Expected route marker missing: {marker}".

### 4.5 `check_flows(findings) -> list[row]`

`module_set = {p.name for p in API.glob("*.py")}` (includes `__init__.py` and placeholders). For each flow, `missing = [m for m in modules if m not in module_set]`; `status = "PASS" if not missing else "FAIL"`; a FAIL raises `HIGH FLOW_INTEGRATION` "Flow incomplete: {flow}" with evidence `", ".join(missing)`. Returns `[{"flow", "status", "missing_modules"}]`.

### 4.6 `check_latest_migration(findings) -> bool`

Reads `MIGRATIONS / "0051_release_acceptance.py"`. Missing → `HIGH MIGRATIONS` "Expected PR-051 migration is missing.", returns `False`. If the text lacks `down_revision = "0050_prod_readiness"` → `HIGH MIGRATIONS` "PR-051 does not point to PR-050 as down_revision.", returns `False`. Otherwise `True`. It does not glob the folder, so the nine `0052_*` revisions and `0053_mockscreen_merge` present on 2026-10-03 are invisible to it.

### 4.7 `check_model_references(findings) -> list[row]`

`model_files = {p.name for p in MODELS.glob("*.py")}`; per expected name records `{"model", "present"}`; absent → `MEDIUM MODEL_INTEGRATION` "Expected integration model missing: {name}".

### 4.8 `summary(findings) -> dict`

Initialises `counts` for `CRITICAL, HIGH, MEDIUM, LOW, INFO`, increments per finding, `blocking = CRITICAL + HIGH`, returns `{"severity_counts", "blocking_findings", "status"}` with `status = "BLOCKED" if blocking else "PASS_WITH_REVIEW"`.

### 4.9 `markdown(report) -> str`

Builds the Markdown report: H1 `PracROC PR-053 Integration & End-to-End Audit`; `Generated:`; `Overall status: **…**`; `## Flow Results` (one bullet per flow, a nested `Missing:` bullet when applicable); `## Findings` (either the sentence "No blocking integration findings detected by this baseline." or, per finding, `### {severity} - {category}`, the message, and `Evidence: \`…\`` when present); `## Interpretation` with the fixed disclaimer sentence.

### 4.10 `main()`

Assembles `report = {generated_at (UTC ISO), backend_modules, frontend_routes, flows, latest_migration_ok, model_references}`, then `report["findings"]` and `report["summary"]`; `OUTPUT.mkdir(parents=True, exist_ok=True)`; writes `pr053-integration-e2e.json` (`json.dumps(report, indent=2)`) and `pr053-integration-e2e.md`; prints four lines (`Integration audit JSON:`, `Integration audit Markdown:`, `Status:`, `Severity counts:`). There is no `sys.exit`; the process exit code is 0 whatever the status.

---

## 5. Validation and business rules actually enforced

None at runtime. The audit enforces presence rules on the source tree, summarised in [SPEC.md](SPEC.md) §5.2. It performs no HTTP call, no import of application modules, no database access.

---

## 6. Authorization as built

Not applicable to the audit. For the audited routers, authorization is the module-local `require_admin(context)` pattern (membership role in `{owner, admin, superuser}`) for mutations and tenant membership for reads; the audit does not check for it (PR-052 and PR-056 do).

---

## 7. History and audit recording

The runner keeps no history; each run overwrites the two report files. `generated_at` is the only run identifier. The current report was generated `2026-10-03T08:47:21.821462+00:00` (the earlier, BLOCKED report was generated `2026-10-02T09:52:35.921621+00:00`).

---

## 8. Error handling

- Unreadable or non-UTF-8 router files would raise from `read_text` and abort the run (no try/except around file reads).
- A missing `frontend/src/App.tsx` is handled (CRITICAL finding); a missing `backend/app/api/v1/` directory would make `API.glob` return nothing and every module would be reported missing.
- The final gate fails closed on the PR-053 JSON: an unparsable file, a non-object payload or a payload without a `findings` list is replaced by a synthetic CRITICAL `REPORT_PARSE` finding (`final_release_gate.py:invalid_report`), and a missing file is listed in `missing_reports`, which makes the gate status `INCOMPLETE`. Either way a crashed PR-053 run cannot pass PR-060.

---

## 9. Tests shipped by this batch

### 9.1 `backend/tests/test_integration_hardening.py`

| Test | What it asserts |
| --- | --- |
| `test_critical_backend_modules_exist` | Fourteen files exist under `backend/app/api/v1/`: `clients, entities, compliance, filings, documents, billing, reports, automation, integrations, rbac, security, observability, production_readiness, release_acceptance` (`.py`). Does not include `filing_references.py` or 16 other names in the audit's 31-name list. |
| `test_latest_release_migration_chain` | `0051_release_acceptance.py` exists and contains `revision = "0051_release_acceptance"` and `down_revision = "0050_prod_readiness"`. |
| `test_hardening_apis_are_tenant_scoped` | `rbac.py, security.py, observability.py, production_readiness.py, release_acceptance.py` each contain `get_tenant_context` and `context.tenant.id`. |

### 9.2 `backend/tests/test_cross_module_reference_conventions.py`

| Test | What it asserts |
| --- | --- |
| `test_entity_reference_is_present_in_key_models` | For each of `billing_invoice.py, ai_extraction_job.py, ai_form_check_job.py, ai_drafting_job.py, security_event.py` that exists, `"entity_id"` appears in the text. |
| `test_reference_fields_exist_for_loose_module_coupling` | At least one of `integration_connection.py, automation_rule.py, release_acceptance.py` contains `"reference"`. |

Both files locate the repository with `Path(__file__).resolve().parents[2]` and read with `encoding="utf-8-sig"`. They need no database, no fixtures from `conftest.py` and no running server.

### 9.3 Related, owned by PR-058

`backend/tests/test_frontend_route_hygiene.py` (written by `scripts/P058.ps1`) asserts `App.tsx` exists, contains the five hardening markers (`#rbac, #security, #observability, #production-readiness, #release-acceptance`) and has no `http:/` / `https:/` single-slash corruption. It overlaps with PR-053's `check_frontend_routes()`.

---

## 10. Generator verification block (`scripts/P053.ps1`)

After writing its files the generator runs, in order, each wrapped in `Run-NativeCheck` (exit-code based) or `Run-PowerShellCheck` (exception based):

| # | Check name | Command / logic | Fails the run when |
| --- | --- | --- | --- |
| 1 | Frontend TypeScript: `npx tsc --noEmit` | in `frontend/` | non-zero exit |
| 2 | Frontend corruption scan | PowerShell loop over `frontend/src/**/*.ts,*.tsx`; flags lines matching `^\s*/api/`, `=\s*#`, `https?:/(?!/)` | any match |
| 3 | Backend import | `<python> -c "import app.main"` in `backend/` | non-zero exit |
| 4 | Alembic upgrade head | `<python> -m alembic upgrade head` in `backend/` | non-zero exit |
| 5 | PR-053 integration hardening tests | `<python> -m pytest tests/test_integration_hardening.py tests/test_cross_module_reference_conventions.py` | non-zero exit |
| 6 | Integration & E2E source audit | `<python> scripts/audit/integration_e2e_audit.py` | non-zero exit — which the runner never returns, so a BLOCKED report passes this check |
| 7 | PR-053 report existence | both report files exist | either missing |
| 8 | Playwright smoke-test presence | both spec files exist; prints "They are not auto-run unless your Playwright environment is configured." | either missing |

`<python>` is `backend\.venv\Scripts\python.exe` if present, else `python`. On any failure the script prints `PR-053 APPLIED WITH VERIFICATION FAILURES` and exits 1; otherwise `PR-053 INTEGRATION HARDENING COMPLETED`, a reminder to stop stale uvicorn processes, and "Next planned batch: PR-054". None of these commands was executed in this review.

---

## 11. Target-state items not yet built

| Item | Status |
| --- | --- |
| Correct `BACKEND_MODULES` / `FLOW_REQUIREMENTS` for `filings.py` and `filing_references.py` | Done in the working-tree runner (uncommitted); Planned for the copy in `scripts/P053.ps1` |
| `check_latest_migration()` → parse all revisions, assert one head, no missing parent (PR-052's `scan_migrations()` and `audit_rules.py` already do most of this) | Planned |
| Per-route tenant-context rule from `audit_rules.py` instead of file-level substrings | Planned |
| Exclude placeholder files (no `@router.`) from satisfying flows and inventory | Planned |
| `sys.exit(1)` when `summary.status == "BLOCKED"` | Planned |
| HTTP-level cross-module test with two tenants (`backend/tests/integration/`) | Planned |
| Service layer, repositories, events, workers | Not applicable — PR-053 adds no application code |
