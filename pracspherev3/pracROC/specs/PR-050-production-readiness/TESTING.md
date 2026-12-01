# PR-050-production-readiness — TESTING.md

## 1. Purpose

Inventory of the tests that exist for the production-readiness module, what each one asserts, the
coverage gaps, and the tests required before acceptance. Nothing was executed in this review; the
inventory comes from reading the files on 2026-10-03.

---

## 2. Test inventory as built

### 2.1 `backend/tests/test_production_readiness_models.py` (4 tests)

Pure ORM construction tests; no database session, no fixtures.

| Test | Asserts |
|---|---|
| `test_assessment_is_tenant_scoped` | `ProductionReadinessAssessment(tenant_id=…, assessment_code="RC1", release_reference="2026.10.02-rc1", environment="PRODUCTION", readiness_score=Decimal("95"))` keeps the given `tenant_id` |
| `test_check_links_assessment` | `ProductionReadinessCheck(check_code="DB-MIGRATION", check_name="Database migration", category="DATABASE", …)` keeps the given `assessment_id` |
| `test_blocker_links_assessment` | `ProductionReadinessBlocker(blocker_code="BLOCK-1", title="Backup restore not tested", …)` keeps `assessment_id` |
| `test_evidence_links_assessment` | `ProductionReadinessEvidence(evidence_type="BACKUP", evidence_name="Pre-go-live backup", …)` keeps `assessment_id` |

They prove the constructors accept the documented fields. They do not exercise defaults
(`status`, `required`, `severity` are populated only on flush), constraints or the history model.

### 2.2 `backend/tests/test_production_readiness_tenant_isolation.py` (1 test)

| Test | Asserts |
|---|---|
| `test_production_readiness_api_filters_tenant` | Reads `app/api/v1/production_readiness.py` (relative to the `backend/` working directory) and asserts the five strings `ProductionReadiness{Assessment,Check,Blocker,Evidence,History}.tenant_id == context.tenant.id` occur |

Static source check. It fails if the filter expressions are renamed, not if a route forgets to use them.

### 2.3 `backend/tests/test_recent_readiness_backup_fields.py` (2 tests, written by PR-059)

| Test | Asserts |
|---|---|
| `test_production_readiness_has_evidence_and_backup_related_models` | `backend/app/models/production_readiness_evidence.py` exists and its text (read with `utf-8-sig`) contains `reference` and `checksum_reference` |
| `test_production_readiness_assessment_exists` | `backend/app/models/production_readiness_assessment.py` exists and contains `go_live_target_date` and `status` |

Resolves paths from `Path(__file__).resolve().parents[2]`, so it does not depend on the working
directory.

### 2.4 Frontend

`frontend/src/App.test.tsx` has no production-readiness case and there is no dedicated
`frontend/e2e/*readiness*` Playwright spec. The only frontend reference is the
`'#production-readiness'` entry in the `routes` list of
`frontend/e2e/pr053-critical-navigation.spec.ts` (PR-053): its generated test
`loads #production-readiness` asserts only that the page body is visible and does not contain
"Application error". The details route `#production-readiness/<id>` is not covered, and
`frontend/playwright.config.ts` is an empty `defineConfig({})`.

### 2.5 Shared fixtures

`backend/tests/conftest.py` provides `api_client` (a `TestClient(app, raise_server_exceptions=False)`
with dependency-override restore). None of the three files above uses it.

---

## 3. Coverage gaps

1. No request passes through the router: 201 / 409 / 404 / 403 / 400 / 422 paths untested.
2. No cross-tenant test with two real tenants and memberships.
3. No test of `require_admin` denying a `member`.
4. No test of history rows (`ASSESSMENT_CREATED`, `ASSESSMENT_STATUS_CHANGED`, no row when status unchanged).
5. No test of uppercasing or of the `q` / `environment` / `status` filters.
6. No test of `ProductionReadinessHistory` construction.
7. No migration test (upgrade / downgrade round trip, index names).
8. No frontend render test for the dashboard or details page; e2e coverage is limited to the
   PR-053 navigation smoke for `#production-readiness`.

---

## 4. Required tests for acceptance (Planned)

| ID | File (proposed) | Covers |
|---|---|---|
| T-PRR-API-01 | `backend/tests/test_production_readiness_api.py` | create → 201 uppercased; duplicate → 409; get / patch unknown → 404; patch status writes history; patch without status writes none |
| T-PRR-API-02 | same | child create / list for checks, blockers, evidence; ordering; 404 for foreign parent |
| T-PRR-API-03 | same | `readiness_score` 101 / −1 → 422; missing required fields → 422 |
| T-PRR-TEN-01 | `backend/tests/test_production_readiness_tenant_isolation.py` (extend) | two tenants via `api_client` with overridden `get_tenant_context`; tenant B lists are empty; tenant B get → 404 |
| T-PRR-AUTHZ-01 | `backend/tests/test_production_readiness_authz.py` | `member` → 403 on every POST / PATCH, 200 on GET; missing `X-Tenant-ID` → 400; no token → 401 |
| T-PRR-HIST-01 | models file (extend) | `ProductionReadinessHistory` construction; limit 500 behaviour |
| T-PRR-MIG-01 | `backend/tests/test_migration_0050.py` | upgrade creates five tables + `uq_prod_readiness_tenant_code` + eleven indexes; downgrade drops them |
| T-PRR-FE-01 | `frontend/src/pages/production-readiness/*.test.tsx` | dashboard renders statistics and rows from a mocked client; details renders four cards; loading text shown before data |
| T-PRR-E2E-01 | `frontend/e2e/pr050-production-readiness.spec.ts` | sidebar → dashboard → details navigation with seeded data |

Once lifecycle / scoring / maker-checker are built, add tests for refused transitions, derived score
and self-approval rejection.

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_production_readiness_models.py -q
cd backend && python -m pytest tests/test_production_readiness_tenant_isolation.py -q
cd backend && python -m pytest tests/test_recent_readiness_backup_fields.py -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

The tenant-isolation test must run with `backend/` as the working directory (relative path).
None of these commands was run for this review.

---

## 6. Manual smoke script

1. Log in as a tenant owner; note the access token and tenant id.
2. `POST /api/v1/production-readiness/assessments` with code `RC-SMOKE`, environment `staging`.
3. Repeat step 2 → expect 409.
4. `POST …/{id}/checks` category `BACKUP`, status `PASS`, `evidence_reference` `EVD-1`.
5. `POST …/{id}/evidence` type `BACKUP`, `checksum_reference` `sha256:…`.
6. `POST …/{id}/blockers` severity `HIGH`, `due_date` next week.
7. `PATCH …/{id}` `{"status": "in_progress"}` then `GET /api/v1/production-readiness/history` →
   two rows for the assessment.
8. Log in as a plain member of the same tenant → `GET` succeeds, `POST` returns 403.
9. Log in to another tenant → lists are empty; `GET …/{id}` → 404.
10. Open `#production-readiness`, search `SMOKE`, click the row, confirm the three tables populate.

---

## 7. Test data needs

- Two active tenants; per tenant one `owner` / `admin` member and one `member`.
- One assessment per environment value (`PRODUCTION`, `STAGING`) with at least one check in each
  status (`NOT_RUN`, `PASS`, `FAIL`, `WARNING`, `BLOCKED`, `WAIVED`), one open HIGH blocker, one
  `BACKUP` and one `RESTORE_TEST` evidence row with checksum.
- No seed script exists (`backend/scripts/seed.py` is a placeholder); data must be created through
  the API or SQL.
