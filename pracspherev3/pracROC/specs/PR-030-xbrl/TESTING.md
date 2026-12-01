# PR-030-xbrl — TESTING.md

## 1. Purpose

This document inventories the tests that exist for the XBRL module, states what each asserts, lists the coverage gaps and the tests required for acceptance, and gives the commands and manual smoke script. Nothing was executed in this review; presence and content were verified by reading the files on 2026-10-03.

---

## 2. Test inventory as built

### 2.1 `backend/tests/test_xbrl_models.py` (3 tests, model construction only)

| Test | Asserts |
|---|---|
| `test_xbrl_workspace_is_tenant_scoped` | `XbrlWorkspace(tenant_id=..., entity_id=..., financial_year_id=...)` keeps the given `tenant_id` |
| `test_xbrl_fact_links_workspace` | `XbrlFactMapping(..., source_label="Revenue")` keeps the given `workspace_id` |
| `test_xbrl_history_links_workspace` | `XbrlHistory(..., event_type="STATUS_CHANGED")` keeps the given `workspace_id` |

No database session is used. `XbrlValidationRun` and `XbrlValidationResult` have no model test.

### 2.2 `backend/tests/test_compliance_xbrl_validation.py` (15 tests)

Infrastructure: `FakeResult` / `FakeDb` (queued `execute()` results, recorded statements and added rows, `add` assigning an id when missing, `flush` and `refresh` no-ops, `commit` setting a `committed` flag), `make_context(role)` building a real `TenantContext` around `SimpleNamespace` tenant and user, `make_workspace()`, `make_fact(**overrides)` with a clean mapped fact as the default, and `codes(outcome)`.

Validation rules (`services/xbrl/validation.py`):

| Test | Asserts |
|---|---|
| `test_parse_number_handles_indian_grouping_and_brackets` | `"1,49,43,320"` → 14943320, `"(9,804)"` → −9804, `"n/a"` and `""` → `None` |
| `test_clean_mapped_fact_passes_every_check` | No findings, status `PASSED`, `checks_run == passed_count == 8` |
| `test_unmapped_line_is_a_warning_not_an_error` | Only `MAPPING_PRESENT`; status `WARNINGS`; zero errors |
| `test_suggested_mapping_is_flagged_for_human_review` | `SUGGESTED` + `AI_SUGGESTED` yields only `MAPPING_REVIEWED` with fact severity `WARNING` |
| `test_mapped_fact_without_value_context_or_unit_fails` | Three prepared facts yield exactly `CONCEPT_FORMAT`, `CONTEXT_PRESENT`, `NUMERIC_VALUE`, `UNIT_PRESENT`, `VALUE_PRESENT`; status `FAILED` |
| `test_same_concept_and_context_with_different_values_is_critical` | Two conflicting facts yield two `DUPLICATE_FACT` criticals; two identical duplicates yield none |
| `test_not_applicable_lines_are_left_out_of_the_run` | `NOT_APPLICABLE` fact gives `facts_checked == 0` and `checks_run == 0` |

Validation endpoint (`run_xbrl_validation`, `get_xbrl_validation` called directly with the fake session):

| Test | Asserts |
|---|---|
| `test_validation_run_is_stored_with_findings_and_updates_statuses` | Run carries tenant and user; counts (1 warning, 1 error, 0 critical); run status `FAILED`; result codes `{MAPPING_PRESENT, VALUE_PRESENT}` with tenant and run id; fact statuses `PASSED` / `WARNING` / `FAILED`; workspace `validation_status == "FAILED"` and counters `(3, 2, 1)`; `VALIDATION_RUN` history; committed; report mirrors the run |
| `test_validation_queries_are_scoped_to_the_callers_tenant` | Every compiled statement contains `tenant_id` and the caller's tenant id in its parameters |
| `test_validation_requires_xbrl_admin` | Role `member` → `HTTPException` 403 before any statement |
| `test_validation_report_is_empty_before_the_first_run` | `run is None`, `results == []` |

Human review (`create_xbrl_fact`, `update_xbrl_fact`):

| Test | Asserts |
|---|---|
| `test_automated_source_cannot_create_an_accepted_mapping` | `mapping_source="ai_suggested"` + `mapping_status="mapped"` stored as `SUGGESTED` with no reviewer |
| `test_accepting_a_suggestion_records_the_reviewer_and_history` | `PATCH mapping_status="mapped"` → `MAPPED`, reviewer and time set, `validation_status` reset to `NOT_RUN`, `FACT_MAPPING_ACCEPTED` history, workspace `mapped_facts == 1` and `COMPLETED` |
| `test_clearing_a_mapping_returns_the_line_to_unmapped` | `taxonomy_element=None` → `UNMAPPED`, reviewer cleared, `FACT_MAPPING_CLEARED`, `mapped_facts == 0` |
| `test_validation_status_cannot_be_set_by_hand` | `validation_status="PASSED"` ignored while `notes` is applied |

### 2.3 Other references

`backend/tests/test_mca_slice_endpoints.py` sets `xbrl_applicable` / `xbrl_status` on an annual-filing workspace (PR-019); it does not touch this module. No frontend test references XBRL (`frontend/src/App.test.tsx`, `frontend/e2e/pr053-*.spec.ts`).

---

## 3. Coverage gaps

1. No test runs the routes over HTTP (`TestClient`) or against PostgreSQL; `FakeDb` bypasses SQL, constraints, cascades and the 409 path.
2. Untested handlers: `list_xbrl` filters, `create_xbrl` (entity / financial-year checks, 409, `WORKSPACE_CREATED`), `update_xbrl` (status upper-casing, `WORKSPACE_STATUS_CHANGED`, explicit null), `list_validation_runs` (`limit` bounds), `list_xbrl_history`, `create_xbrl_history`.
3. Untested rules: mapped status without concept → `UNMAPPED` on create; concept typed without status → `MAPPED` / `MANUAL`; `IMPORTED` source accepted as mapped; `refresh_fact_counts` for `IN_PROGRESS`.
4. No two-tenant isolation test proving 404 on foreign ids.
5. No test for the migrations (`alembic upgrade` / `downgrade` round trip) or for the model–migration match of the five tables.
6. No frontend unit or Playwright test for `#xbrl`, `#xbrl/<id>`, `#xbrl/mapping`, `#xbrl/validation`.

---

## 4. Required tests for acceptance (Planned)

| Area | Test (proposed file) | Status |
|---|---|---|
| API | `backend/tests/api/test_xbrl_api.py`: every route with `TestClient`, success and each error status | Planned |
| Tenant isolation | `backend/tests/test_xbrl_tenant_isolation.py`: two tenants; foreign workspace / fact ids → 404; foreign entity → 400; run listing empty for foreign `workspace_id` | Planned |
| Authorization | Member role → 403 on all `POST` / `PATCH`, 200 on all `GET`; superuser without membership allowed | Planned |
| Validation | Each check triggered through the API; `validation-runs` ordering and `limit` 0 / 1001 → 422 | Planned |
| Database | Migration round trip for `0030_xbrl` and `0052_compliance_xbrl_validation`; unique constraint; `SET NULL` on fact delete keeps results | Planned |
| Frontend | Route and sidebar resolution of `#xbrl/<id>/mapping` and `#xbrl/<id>/validation` (`routes.test.tsx`, `navigation.test.ts`) | Built |
| Frontend | Vitest render tests for the four pages (data, loading, error); Playwright flow dashboard → mapping → validate | Planned |
| E2E | Create workspace → import / create facts → suggest → accept → validate → report shown → history complete | Planned |
| Target features | Taxonomy selection, instance generation, immutability of generated versions | Planned (after implementation) |

---

## 5. Commands

Not executed in this review.

```bash
cd backend && python -m pytest tests/test_xbrl_models.py -q
cd backend && python -m pytest tests/test_compliance_xbrl_validation.py -q
cd backend && python -m pytest tests -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

`scripts/runbackend.py` (repository root) migrates, runs the test suite and starts uvicorn; it needs PostgreSQL on port 5436 from `docker-compose.dev.yml`.

---

## 6. Manual smoke script

Preconditions: a tenant with an entity and a financial year; an `owner` or `admin` member token; an ordinary member token; a second tenant.

1. `POST /api/v1/xbrl` with the entity and financial year → 201; repeat → 409; with the second tenant's entity → 400.
2. `GET /api/v1/xbrl` → the workspace is listed; `GET /api/v1/xbrl?status=not_started` → listed; `?status=completed` → empty.
3. `POST .../facts` with `source_label` only → `UNMAPPED`; workspace `total_facts = 1`, `mapping_status = IN_PROGRESS`.
4. `POST .../facts` with concept, context `FY2024-25`, unit `INR`, value `1,49,43,320`, `mapping_source = AI_SUGGESTED`, `mapping_status = MAPPED` → stored `SUGGESTED`.
5. `PATCH /api/v1/xbrl/facts/{id}` with `mapping_status = MAPPED` → reviewer set; history has `FACT_MAPPING_ACCEPTED`.
6. `POST .../validate` → 201; expect `MAPPING_PRESENT` warning for the first fact, no finding for the second; workspace `validation_status = WARNINGS`.
7. `PATCH` the second fact's `fact_value` → its `validation_status` returns to `NOT_RUN`.
8. Ordinary member token: all `GET` → 200; any `POST` / `PATCH` → 403.
9. Second tenant token with the first tenant's workspace id → 404 on `GET`, `PATCH`, facts, validation and history.
10. Browser: `#xbrl` shows the workspace with company and FY names; "Open mapping" opens `#xbrl/<id>/mapping` with the line items; accept a suggestion and the reviewer and history appear; "Validate Mapping" opens `#xbrl/<id>/validation` with the new run; `#xbrl/mapping` without an id shows a workspace picker.

---

## 7. Test data needs

- Two tenants, each with one entity and one financial year of that entity; one user per role (`owner`, `member`) per tenant; one superuser.
- A fact set covering each check: unmapped line; `SUGGESTED` line; mapped line without value; mapped line without context; numeric value without unit; unit with non-numeric value; concept with a space; two facts on the same concept and context with different values; a `NOT_APPLICABLE` line.
- Sample concept names such as `in-gaap:RevenueFromOperations` are placeholders used by the existing tests, not taxonomy content shipped with PracROC.
