# PR-042-ai-form-checker — TESTING.md

## 1. Purpose

Inventory of the tests that exercise the AI Form Checker module, the coverage they do not provide, the tests required before acceptance, the commands to run them and a manual smoke script. **Nothing was executed in this review**; the inventory is from reading the test files in the working tree on 2026-10-03.

---

## 2. Test inventory (as built)

### 2.1 `backend/tests/test_ai_form_checker_models.py` (model construction, no database)

| Test | Asserts |
| --- | --- |
| `test_ai_form_check_job_is_tenant_scoped` | `AiFormCheckJob(tenant_id=…, form_code="AOC-4").tenant_id` equals the given UUID |
| `test_ai_form_check_issue_links_job` | `AiFormCheckIssue(tenant_id, job_id, severity="ERROR", issue_message=…).job_id` equals the given UUID |
| `test_ai_form_check_history_links_job` | `AiFormCheckHistory(tenant_id, job_id, event_type="FORM_CHECK_CREATED").job_id` equals the given UUID |

These prove the classes instantiate with the expected attribute names. They do not touch the database, the migration, defaults (`QUEUED`, `WARNING`, `OPEN` are Python-side defaults applied at flush) or the router.

### 2.2 `backend/tests/test_mca_slice_endpoints.py` (handler called directly against a `FakeSession`)

| Test | Asserts |
| --- | --- |
| `test_ai_issue_review_decision_is_audited` | calling `update_issue(issue_id, AiFormCheckIssueUpdate(status="ignored", override_reason="Not applicable to OPC"), db=FakeSession, context=owner)` uppercases to `IGNORED`, sets `reviewer_reference` to the context user's `full_name` ("Asha Rao"), adds exactly one `AiFormCheckHistory` with `(event_type, from_status, to_status) == ("ISSUE_REVIEWED", "OPEN", "IGNORED")` and `notes == "Not applicable to OPC"` |

Note: the test deliberately uses `ignored`, which is outside the specified issue-status vocabulary; the handler accepts it because no vocabulary is enforced. If `REQ-AFC-BE-005` is implemented this test must change to `DISMISSED` or `OVERRIDDEN`. Whether the test currently passes was not checked in this review.

### 2.3 `backend/tests/test_cross_module_reference_conventions.py`

| Test | Relevance |
| --- | --- |
| `test_entity_reference_is_present_in_key_models` | reads `backend/app/models/ai_form_check_job.py` as text and asserts it contains `entity_id` |

### 2.4 Frontend

No unit test references `AiFormCheckerDashboardPage`, `AiFormCheckReviewPage` or `aiFormChecker.ts` (`frontend/src/App.test.tsx` checked).

| File | Test | Asserts |
| --- | --- | --- |
| `frontend/e2e/pr053-critical-navigation.spec.ts` | `loads #ai-form-checker` (one of the generated `loads ${route}` tests) | after `page.goto('/#ai-form-checker')` the body is visible and does not contain "Application error" |

The e2e test covers only the dashboard hash, not the review page or any action. `frontend/playwright.config.ts` is an empty `defineConfig({})` (no `baseURL` or `webServer`), so the spec needs configuration before it can run.

### 2.5 Generator-era verification (historical, not evidence)

`scripts/P042.ps1` ran `npx tsc --noEmit`, a frontend corruption scan, `python -c "import app.main"`, `alembic upgrade head` and `pytest tests/test_ai_form_checker_models.py` when the batch was generated. Those results are not recorded in the repository and are not evidence for the current working tree.

---

## 3. Coverage gaps

1. No HTTP-level test for any of the nine routes (status codes, response shapes, upper-casing, filters).
2. No tenant-isolation test (tenant B reading / patching tenant A's job or issue; cross-tenant `entity_id` → 400).
3. No authorization test (`member` → 403 on the five mutations; `owner` / `admin` / `superuser` allowed).
4. No test of `create_job` history (`FORM_CHECK_CREATED`) or `update_job` history (`FORM_CHECK_STATUS_CHANGED`; no row when status unchanged).
5. No test that `list_issues` filters by `severity` / `status` or of its ordering.
6. No migration test (`alembic upgrade head` / `downgrade -1`) in the suite.
7. No frontend unit test; the only e2e coverage is the PR-053 page-load smoke for `#ai-form-checker`. The review actions (Accept / Resolve / Override / Complete Review) are untested.
8. Nothing tests the (absent) AI execution — expected, since it does not exist.

---

## 4. Required tests for acceptance (`Planned`)

| Proposed file | Tests |
| --- | --- |
| `backend/tests/test_ai_form_checker_api.py` | create job 201 + history row; create without `form_code` 422; `entity_id` of another tenant 400; list filters (`status=queued`, `form_code=aoc-4`, `q`); get 404 for other tenant; patch status → `FORM_CHECK_STATUS_CHANGED`; patch without status change → no history; create issue 201 with upper-cased `validation_type`; list issues with `severity` filter; patch issue status → `ISSUE_REVIEWED` and reviewer auto-fill; create history 201 |
| `backend/tests/test_ai_form_checker_tenant_isolation.py` | every GET / PATCH with a second tenant header returns 404; issue under tenant A job cannot be created with tenant B header |
| `backend/tests/test_ai_form_checker_authorization.py` | `member` → 403 on routes 2, 4, 6, 7, 9; reads allowed; superuser without membership allowed |
| `backend/tests/test_ai_form_checker_models.py` (extend) | defaults after flush; `__tablename__` values; FK targets and `ondelete` from `__table__` |
| `frontend/src/pages/ai-form-checker/*.test.tsx` | dashboard renders the four cards from mocked `listAiFormCheckJobs`; form-code link changes hash; review page renders findings and history; Accept / Mark Resolved / Override call `reviewAiFormCheckIssue` with `ACCEPTED` / `RESOLVED` / `OVERRIDDEN`; Override OK disabled below 5 characters; Complete Review disabled while a finding is open |
| `frontend/e2e/pr042-ai-form-checker.spec.ts` | sidebar → dashboard → review page round trip against a seeded job, including one override and Complete Review |

When the status vocabulary, derived counts and review actions are built, add tests for 422 on unknown status, count recomputation after issue writes, and the Accept / Override / Dismiss UI flows.

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_ai_form_checker_models.py -q
cd backend && python -m pytest tests/test_mca_slice_endpoints.py -q -k ai_issue_review
cd backend && python -m pytest tests/test_cross_module_reference_conventions.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

The backend suite uses `backend/tests/conftest.py` (`api_client` fixture over the real app with `raise_server_exceptions=False`). The PR-042 tests do not need a database.

---

## 6. Manual smoke script

Preconditions: backend on `http://127.0.0.1:8010`, frontend on `http://localhost:5190`, an `owner` token `$TOKEN`, tenant `$TENANT`, an entity `$ENTITY` of that tenant.

1. `POST /api/v1/ai-form-check/jobs` `{"form_code":"pas-3","entity_id":"$ENTITY","form_instance_reference":"PAS3-2026-001","provider_name":"generic","model_name":"model-x","ruleset_version":"2026.1","schema_version":"V3.2","prompt_version":"fc-1"}` → 201, `form_code` `PAS-3`, `status` `QUEUED`.
2. `GET …/jobs/{id}/history` → one `FORM_CHECK_CREATED`.
3. `POST …/jobs/{id}/issues` with a `critical` `master_data` issue and a `warning` `date_consistency` issue → 201 each.
4. `GET …/jobs/{id}/issues?severity=critical` → one row.
5. `PATCH …/jobs/{id}` `{"status":"review_required","total_issues":2,"critical_count":1,"warning_count":1}` → `REVIEW_REQUIRED`; history now has `FORM_CHECK_STATUS_CHANGED`.
6. `PATCH /api/v1/ai-form-check/issues/{issue_id}` `{"status":"overridden","override_reason":"Confirmed with client"}` → `OVERRIDDEN`, `reviewer_reference` = your name; history has `ISSUE_REVIEWED`.
7. Repeat step 1 with a `member` token → 403; repeat `GET …/jobs/{id}` with another tenant's header → 404.
8. Open `#ai-form-checker`: cards show Form Checks 1, Awaiting Review 1, Critical Findings 1; click the form code → `#ai-form-checker/{id}` shows the job details, two findings (one already `OVERRIDDEN`), Findings by Severity and Check Coverage bars, and Review History.
9. On the review page select the open `WARNING` finding and click Mark Resolved → status `RESOLVED`, a new history entry; Complete Review becomes enabled; click it → `review_status` `REVIEWED`, and `GET …/jobs/{id}/history` shows no row for that change (known gap).
10. Compare with `specs/mockscreens/06-mca-roc/6.1 ai-form-checker.png` and note the missing actions and panels (expected).

---

## 7. Test data needs

- Two tenants, each with an `owner` and a `member` user (PR-003 / PR-004 fixtures or `backend/scripts/create_tenant.py`, `create_admin.py`).
- One `entities` row per tenant (`PR-006`).
- Sample issues covering all four severities and `validation_type` values `MISSING_FIELD`, `MASTER_DATA`, `PRIOR_FY`, `ATTACHMENT`, `DATE_CONSISTENCY`, `DIN`, `SIGNATORY`, `CAPITAL` (proposed set; free text today).
- For future adapter tests: a recorded provider response fixture under `backend/tests/fixtures/` (folder holds only `.gitkeep` today) so tests never call a live provider.

Nothing in this document was executed; all statements are from static reading.
