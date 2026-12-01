# PR-052-enterprise-audit — TESTING.md

## 1. Purpose

This document inventories the tests PR-052 contributes, states what each asserts, lists the gaps, and gives the commands and a manual smoke script. It is a static inventory: no test, build, type check or audit was executed in this review (2026-10-03). pytest is configured in `backend/pyproject.toml` (`pythonpath = ["."]`, `testpaths = ["tests"]`); `backend/tests/conftest.py` defines an `api_client` fixture that neither file below uses, so both run without a database.

---

## 2. Test inventory as built

### 2.1 `backend/tests/test_enterprise_audit_baseline.py` (3 tests; written by `scripts/P052.ps1`)

| Test | Asserts |
| --- | --- |
| `test_enterprise_audit_runner_exists` | `scripts/audit/enterprise_audit.py` exists and its text contains `scan_migrations`, `scan_api`, `scan_source`, `scan_frontend` |
| `test_latest_hardening_migrations_exist` | `backend/migrations/versions/` contains `0047_enterprise_rbac.py`, `0048_audit_security.py`, `0049_observability.py`, `0050_prod_readiness.py`, `0051_release_acceptance.py` |
| `test_latest_backend_modules_exist` | `backend/app/api/v1/` contains `rbac.py`, `security.py`, `observability.py`, `production_readiness.py`, `release_acceptance.py` |

The file starts with a UTF-8 BOM (written by `Set-Content -Encoding UTF8` in Windows PowerShell); Python tolerates it.

### 2.2 `backend/tests/test_audit_rules.py` (18 tests; added with `audit_rules.py`)

Imports `audit_rules` by inserting `scripts/audit` into `sys.path`; reads live files with `utf-8-sig`.

Tenant-context exemptions:

| Test | Asserts |
| --- | --- |
| `test_only_pre_tenant_modules_are_exempt` | `TENANT_CONTEXT_EXEMPTIONS` keys are exactly `health.py`, `auth.py`, `tenants.py`; each has a `reason` and a `control` in `{NO_TENANT_DATA, USER_SCOPED}` |
| `test_tenant_data_modules_have_no_exemption` | `tenant_context_exemption()` is `None` for `clients.py`, `filings.py`, `rbac.py`, `documents.py` |
| `test_exempt_modules_meet_their_replacement_control` | for each exempt module, `tenant_context_violations(name, <live file text>)` is `[]` — a repository invariant |
| `test_every_other_route_module_resolves_tenant_context` | every live `backend/app/api/v1/*.py` containing `@router.` and not exempt contains `get_tenant_context` — a repository invariant |
| `test_health_exemption_allows_a_database_connectivity_probe` | a synthetic `health.py` with `db.execute(text("SELECT 1"))` and no model import has no violation |
| `test_health_exemption_fails_when_module_can_reach_tenant_data` | a synthetic `health.py` importing `app.models.tenant` and using `select(` yields violations mentioning both |
| `test_exemption_controls_cover_routes_on_secondary_routers` | an unauthenticated route on `admin_router` in a synthetic `tenants.py` yields exactly one violation naming `list_every_tenant` |
| `test_auth_exemption_fails_for_undeclared_unauthenticated_route` | synthetic `auth.py` with `login` (public), `list_sessions` (unauthenticated) and `me` (authenticated) yields exactly one violation naming `list_sessions` |
| `test_tenants_exemption_fails_without_authentication` | synthetic `tenants.py` route without `get_current_user` yields one violation mentioning `get_current_user` |
| `test_tenants_exemption_fails_without_membership_check` | synthetic `tenants.py` route taking `tenant_id`, authenticated, not calling `get_membership` yields one violation mentioning `get_membership` |

Loop queries (PR-057 rule, same module):

| Test | Asserts |
| --- | --- |
| `test_query_inside_for_body_is_reported` | `db.execute(` inside a `for` body → `[(6, "db.execute(")]` |
| `test_query_inside_comprehension_element_is_reported` | `db.get(` in a list-comprehension element → `[(3, "db.get(")]` |
| `test_query_used_as_the_iterable_is_not_reported` | a query as the `for` iterable or first comprehension generator → `[]` |
| `test_query_after_a_loop_is_not_reported` | a `setattr` loop followed by `db.commit()` and a later function's `db.execute` → `[]` (regression for the old text rule) |
| `test_api_modules_issue_no_query_per_loop_iteration` | `loop_queries()` is `[]` for every live `backend/app/api/v1/*.py` — a repository invariant |

Migration safety (PR-055 rule, same module):

| Test | Asserts |
| --- | --- |
| `test_drop_column_is_scoped_to_the_migration_function` | `op.drop_column` in `downgrade()` is not reported for `upgrade()` and is reported at line 7 for `downgrade()` |
| `test_drop_column_on_upgrade_is_reported` | `op.drop_column` in `upgrade()` → `[3]` |
| `test_no_migration_drops_a_column_on_upgrade` | no live `backend/migrations/versions/*.py` calls `op.drop_column` inside `upgrade()` — a repository invariant |

### 2.3 Related tests owned by other batches (not inventoried here)

`test_final_release_gate.py` (PR-060) exercises the gate that lists the PR-052 JSON in `REQUIRED_AUDITS`, using synthetic reports rather than the committed file. `test_frontend_route_hygiene.py` is written by `scripts/P058.ps1` and belongs to PR-058.

---

## 3. Coverage gaps

| Gap | Effect |
| --- | --- |
| No test executes `enterprise_audit.py` (as a module or subprocess) against a fixture tree | status derivation (`BLOCKED` / `BASELINE_PASS`), severity counting, JSON and Markdown shape are untested |
| No test for `scan_migrations()` with a tuple `down_revision` | the merge-migration misread (README Known Gap 1) is undetected |
| No test for `scan_api()` route counting on `*_router` | under-count undetected |
| No test for the authorization marker rule | false positives/negatives undetected |
| No test for `scan_source()` / `scan_frontend()` patterns on synthetic files | pattern regressions undetected |
| `test_enterprise_audit_runner_exists` checks substrings only | a runner whose scans are stubs would pass |
| The four repository-invariant tests (`test_exempt_modules_meet_their_replacement_control`, `test_every_other_route_module_resolves_tenant_context`, `test_api_modules_issue_no_query_per_loop_iteration`, `test_no_migration_drops_a_column_on_upgrade`) are the real guard rails; they run only when pytest runs | no CI |

---

## 4. Required tests for acceptance (`Planned`)

- `Planned` — `test_enterprise_audit_runner.py`: build a temporary tree with `backend/migrations/versions`, `backend/app/api/v1`, `frontend/src`, `backend/tests`; monkeypatch `ROOT`/`BACKEND`/`FRONTEND`/`API_DIR`/`MIGRATIONS`/`OUTPUT`; assert `BASELINE_PASS` on a clean tree and `BLOCKED` on a tree with one HIGH; assert JSON keys and Markdown headings.
- `Planned` — merge migration fixture (`down_revision = ("a", "b")`) yields one head and no CRITICAL once the fix lands.
- `Planned` — `scan_api()` fixture with `probe_router.get` counts 1 route.
- `Planned` — authorization fixture: a module whose mutation calls `require_admin(context)` is not flagged; one whose mutation filters by `context.user.id` is not flagged; one with neither is MEDIUM.
- `Planned` — `scan_source()` fixtures for each of the six patterns; `scan_frontend()` fixtures for the three patterns; a non-UTF-8 file is reported.
- `Planned` — exit-code test once `BLOCKED` returns non-zero.
- `Planned` — tenant-isolation, API and frontend tests for the audited modules belong to their own batches; nothing here.

---

## 5. Commands

Not executed in this review.

```bash
cd backend && python -m pytest tests/test_enterprise_audit_baseline.py -q
cd backend && python -m pytest tests/test_audit_rules.py -q
cd backend && python -m pytest tests/test_enterprise_audit_baseline.py tests/test_audit_rules.py -q

# Audit run exactly as the generator invokes it (backend venv python if present, else python)
backend/.venv/Scripts/python.exe scripts/audit/enterprise_audit.py
python scripts/audit/enterprise_audit.py

# Generator (writes files and runs all seven checks)
powershell -ExecutionPolicy Bypass -File scripts/P052.ps1

# Frontend checks the generator also runs / the house standard
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

---

## 6. Manual smoke script

1. From the repository root run `python scripts/audit/enterprise_audit.py`. Expect four console lines: `Audit JSON: …`, `Audit Markdown: …`, `Audit status: …`, `Severity counts: {...}`.
2. Open `docs/audits/pr052-enterprise-audit.md`. Confirm `Generated:` is now, `Overall status`, and that `## Inventory` numbers match the tree (`ls backend/migrations/versions/*.py | wc -l`, `ls backend/app/api/v1/*.py | wc -l`, `ls backend/tests/test_*.py | wc -l`).
3. Confirm each exempt module (`auth.py`, `health.py`, `tenants.py`) has exactly one `INFO - TENANT_ISOLATION` block and no `HIGH - TENANT_ISOLATION`.
4. For every `MEDIUM - AUTHORIZATION` block, open the module and record whether its mutations are guarded, caller-scoped, or genuinely unguarded.
5. If `Overall status` is `BLOCKED`, check whether the HIGH/CRITICAL `MIGRATIONS` findings name `0053_mockscreen_merge.py`; if so, classify as the known scanner limitation and do not treat the chain as broken until `alembic heads` (not run here) confirms a single head.
6. Run `python scripts/audit/final_release_gate.py` and confirm it reads the regenerated JSON without a `REPORT_PARSE` finding.
7. Run the two pytest files and record the summary lines.

---

## 7. Test data needs

- None for the two existing files beyond the repository itself.
- Planned runner tests need small fixture trees created in `tmp_path`: two or three migration files (linear, duplicate, merge), two API modules (tenant-scoped, exempt), one `.ts` file per corruption pattern, one `.py` file per secret pattern, and fewer than ten `test_*.py` stubs to exercise the `TESTS` rule (it fires below 10).
- No database, no tenant, no user records.
