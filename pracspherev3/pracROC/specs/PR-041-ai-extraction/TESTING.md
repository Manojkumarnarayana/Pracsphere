# PR-041-ai-extraction — TESTING.md

## 1. Purpose

Inventory of the tests that exist for the AI extraction module, what they prove, what they do not, the
tests acceptance still needs, and the commands to run them. Nothing was executed in this review; the
inventory comes from reading the files on 2026-10-03.

---

## 2. Test Inventory as Built

### 2.1 `backend/tests/test_ai_extraction_models.py` (model construction, no database)

| Test | Asserts |
| --- | --- |
| `test_ai_extraction_job_is_tenant_scoped` | `AiExtractionJob(tenant_id, extraction_type="MCA_FORM", source_document_reference="DOC-001").tenant_id` equals the given id |
| `test_ai_extraction_field_links_job` | `AiExtractionField(tenant_id, job_id, field_key="company_name", confidence_score=Decimal("0.98")).job_id` equals the given id |
| `test_ai_extraction_history_links_job` | `AiExtractionHistory(tenant_id, job_id, event_type="EXTRACTION_STATUS_CHANGED").job_id` equals the given id |

These prove the classes import and accept the columns; they do not touch defaults, constraints or the
router.

### 2.2 `backend/tests/test_access_ai_review_and_secrets.py` (router functions with a fake session)

Shared helpers in `backend/tests/access_slice_fakes.py`: `FakeSession(results)` returns queued
results from `execute()` and records `statements`, `added`, `commits`, `rollbacks`; `make_context(role,
superuser)` builds a `TenantContext` with `SimpleNamespace` tenant / user / membership; `sql()` and
`params()` compile a statement for assertions. The extraction cases call `update_field` directly:

| Test | Asserts |
| --- | --- |
| `test_accepting_an_extracted_field_records_reviewer_and_history` | `review_status="accepted"` → field `ACCEPTED`; `reviewer_reference == str(context.user.id)`; one `AiExtractionHistory` added with the context tenant, the field's `job_id`, `event_type == "FIELD_REVIEWED"`, `(from_status, to_status) == ("PENDING", "ACCEPTED")`, `related_reference_id == str(field.id)` |
| `test_correcting_a_field_without_a_decision_writes_no_review_history` | `corrected_value` set and `review_status=None` → value stored, status stays `PENDING`, no history row |
| `test_field_review_is_tenant_scoped_and_admin_only` | empty result → 404 and the context tenant id is among the statement parameters; role `member` → 403 |

The same file also tests PR-043 / PR-044 review handlers and PR-033 / PR-046 secret masking; those
cases are outside this batch.

### 2.3 `backend/tests/test_cross_module_reference_conventions.py` (source-text check)

`test_entity_reference_is_present_in_key_models` reads `backend/app/models/ai_extraction_job.py` (among
other model files) as text and asserts it contains `entity_id`. It does not import the model or touch
the router.

### 2.4 Frontend

`frontend/src/App.test.tsx` contains no case for `#ai-extraction`. The only browser-level coverage is
the PR-053 Playwright spec `frontend/e2e/pr053-critical-navigation.spec.ts`, whose `routes` list includes
`#ai-extraction`: the generated `loads #ai-extraction` test opens the hash and asserts the body is
visible and does not contain `Application error`. It does not open `#ai-extraction/<id>` or check any
data, and `frontend/playwright.config.ts` is an empty `defineConfig({})`.

---

## 3. Coverage Gaps

- No HTTP-level test (TestClient) for any of the nine routes; status codes 400 / 403 / 404 / 409 / 422
  are asserted only for `update_field` (403 / 404) and only by calling the function.
- No test for `create_job` entity validation, `EXTRACTION_JOB_CREATED`, `update_job`'s
  `EXTRACTION_STATUS_CHANGED`, the 409 duplicate key path, list filters or ordering.
- No test that `confidence_score` outside 0–1 is rejected.
- No migration test (upgrade / downgrade / drift) — the model-vs-migration index drift would be caught
  by an autogenerate comparison.
- No two-tenant isolation test with real rows.
- No frontend render test and no e2e test beyond the PR-053 navigation smoke of `#ai-extraction`.

---

## 4. Required Tests for Acceptance (Planned)

| Area | Test (proposed name) | Checks |
| --- | --- | --- |
| API | `tests/test_ai_extraction_api.py::test_create_job_requires_admin` | member → 403; admin → 201 with `QUEUED` / `PENDING` |
| API | `…::test_create_job_rejects_foreign_entity` | entity of another tenant → 400 `Invalid entity` |
| API | `…::test_create_job_writes_created_history` | one `EXTRACTION_JOB_CREATED` row |
| API | `…::test_update_job_status_writes_history` | `queued → extracted` row with from / to |
| API | `…::test_update_job_review_status_writes_history` | currently fails: no row (target behaviour) |
| API | `…::test_duplicate_field_key_conflicts` | second POST → 409 |
| API | `…::test_confidence_out_of_range_rejected` | 1.5 and −0.1 → 422 |
| API | `…::test_list_jobs_filters` | `status`, `review_status`, `extraction_type`, `q`, `entity_id` |
| API | `…::test_list_endpoints_paginate` | `limit` / `offset` honoured (target) |
| Tenancy | `tests/test_ai_extraction_tenant_isolation.py` | two tenants, two jobs; each sees only its own; foreign job / field ids → 404 |
| Authorization | `…::test_member_cannot_review` over HTTP | 403 with the module `detail` |
| Validation | `…::test_invalid_status_rejected` | target: 422 for unknown vocabulary |
| Review rule | `…::test_extracted_value_cannot_change` | body with `extracted_value` ignored |
| Review rule | `…::test_job_cannot_approve_with_pending_fields` | target |
| Migration | `tests/test_migration_0041.py` | upgrade creates tables / indexes; downgrade removes; no drift |
| Frontend | `AiExtractionDashboardPage.test.tsx` | renders cards and rows from a mocked client; row click sets hash |
| Frontend | `AiExtractionReviewPage.test.tsx` | renders fields with review tags, average confidence |
| E2E | `frontend/e2e/pr041-extraction-review.spec.ts` | create job + field via API, open review page, (target) accept a field and see history |

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_ai_extraction_models.py -q
cd backend && python -m pytest tests/test_access_ai_review_and_secrets.py -q -k field
cd backend && python -m pytest tests/test_cross_module_reference_conventions.py -q
cd backend && python -m pytest tests/test_access_ai_review_and_secrets.py -q
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

None of these commands was run for this document.

---

## 6. Manual Smoke Script

1. Log in as a tenant `owner`; note the access token and tenant id.
2. `POST /api/v1/ai-extraction/jobs` with `{"extraction_type": "certificate", "source_document_reference": "DOC-001", "schema_version": "v1", "prompt_version": "v1"}` → 201, `extraction_type` `CERTIFICATE`.
3. `GET …/jobs/{id}/history` → one `EXTRACTION_JOB_CREATED`.
4. `POST …/jobs/{id}/fields` three times (`cin`, `company_name`, `date_of_incorporation`) with
   confidences 0.97, 0.91, 0.72; repeat `cin` → 409.
5. `PATCH …/fields/{cin id}` `{"review_status": "accepted"}`; `PATCH …/fields/{date id}`
   `{"review_status": "corrected", "corrected_value": "2024-03-25"}`; `PATCH …/fields/{name id}`
   `{"review_status": "rejected", "reviewer_notes": "OCR noise"}`.
6. `GET …/history` → three `FIELD_REVIEWED` rows with `related_reference_type: FIELD`.
7. `PATCH …/jobs/{id}` `{"status": "extracted"}` then `{"status": "review_required"}` → two
   `EXTRACTION_STATUS_CHANGED` rows.
8. Open `#ai-extraction`: the job appears; Review Required counts it. Open `#ai-extraction/<id>`:
   average confidence ≈ 87 %, three coloured review tags, history rows.
9. Switch to a tenant where the user is `member`; `PATCH …/fields/{id}` → 403. As an `owner` of a
   second tenant, `PATCH` the first tenant's field id with the second tenant's header → 404.

---

## 7. Test Data Needs

- Two tenants with an `owner` each, one shared `member`.
- One `entities` row per tenant (for the entity validation case).
- Sample field sets per `extraction_type` (`CERTIFICATE`, `DIRECTOR_DETAILS`, `FINANCIAL_STATEMENT`)
  with mixed confidences spanning the High / Medium / Low bands of the mock screen.
- No real documents or provider credentials are needed; the module performs no extraction.
