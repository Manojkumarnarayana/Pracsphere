# PR-014-compliance-engine — TESTING.md

## 1. Purpose

This document lists the tests that exist for **PR-014 — Compliance Engine**, the gaps, and the tests required before the batch can be accepted.

**Nothing was executed in this review.** The inventory below comes from reading the test files on 2026-10-03; no statement here means a test passes.

The original batch note asked for tests of: rule tenant scope, applicability links to rule, item links to rule / entity, history links to item, and status fields store correctly. The first four exist as model-construction tests; the fifth is covered only for the `completed_date` stamp and history row written by `update_item` (section 2.2).

---

## 2. Test Inventory as Built

### 2.1 `backend/tests/test_compliance_models.py`

Four tests. Each constructs a model instance in memory and asserts one attribute. No database, no HTTP client, no fixture.

| Test function | What it constructs | What it asserts |
| --- | --- | --- |
| `test_rule_is_tenant_scoped` | `ComplianceRule(tenant_id, code="AOC4", name="AOC-4 Annual Filing", module="ANNUAL_FILING", compliance_type="ANNUAL")` | `row.tenant_id == tenant_id` |
| `test_applicability_links_rule` | `ComplianceRuleApplicability(tenant_id, rule_id, entity_type="COMPANY")` | `row.rule_id == rule_id` |
| `test_item_links_entity` | `ComplianceItem(tenant_id, entity_id, title="AOC-4", compliance_type="ANNUAL")` | `row.entity_id == entity_id` |
| `test_history_links_item` | `ComplianceItemHistory(tenant_id, compliance_item_id, event_type="STATUS_CHANGED")` | `row.compliance_item_id == item_id` |

These prove that the model classes import and accept those keyword arguments. They do not prove tenant scoping, foreign keys, defaults or any router behaviour.

### 2.2 `backend/tests/test_compliance_work_api.py` — compliance-item section

A shared file that also tests the work-task and fixed-asset routers. Its compliance section calls `compliance_api.update_item(...)` directly with a `FakeDb` (queued `execute` results, records `add` calls and executed statements) and a `TenantContext` built by `make_context`. No database and no HTTP client.

| Test function | Setup | What it asserts |
| --- | --- | --- |
| `test_completing_an_item_dates_it_and_audits_the_actor` | Admin context; item in `IN_PROGRESS`; body `ComplianceItemUpdate(status="completed")` | `completed_date` is set; the first added row is a `ComplianceItemHistory` with `event_type="STATUS_CHANGED"`, `to_status="COMPLETED"`, `changed_by_id == context.user.id` |
| `test_assigning_an_owner_outside_the_tenant_is_rejected` | Membership lookup returns nothing | `HTTPException` with status 400; `owner_user_id` unchanged |
| `test_assigning_an_owner_is_recorded_in_the_item_history` | Membership lookup returns a row | `owner_user_id` updated; added event types are exactly `["OWNER_CHANGED"]`; every executed statement contains `tenant_id` bound to the context tenant (`assert_tenant_scoped`) |

### 2.3 Tests elsewhere that touch this module

| File | Relevance |
| --- | --- |
| `backend/tests/test_integration_hardening.py` | `test_critical_backend_modules_exist` asserts that `backend/app/api/v1/compliance.py` exists |
| `frontend/e2e/pr053-critical-navigation.spec.ts` | Loads `#compliance` among other routes and checks the body is visible and does not contain "Application error" |

### 2.4 Empty locations

`backend/tests/compliance/` contains only `.gitkeep`. `frontend/tests/*` folders are empty. `docs/testing/compliance-tests.md` is the place for compliance test guidance and is maintained separately.

---

## 3. Coverage Gaps

1. No test calls any of the ten routes over HTTP; only `update_item` is called, directly, with a fake session. The rule handlers, `create_item`, the list handlers and both history handlers are untested.
2. No tenant-isolation test for rules, items or history, although other modules have `*_tenant_isolation.py` files.
3. No authorization test for `require_admin` (the three handler tests all use an admin context).
4. No validation test for invalid entity, financial year of another entity, foreign rule, over-long fields or missing required fields. Owner rejection is tested on `update_item` only, not on `create_item`.
5. Status-change history is tested for one transition (actor and `to_status`); there is no test that an unchanged status writes no row, of `from_status`, or that reopening keeps `completed_date`.
6. No test that `create_item_history` ignores `changed_by_id` from the payload.
7. No test of upper-casing or of the list filters and ordering.
8. No test of the model defaults (`UPCOMING`, `NORMAL`, `SCHEDULED`) or of the migration.
9. No engine tests, because there is no engine.
10. No component test for `ComplianceDashboardPage` or `ComplianceRulesPage`; no unit test for `frontend/src/utils/compliance.ts`.

---

## 4. Required Tests for Acceptance (Planned)

File names are proposals. `backend/tests/conftest.py` already provides an `api_client` fixture (`TestClient(app, raise_server_exceptions=False)`) that these tests can use with dependency overrides.

### 4.1 API — proposed `backend/tests/test_compliance_api.py`

| Test | Expectation | Status |
| --- | --- | --- |
| Create rule with lower-case fields | 201; code, module, type, form code, frequency, trigger type, priority upper-cased | Planned |
| List rules with `q`, `module`, `is_active` | Only matching rules, ordered by name | Planned |
| Patch rule | Only sent fields change; `code` cannot be changed | Planned |
| Get unknown rule | 404 `Compliance rule not found` | Planned |
| Create item with defaults | 201; `status == "UPCOMING"`, `priority == "NORMAL"` | Planned |
| Create item with unknown entity | 400 `Invalid entity` | Planned |
| Create item with a financial year of another entity | 400 `Invalid financial year` | Planned |
| Create item with unknown rule | 404 | Planned |
| Create item with an owner who is not an active member | 400 `Invalid owner` | Planned |
| List items with each filter | Only matching items, ordered by due date | Planned |
| Patch item status | 200; exactly one `STATUS_CHANGED` history row with correct from / to and the caller as actor | Partial (handler-level test in `test_compliance_work_api.py`; no HTTP test) |
| Patch item without status change | No history row | Planned |
| Post history with a foreign `changed_by_id` | Stored actor equals the caller | Planned |
| History list | Newest first | Planned |
| Error body | Contains `detail` and `error.code`, `error.message`, `error.request_id` | Planned |

### 4.2 Tenant isolation — proposed `backend/tests/test_compliance_tenant_isolation.py`

| Test | Expectation | Status |
| --- | --- | --- |
| Rule of tenant A read or patched under tenant B | 404 | Planned |
| Item of tenant A read, patched or history-listed under tenant B | 404 | Planned |
| Lists under tenant B | Contain no tenant A rows | Planned |
| Item under tenant B naming tenant A entity, financial year or rule | 400 / 400 / 404 | Planned |
| Missing or malformed `X-Tenant-ID` | 400 | Planned |
| Non-member | 403 `Tenant access denied` | Planned |

### 4.3 Authorization — proposed `backend/tests/test_compliance_authorization.py`

| Test | Expectation | Status |
| --- | --- | --- |
| Member (role `member`) on each `POST` and `PATCH` | 403 `Compliance administration permission required` | Planned |
| Member on each `GET` | 200 | Planned |
| Owner, admin, superuser on each mutation | 2xx | Planned |
| No token | 401 | Planned |

### 4.4 Engine — proposed `backend/tests/test_compliance_engine.py` (after the engine exists)

| Test | Expectation | Status |
| --- | --- | --- |
| Applicability by entity type, company class, listing status | Rule applied or skipped as defined | Planned |
| Generic condition operators with numeric and date facts | Typed comparison | Planned |
| Due date from basis + offset | Exact calendar date, including month-end and leap-year cases | Planned |
| Exception (extension) applied | Due date moved; source recorded | Planned |
| Generation twice | No duplicates | Planned |
| Rule version change | New items use the new version; completed items untouched | Planned |
| Inactive rule | Generates nothing | Planned |

Engine fixtures must be test rule rows with made-up offsets. Tests must not assert real statutory dates as constants in code; statutory values belong in versioned rule data that is verified against current MCA notifications.

### 4.5 Frontend

| Test | Expectation | Status |
| --- | --- | --- |
| Unit: `complianceBucket`, `isComplianceDone` | Buckets for done, overdue, due-soon (15 days), not-started and on-track inputs | Planned |
| Component: dashboard | Counters equal the mocked rows; loading, empty and error states | Planned |
| Component: rules list | Active / inactive tag | Planned |
| e2e: sign in → `#compliance` → `#compliance/rules` | Rows created through the API are visible | Planned |

---

## 5. Commands

```bash
cd backend && python -m pytest tests/test_compliance_models.py -q
cd backend && python -m pytest tests/test_compliance_work_api.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

`npm run test` runs `vitest`. `frontend/playwright.config.ts` is an empty `defineConfig({})`, so the Playwright spec needs a base URL and a running application before it can be used.

Not executed in this review.

---

## 6. Manual Smoke Script

Prerequisites: backend and frontend running, migrations applied, one tenant with an owner and a plain member, one entity with one financial year.

1. As owner, `POST /api/v1/compliance/rules` (`code`, `name`, `module`, `compliance_type`).
2. `GET /api/v1/compliance/rules?q=<part of the name>`; expect the rule.
3. `POST /api/v1/compliance/items` with `entity_id`, `financial_year_id`, `rule_id`, `title`, `compliance_type`, `due_date`.
4. `PATCH` the item with `status` `COMPLETED`; expect `completed_date` set to today. `GET …/history`; expect one `STATUS_CHANGED` row with `changed_by_id` equal to the owner. `PATCH` with the member's user id as `owner_user_id`; expect an `OWNER_CHANGED` row; repeat with a user of the second tenant and expect 400 `Invalid owner`.
5. `POST …/history` with an `event_type` and `notes`; expect `changed_by_id` to be the owner.
6. Open `#compliance`; expect the item and matching counters. Open `#compliance/rules`; expect the rule. Open `#compliance/checklist`; expect the placeholder.
7. As the plain member, repeat steps 1, 3 and 4; expect 403. Repeat step 2; expect 200.
8. With the header of a second tenant, `GET` the rule and the item by id; expect 404.

---

## 7. Test Data Needs

- Two tenants, each with an owner; tenant A also with an admin and a member; one user with no membership; one superuser.
- In each tenant: one company entity and one LLP entity, each with at least one financial year (PR-006, PR-012).
- Rules: one active scheduled rule, one inactive rule, one event-triggered rule, each with a form code.
- Items: one per status bucket used by the frontend (`UPCOMING`, `OVERDUE`, `COMPLETED`), with due dates in the past, within 15 days and beyond.
- For the engine: rule fixtures with applicability rows and synthetic offsets; entity fact sets covering each condition.
