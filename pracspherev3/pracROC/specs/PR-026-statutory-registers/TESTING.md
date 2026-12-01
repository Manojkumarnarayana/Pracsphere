# PR-026-statutory-registers — TESTING.md

## 1. Purpose

This document records the tests that exist for **PR-026 — Statutory Registers**, what they prove, what is missing for acceptance, and how to run them. It is a static inventory made on 2026-10-03: **no test, build or type-check was executed in this review**, and nothing here states that any test passes.

---

## 2. Test Inventory As Built

### 2.1 `backend/tests/test_statutory_register_models.py`

Constructor-level tests. No database, no HTTP.

| Test | Asserts |
|---|---|
| `test_register_is_tenant_scoped` | A `StatutoryRegister` built with `register_code="MGT-1"`, `register_type="MEMBERS"`, `register_name="Register of Members"` keeps the given `tenant_id` |
| `test_register_entry_links_register` | A `StatutoryRegisterEntry` with `entry_type="MEMBER"` keeps the given `register_id` |
| `test_register_history_links_register` | A `StatutoryRegisterHistory` with `event_type="STATUS_CHANGED"` keeps the given `register_id` |

These prove that the attributes exist and are assignable. They do not touch defaults, constraints, the migration or the router.

### 2.2 `backend/tests/test_meetings_registers_llp.py` (register tests)

Handler-level tests that call the router functions directly with a `FakeSession` (records executed statements, `add`ed rows and commits; `flush` assigns ids) and a `TenantContext` built from `SimpleNamespace`. The file also holds LLP tests that are outside this batch. Helper `assert_tenant_scoped` compiles a statement and checks that `tenant_id` appears in the SQL and that the context's tenant id is among the bound parameters.

| Test | Asserts |
|---|---|
| `test_register_summaries_count_entries_by_status_and_source` | `list_register_summaries` runs exactly two statements, both tenant-scoped; sums counts (`entry_count == 7`), keys status counts (`ACTIVE: 5`, `PENDING_UPDATE: 2`) and source counts (`MANUAL: 5`, `MCA_FILING: 2`); `last_activity_at` is the latest entry time, or the register's `updated_at` when it has no entries |
| `test_entries_across_registers_match_code_or_type_within_the_tenant` | `list_entries_across_registers` copies `entity_id`, `register_code` and `party_name` onto the item; the compiled SQL filters `statutory_register_entries.tenant_id` and `statutory_registers.tenant_id`, contains ` OR `, and binds the upper-cased lists `["MGT-1"]` and `["MEMBERS"]` |
| `test_creating_an_entry_rejects_non_object_payloads` | `create_register_entry` with `payload_json="[1, 2]"` raises `HTTPException` 400 and adds nothing |
| `test_creating_an_entry_writes_a_history_event` | The added `StatutoryRegisterHistory` has `event_type == "ENTRY_ADDED"`, the context's tenant id, the register id, `related_reference_type == "REGISTER_ENTRY"` and `related_reference_id == str(entry.id)` |
| `test_updating_an_entry_keeps_what_was_replaced` | Updating `payload_json` and `status="ceased"` adds one `ENTRY_UPDATED` event with `from_status == "ACTIVE"`, `to_status == "CEASED"`, the entry reference, and `notes` whose JSON is `{"previous": {"payload_json": ..., "status": "ACTIVE"}}`; the entry now holds the new payload |
| `test_unchanged_entry_update_writes_no_history` | Updating with `status="active"` on an `ACTIVE` entry adds no row |
| `test_entry_writes_require_admin` | `update_register_entry` with `membership_role="member"` raises 403 before any statement is executed |

### 2.3 Other files

- `backend/tests/test_directors_shareholder_register.py` tests `GET /api/v1/shareholders/register` (PR-010), not this module.
- `backend/tests/test_filing_register_models.py` belongs to PR-021.
- No frontend test exercises the register pages. `frontend/src/App.test.tsx` and `frontend/e2e/pr053-*.spec.ts` do not mention `#registers`. `frontend/src/app/routes.test.tsx` (`resolves every sidebar destination to its own page`) iterates over `navGroups`, so it covers the four register hashes only to the extent of checking that each resolves to a page other than `DashboardPage`.
- `docs/audits/pr053-integration-e2e.md` lists the flow "Meetings -> Resolutions -> Registers" as PASS; the check is that `statutory_registers.py` exists, not that data flows between the modules.

---

## 3. Coverage Gaps

1. No test for `list_registers`, `create_register`, `get_register`, `update_register`, `list_register_entries`, `list_register_entry_history`, `list_register_history` or `create_register_history`.
2. No test through the HTTP layer (`TestClient`): dependency wiring, `X-Tenant-ID` handling, response models, status codes and the error body are unverified.
3. No test against a real database: the unique constraint and the `409` path, cascades, defaults, the migration and the downgrade are unverified.
4. No cross-tenant test that creates data in two tenants and proves 404 on reads and writes from the other.
5. No test for the `financial_year_id` patch gap, the `null` status / name patch on a register, or the `list_registers` filters.
6. No frontend component test and no end-to-end path.
7. The handler tests use fakes; they prove statement shape, not query results.

---

## 4. Required Tests for Acceptance (Planned)

### 4.1 Backend API (`TestClient`, real PostgreSQL)

| Proposed test | Route | Proves |
|---|---|---|
| `test_create_register_returns_201_and_history` | `POST /api/v1/registers` | Upper-casing, `REGISTER_CREATED` row |
| `test_create_register_duplicate_code_returns_409` | same | Unique constraint path |
| `test_create_register_foreign_entity_returns_400` | same | Cross-tenant entity rejected |
| `test_create_register_fy_of_other_entity_returns_400` | same | FY must match entity |
| `test_patch_register_fy_of_other_entity_is_rejected` | `PATCH /api/v1/registers/{id}` | Closes the patch gap once fixed |
| `test_patch_register_null_status_returns_422` | same | Null handling once fixed |
| `test_list_registers_filters_by_type_code_status_entity` | `GET /api/v1/registers` | Filters and ordering |
| `test_register_summary_counts` | `GET /api/v1/registers/summary` | Roll-up against real rows |
| `test_entries_across_registers_filters` | `GET /api/v1/register-entries` | OR semantics, entity and status filters |
| `test_entry_create_update_and_history_round_trip` | entry routes | `ENTRY_ADDED`, `ENTRY_UPDATED`, entry history list |
| `test_manual_history_event` | `POST /api/v1/registers/{id}/history` | Upper-casing and ordering |

### 4.2 Tenant isolation

| Proposed test | Proves |
|---|---|
| `test_statutory_registers_tenant_isolation` (pattern of the existing `*_tenant_isolation.py` files) | Every GET returns 404 and every write returns 404 for a register, entry or history of another tenant; summary and cross-register lists never include the other tenant's rows |

### 4.3 Authorization

| Proposed test | Proves |
|---|---|
| `test_member_can_read_but_not_write_registers` | 200 on routes 1, 2, 3, 5, 7, 10, 11; 403 on routes 4, 6, 8, 9, 12 |
| `test_missing_tenant_header_returns_400` | `get_tenant_context` behaviour on this router |
| `test_superuser_without_membership_can_write` | Superuser bypass is intentional |

### 4.4 Validation

| Proposed test | Proves |
|---|---|
| `test_register_code_length_bounds` | 2–80 characters |
| `test_entry_type_required` | 422 without `entry_type` |
| `test_payload_json_object_required_on_update` | 400 for `"[1]"` on patch |

### 4.5 Frontend

| Proposed test | Tool | Proves |
|---|---|---|
| `RegistersDashboardPage` derives health, cards and filters from a mocked `listRegisterSummaries` | Vitest + Testing Library | Health rules, counts, filtering |
| `RegisterView` maps payload fields to columns and builds the `createRegister` / `createRegisterEntry` calls from the Add Entry form | Vitest + Testing Library | Payload mapping, first-entry register creation, error toast |
| `RegisterDetailsPage` renders entries and history, shows an error state on failure | Vitest | Error handling once built |
| Navigation: sidebar "Statutory Registers" opens `#registers`; row click opens the dedicated page or `#registers/<id>`; an admin adds an MGT-1 entry | Playwright | Routing and the one write path in the UI |

---

## 5. Commands

Backend (from the repository root):

```bash
cd backend && python -m pytest tests/test_statutory_register_models.py -q
cd backend && python -m pytest tests/test_meetings_registers_llp.py -q
cd backend && python -m pytest tests/test_statutory_register_models.py tests/test_meetings_registers_llp.py -q
```

Frontend:

```bash
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
cd frontend && npm run test:e2e
```

Scripts are defined in `frontend/package.json` (`build` = `tsc -b && vite build`, `test` = `vitest`, `test:e2e` = `playwright test`). None of these commands was executed in this review.

---

## 6. Test Data Needs

- Two tenants, each with an owner user, a non-admin member and at least one company entity with a financial year.
- Registers for one entity: `MGT-1` / `MEMBERS`, `CHG-7` / `CHARGES`, one with a financial year and one without.
- Entries with and without `source_reference_type`, with statuses `ACTIVE` and at least one other value, with and without `effective_date`, and one with a `payload_json` object.
- A payload that is valid JSON but not an object (`"[1, 2]"`) and one that is not JSON.
- The register fixtures should carry realistic but fictitious party data; never use real PAN or personal details in fixtures.

---

## 7. Manual Smoke Script

Prerequisites: backend running with a migrated database; two tenants as in section 6; access tokens for an admin and a member of tenant A and an admin of tenant B. Replace placeholders. Not executed here.

```bash
API=http://127.0.0.1:8010/api/v1
A_ADMIN=(-H "Authorization: Bearer $TOKEN_A_ADMIN" -H "X-Tenant-ID: $TENANT_A" -H "Content-Type: application/json")
A_MEMBER=(-H "Authorization: Bearer $TOKEN_A_MEMBER" -H "X-Tenant-ID: $TENANT_A" -H "Content-Type: application/json")
B_ADMIN=(-H "Authorization: Bearer $TOKEN_B_ADMIN" -H "X-Tenant-ID: $TENANT_B" -H "Content-Type: application/json")

# 1. Create a register (expect 201; code and type returned upper-case). Keep the id as REGISTER_ID.
curl -s -X POST "$API/registers" "${A_ADMIN[@]}" \
  -d "{\"entity_id\":\"$ENTITY_A\",\"register_code\":\"mgt-1\",\"register_type\":\"members\",\"register_name\":\"Register of Members\"}"

# 2. Repeat step 1 (expect 409).

# 3. Member tries to create (expect 403).
curl -s -o /dev/null -w '%{http_code}\n' -X POST "$API/registers" "${A_MEMBER[@]}" \
  -d "{\"entity_id\":\"$ENTITY_A\",\"register_code\":\"chg-7\",\"register_type\":\"charges\",\"register_name\":\"Register of Charges\"}"

# 4. Add an entry (expect 201; keep the id as ENTRY_ID), then a non-object payload (expect 400).
curl -s -X POST "$API/registers/$REGISTER_ID/entries" "${A_ADMIN[@]}" \
  -d '{"entry_type":"member","entry_number":"MGT1-001","party_name":"Test Member","payload_json":"{\"number_of_shares\": 100}"}'
curl -s -X POST "$API/registers/$REGISTER_ID/entries" "${A_ADMIN[@]}" \
  -d '{"entry_type":"member","payload_json":"[1, 2]"}'

# 5. Update the entry (expect 200) and read its history (expect ENTRY_ADDED and ENTRY_UPDATED).
curl -s -X PATCH "$API/register-entries/$ENTRY_ID" "${A_ADMIN[@]}" -d '{"status":"ceased"}'
curl -s "$API/register-entries/$ENTRY_ID/history" "${A_ADMIN[@]}"

# 6. Summary and cross-register list (expect entry_count 1 for MGT-1; one entry for register_code=mgt-1).
curl -s "$API/registers/summary" "${A_ADMIN[@]}"
curl -s "$API/register-entries?register_code=mgt-1" "${A_ADMIN[@]}"

# 7. Cross-tenant checks from tenant B (expect 404 on each).
curl -s -o /dev/null -w '%{http_code}\n' "$API/registers/$REGISTER_ID" "${B_ADMIN[@]}"
curl -s -o /dev/null -w '%{http_code}\n' -X PATCH "$API/register-entries/$ENTRY_ID" "${B_ADMIN[@]}" -d '{"notes":"x"}'

# 8. Open http://localhost:5190/#registers and http://localhost:5190/#registers/$REGISTER_ID in the browser;
#    confirm the table, cards, entries and history render. Open #registers/mgt-1, add an entry as the admin
#    and as the member (expect the member to see the error toast), then export the CSV.
```

The frontend dev-server port is 5190 (`frontend/vite.config.ts`); the API client default base URL is `http://127.0.0.1:8010` unless `VITE_API_BASE_URL` is set (`frontend/src/api/client.ts`).
