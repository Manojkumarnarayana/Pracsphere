# PR-014-compliance-engine — ACCEPTANCE.md

## 1. Purpose

This document defines the criteria a reviewer must observe before **PR-014 — Compliance Engine** is accepted. Acceptance is a human decision recorded in the sign-off table. The static review of 2026-10-03 did not execute anything and does not count as acceptance.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Reasons known from the static review: rule evaluation, due-date computation and item generation are not implemented; applicability has no API; rules are not versioned; the checklist stages are derived from status text rather than stored; there are no HTTP-level API, tenant-isolation or authorization tests (only three handler-level `update_item` tests). See [README.md](README.md), section "Known Gaps".

---

## 3. Dependencies

The following must be accepted, or at least running, before this batch can be verified:

- [PR-001 Foundation](../PR-001-foundation/README.md) — application, error body, database session.
- [PR-002 Authentication](../PR-002-authentication/README.md) — Bearer login.
- [PR-003 Tenancy](../PR-003-tenancy/README.md) — tenant, membership, `X-Tenant-ID`.
- [PR-006 Entity Master](../PR-006-entity-master/README.md) — at least one entity per test tenant.
- [PR-012 Financial Year](../PR-012-financial-year/README.md) — at least one financial year per test entity.
- Migrations up to `0013_documents` applied.

---

## 4. Acceptance Criteria

### 4.1 Rule master

- [ ] A compliance rule can be created through `POST /api/v1/compliance/rules` and is returned with its `id`.
- [ ] `code`, `module`, `compliance_type`, `form_code`, `frequency`, `trigger_type` and `priority` are stored in upper case.
- [ ] The rule list filters by `q`, `module` and `is_active`.
- [ ] A rule can be deactivated with `PATCH … {"is_active": false}` and remains readable.
- [ ] A second rule with the same `code` in the same tenant is rejected with 409. *(target — not implemented)*
- [ ] Editing a rule creates a new version; the previous version remains readable. *(target — not implemented)*

### 4.2 Applicability

- [ ] Applicability metadata can be stored for a rule. *(the table exists; there is no API to store it)*
- [ ] Applicability rows can be listed, added and removed through the API. *(target — not implemented)*
- [ ] A rule with entity type `COMPANY` is not applied to an LLP entity. *(target — not implemented)*

### 4.3 Compliance items

- [ ] A compliance item can be created for an entity of the tenant, with and without a rule and a financial year.
- [ ] A due date can be stored and is returned unchanged.
- [ ] The item list filters by `q`, `entity_id`, `financial_year_id`, `status` and `priority` and is ordered by `due_date`.
- [ ] An item for an entity of another tenant is rejected with 400 `Invalid entity`.
- [ ] An item whose financial year belongs to a different entity is rejected with 400 `Invalid financial year`.
- [ ] An item naming a rule of another tenant is rejected with 404 `Compliance rule not found`.
- [ ] An item with an `owner_user_id` that has no active membership of the tenant is rejected with 400 `Invalid owner`, on create and on update.
- [ ] An unknown status value is rejected with 422. *(target — not implemented)*

### 4.4 Status and history

- [ ] Status can be updated through `PATCH /api/v1/compliance/items/{item_id}`.
- [ ] A status change produces exactly one `STATUS_CHANGED` history row with the correct `from_status` and `to_status`.
- [ ] A `PATCH` that does not change the status produces no history row.
- [ ] The automatic history row records the acting user in `changed_by_id`.
- [ ] Moving an item to `COMPLETED` (or another `DONE_STATUSES` value) with no `completed_date` sets `completed_date` to the current date.
- [ ] Changing the owner produces one `OWNER_CHANGED` history row attributed to the caller.
- [ ] History can be recorded manually through `POST …/history`; the stored `changed_by_id` is the caller even when the body names another user.
- [ ] The history list is returned newest first.
- [ ] No route exists that edits or deletes a history row.

### 4.5 Rule evaluation and generation (target — not implemented)

- [ ] Generating for an entity and financial year creates one item per applicable active rule.
- [ ] Each generated item has a due date equal to the basis date plus the rule offset, adjusted by any exception.
- [ ] Running generation twice creates no duplicate items.
- [ ] An event-triggered rule creates an item when its event is recorded.
- [ ] Each generated item records the rule version that produced it and a `GENERATED` history row.

### 4.6 Tenancy and authorization

- [ ] Every route returns 401 without a Bearer token and 400 without `X-Tenant-ID`.
- [ ] A user who is not a member of the tenant receives 403 `Tenant access denied`.
- [ ] A member whose role is not `owner` or `admin` can read rules, items and history but receives 403 `Compliance administration permission required` on every `POST` and `PATCH`.
- [ ] Rules and items of tenant A never appear in lists for tenant B, and their ids return 404 under tenant B.

### 4.7 Frontend

- [ ] `#compliance` opens the Compliance Dashboard and shows Total, Upcoming, Overdue and Completed counts that match the item list.
- [ ] `#compliance/rules` opens the rule list and shows each rule with its active state.
- [ ] The screens show a loading state, an empty state and an error state.
- [ ] The screens reload when the active organisation changes.
- [ ] The dashboard shows entity and financial-year names, not identifiers.
- [ ] `#compliance/checklist` shows the checklist of the mock screen `13.3 compliance-checklist.png`; moving an item to the next stage writes its status and a history row attributed to the user.
- [ ] The dashboard matches `13.4 compliance-dashboard.png`: filters, summary cards, charts and actions.
- [ ] The sidebar group "Compliance" lists Compliance Dashboard, Compliance Checklist and Compliance Rules and each entry opens the right screen.

### 4.8 Migration and tests

- [ ] Migration `0014_compliance_engine` applies cleanly on top of `0013_documents`.
- [ ] `alembic downgrade` from `0014_compliance_engine` to `0013_documents` succeeds on a database with no PR-015+ tables.
- [ ] `backend/tests/test_compliance_models.py` runs and passes.
- [ ] The compliance-item tests in `backend/tests/test_compliance_work_api.py` run and pass.
- [ ] HTTP-level API, tenant-isolation and authorization tests for this module exist, run and pass. *(target — no such tests exist)*

---

## 5. Required Verification Commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m pytest tests/test_compliance_models.py -q
cd backend && python -m pytest tests/test_compliance_work_api.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

None of these was run during the static review.

---

## 6. Manual Verification Script

These steps extend the validation list in [BATCH_STATUS.md](BATCH_STATUS.md).

1. Sign in as a tenant owner and select the organisation.
2. `POST /api/v1/compliance/rules` with a lower-case `code`; confirm the response is upper-cased.
3. `POST /api/v1/compliance/items` linked to an entity and one of its financial years, with a `due_date`.
4. `PATCH` the item with `{"status": "completed"}`; confirm the response shows `COMPLETED`.
5. `GET …/items/{item_id}/history`; confirm one `STATUS_CHANGED` row from `UPCOMING` to `COMPLETED` with `changed_by_id` equal to the signed-in user, and that the item now has a `completed_date`.
6. Open `#compliance`; confirm the counters and the row.
7. Open `#compliance/rules`; confirm the rule and its `ACTIVE` tag.
8. Repeat steps 2 to 4 as a non-admin member; confirm 403.
9. Repeat the reads with the `X-Tenant-ID` of a second tenant; confirm empty lists and 404 on ids.

---

## 7. Evidence to Capture

- Output of the commands in section 5.
- Request and response of each API step in section 6, including one 400, one 403 and one 404 error body showing `detail` and `error.code`.
- Screenshots of `#compliance`, `#compliance/rules` and `#compliance/checklist`.
- `\d compliance_rules`, `\d compliance_rule_applicability`, `\d compliance_items`, `\d compliance_item_history` from `psql` after the upgrade.
- For the target criteria: one generation run with its input facts, the resulting items and the rule versions used.

---

## 8. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Product owner |  |  |  |
| Compliance domain reviewer (CS / CA) |  |  |  |
| Backend lead |  |  |  |
| Frontend lead |  |  |  |
| QA |  |  |  |
| Security reviewer |  |  |  |
