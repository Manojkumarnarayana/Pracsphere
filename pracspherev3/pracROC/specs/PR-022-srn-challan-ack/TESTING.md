# PR-022-srn-challan-ack — TESTING.md

## 1. Purpose

This document lists the automated tests that exist for **PR-022 — SRN / Challan / Acknowledgement**, what they prove, where coverage is missing, and which tests acceptance requires. Nothing was executed in this review; every statement about a test is taken from reading its source. Separately, on 2026-10-03 the team ran `backend/tests/test_filing_reference_evidence_immutability.py` (six tests) and the existing filing evidence tests (`backend/tests/test_filing_evidence_immutability.py`), which passed. A first full backend suite run that day had one failure unrelated to this batch (`tests/test_audit_rules.py::test_api_modules_issue_no_query_per_loop_iteration`, a loop query in `company_master.py`); after the team fixed it, the full backend suite ran with 710 passed and 0 failed.

---

## 2. Test inventory as built

### Backend — `backend/tests/test_filing_reference_models.py`

Model-construction tests. No database, no HTTP.

| Test | Asserts |
|---|---|
| `test_filing_reference_is_tenant_scoped` | A `FilingReference(tenant_id=..., filing_id=...)` keeps the given `tenant_id` |
| `test_filing_reference_links_filing` | The instance keeps the given `filing_id` |
| `test_reference_history_links_reference` | A `FilingReferenceHistory(..., event_type="STATUS_CHANGED")` keeps the given `filing_reference_id` |

These prove only that the mapped classes accept their constructor arguments.

### Backend — `backend/tests/test_filing_reference_evidence_immutability.py`

Calls `update_filing_reference` and `mirror_evidence_to_filing` directly with a `FakeSession` that returns the reference and then the filing; no database, no HTTP. Context role `owner`.

| Test | Asserts |
|---|---|
| `test_recorded_srn_on_reference_cannot_be_replaced` | `PATCH` with a different `srn` raises 409 whose detail names `srn`; reference and filing keep the original SRN; nothing committed |
| `test_recorded_acknowledgement_cannot_be_cleared` | `acknowledgement_number=None` on a recorded value raises 409; the value is kept |
| `test_first_challan_is_recorded_with_history_and_mirrored` | Filling an empty `challan_number` sets it on the reference and the filing and adds exactly one `EVIDENCE_RECORDED` history row carrying the challan |
| `test_reference_does_not_overwrite_filing_evidence` | A reference's new SRN is stored on the reference while the filing keeps its existing SRN |
| `test_status_change_with_same_evidence_is_allowed` | Re-sending the recorded SRN with `filing_status="approved"` succeeds and writes one `STATUS_CHANGED` row with `to_status == "APPROVED"` |
| `test_mirror_fills_only_empty_filing_fields` | `mirror_evidence_to_filing` fills the empty `challan_number` and leaves the filing's existing `srn` and `acknowledgement_number` |

### Backend — `backend/tests/test_mca_slice_endpoints.py` (read on 2026-10-03; added by in-flight PR-021 / MCA work)

Router functions are called directly with a `FakeSession`; no database. The tests that touch PR-022 tables:

| Test | Asserts |
|---|---|
| `test_filing_register_joins_context_and_is_tenant_scoped` | `list_filing_register` fills `latest_reference_id`, `payment_status`, `approval_status` from the latest `FilingReference` and issue counts; every statement filters on `tenant_id` with the caller's tenant |
| `test_filing_register_skips_lookups_when_there_are_no_filings` | Only one query runs when the tenant has no filings |
| `test_resubmit_appends_reference_and_history_without_overwriting_evidence` | `resubmit_filing` leaves the filing's `srn`, `challan_number`, `acknowledgement_number` unchanged; adds one `FilingReference` with `reference_type == "RESUBMISSION"` carrying the filing's SRN and the new challan; adds one `FilingReferenceHistory` and one `FilingStatusHistory` (`RESUBMITTED`); commits |
| `test_resubmit_is_blocked_while_issues_are_open` | 409 and nothing added when open issues exist |
| `test_resubmit_rejects_a_filing_that_is_not_awaiting_resubmission` | 409 for an `APPROVED` filing without a due date |
| `test_resubmit_requires_admin_role` | 403 for role `member` before any query |

The remaining tests in that file cover annual-filing tracking, form validation, DSC usage and AI review and are outside this batch.

### Frontend — `frontend/src/app/navigation.test.ts`

| Test | Asserts |
|---|---|
| `uses detail prefixes that have no sidebar entry of their own` | `resolveActiveNav('#filing-references/abc')?.group.key === 'mca'` |

`frontend/src/App.test.tsx` renders the login screen only. `frontend/e2e/pr053-*.spec.ts` do not visit any PR-022 route.

### Shared fixtures

`backend/tests/conftest.py` provides `api_client`, a `TestClient(app, raise_server_exceptions=False)` with dependency overrides restored after each test. No PR-022 test uses it yet.

---

## 3. Coverage gaps

1. No test calls the routes in `backend/app/api/v1/filing_references.py` over HTTP; only `update_filing_reference` and `mirror_evidence_to_filing` are called directly. `create_filing_reference`, the three list handlers, `get_filing_reference` and `create_reference_history` have no test.
2. No test proves tenant isolation for references or history (foreign-tenant filing or reference id → 404; register list excludes other tenants).
3. No test proves the role check on `create_filing_reference`, `update_filing_reference`, `create_reference_history`.
4. No test covers the mirror on create, the `REFERENCE_CREATED` history row written by this router, or the register search and filters.
5. The write-once tests use a fake session; no test proves the 409 body shape (`error.code == "conflict"`) through the HTTP stack.
6. No test for the `null`-status `PATCH` edge case.
7. No frontend test renders `SrnDetailsPage` in any state.
8. No end-to-end test opens `#filing-references/<id>`.

---

## 4. Required tests for acceptance

All `Planned`. Names are proposals.

### API — `backend/tests/test_filing_references_api.py`

- `test_create_reference_returns_201_and_history_row`
- `test_create_reference_fills_only_empty_filing_identifiers`
- `test_create_reference_unknown_filing_404`
- `test_list_references_newest_first`
- `test_register_list_search_and_filters`
- `test_register_list_entity_filter_is_tenant_bound`
- `test_update_status_writes_status_changed_with_previous_status`
- `test_update_other_fields_writes_no_history` (documents current behaviour until REQ-SRN-BE-007 is built)
- `test_patch_recorded_srn_returns_409_conflict_body` (HTTP-level counterpart of the existing direct-call test)
- `test_update_null_status_is_rejected_422` (fails until REQ-SRN-BE-016 is built)
- `test_history_append_upper_cases_event_type`
- `test_no_delete_routes_exist` (assert on `app.routes`)

### Tenant isolation — `backend/tests/test_filing_references_tenant_isolation.py`

- `test_reference_of_other_tenant_is_404_on_get_patch_history`
- `test_filing_of_other_tenant_is_404_on_list_and_create`
- `test_register_list_returns_only_caller_tenant`

### Authorization

- `test_member_cannot_create_update_or_append_history` (403 with detail `Filing reference administration permission required`)
- `test_superuser_without_membership_can_mutate`

### Evidence immutability

Write-once on `PATCH` is covered by `backend/tests/test_filing_reference_evidence_immutability.py` (section 2). Still needed once the correction flow and actor columns exist:

- `test_correction_creates_linked_reference_and_keeps_original`
- `test_history_records_actor_and_old_new_values`

### Frontend — `frontend/src/pages/filing-references/SrnDetailsPage.test.tsx`

- renders the loading skeleton;
- renders reference fields, summary cards and merged history rows from a mocked client;
- renders the retryable error alert when `getFilingReference` rejects.

### End-to-end — `frontend/e2e/`

- sign in, open `#filings`, follow the SRN link to `#filing-references/<id>`, see the "SRN Details - Filing Status" page.

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_filing_reference_models.py -q
cd backend && python -m pytest tests/test_filing_reference_evidence_immutability.py -q
cd backend && python -m pytest tests/test_mca_slice_endpoints.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

`npm run test` runs vitest (`frontend/package.json`). Playwright specs under `frontend/e2e/` need a running stack; `frontend/playwright.config.ts` is an empty `defineConfig({})`.

None of these commands was run for this document.

---

## 6. Manual smoke script

Prerequisites: API and frontend running, a tenant with an owner, a member, and one `filing_register` row.

1. As owner, `POST /api/v1/filings/{filing_id}/references` with `{"srn": "SRN-1", "challan_number": "CH-1", "payment_status": "paid"}` → 201; `payment_status` is `PAID`; `reference_type` is `PRIMARY`.
2. `GET /api/v1/filings/{filing_id}` → `srn` is `SRN-1`, `challan_number` is `CH-1` (if the filing had no values before).
3. `GET /api/v1/filing-references/{reference_id}/history` → one `REFERENCE_CREATED` row.
4. `PATCH /api/v1/filing-references/{reference_id}` with `{"filing_status": "approved", "approved_at": "<now>"}` → 200; history now has a `STATUS_CHANGED` row `SUBMITTED → APPROVED`.
5. `PATCH` with `{"srn": "SRN-2"}` → 409 with detail starting `Filing evidence is append-only` and `error.code` `conflict`; the reference still shows `SRN-1`. Then `PATCH` with `{"acknowledgement_number": "ACK-1"}` → 200 and one `EVIDENCE_RECORDED` history row.
6. `GET /api/v1/filing-references?q=SRN` → the row appears with `form_code` and `entity_id`.
7. As member, repeat step 1 → 403.
8. With a second tenant's `X-Tenant-ID`, `GET /api/v1/filing-references/{reference_id}` → 404.
9. In the browser, open `#filing-references/{reference_id}` → "SRN Details - Filing Status" with SRN `SRN-1`, four summary cards, status tags and the history table; sidebar highlights MCA / ROC. Reach the same page from the SRN link in `#filings` and from the "SRN / Challans" card on `#mca`.
10. Open `#filing-references/00000000-0000-0000-0000-000000000000` → error alert "Could not load filing reference." with Retry.

---

## 7. Test data needs

- Two tenants, each with an owner and a plain member (`tenant_memberships.role`).
- One entity and one `filing_register` row per tenant (`filing_category`, `form_code` required).
- A filing in `RESUBMISSION_REQUIRED` with a `resubmission_due_at` for the `resubmit_filing` path, plus one open and one resolved `filing_resubmission_issues` row.
- Reference rows covering: no SRN; SRN only; SRN with paid challan; approved; resubmission; the same SRN on two references (to exercise the duplicate gap).
- No real MCA data is needed; identifiers are opaque strings to this module.
