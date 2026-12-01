# PR-029-llp-compliance — ACCEPTANCE.md

## 1. Purpose

This document defines what must be observed before **PR-029 — LLP Compliance** is accepted. Acceptance is a human
sign-off against a running system. The static review of 2026-10-03 did not execute anything, so every criterion
below is open, including those whose code is present.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Reasons acceptance cannot be given yet:

- No command (migration, tests, type-check, build, smoke) has been run and recorded for this batch.
- The master-plan scope "partner events, contribution, LLP agreement, Form 3, Form 4" has no implementation.
- Due dates, checklist and readiness are typed in rather than derived from versioned rules.
- No maker-checker, no actor-attributed audit, no permission codes.
- The screens cannot change workspace or form statuses, validate, review or mark a form filed; the details screen
  is read-only. See [README.md](README.md) "Known Gaps".

---

## 3. Dependencies

Acceptance of PR-029 presumes these batches are in place:

- [PR-001-foundation](../PR-001-foundation/README.md) — application, error body, health.
- [PR-002-authentication](../PR-002-authentication/README.md) — login and Bearer tokens.
- [PR-003-tenancy](../PR-003-tenancy/README.md) — tenants and memberships (an `owner` or `admin` and a `member`).
- [PR-006-entity-master](../PR-006-entity-master/README.md) — an entity with `entity_type` `LLP` and one of another type.
- [PR-008-llp-master](../PR-008-llp-master/README.md) — LLP profile and partners for the master-data checklist step.
- [PR-012-financial-year](../PR-012-financial-year/README.md) — `entity_financial_years` rows for the LLP.
- For target criteria (section 4.5): [PR-014-compliance-engine](../PR-014-compliance-engine/README.md),
  [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md), [PR-017-mca-form-engine](../PR-017-mca-form-engine/README.md),
  [PR-021-filing-register](../PR-021-filing-register/README.md), [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md),
  [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md), [PR-048-audit-security](../PR-048-audit-security/README.md).

---

## 4. Acceptance criteria

### 4.1 Data storage (original batch criteria, kept)

- [ ] An LLP compliance workspace can be created for an LLP entity and a financial year of the tenant.
- [ ] The entity and financial year are linked and cannot be reassigned afterwards.
- [ ] Form 8 status and due date can be stored and read back.
- [ ] Form 11 status and due date can be stored and read back.
- [ ] Partner, contribution and agreement compliance status can be stored and read back.
- [ ] A checklist of eight default items is created with the workspace and items can be added and updated.
- [ ] Activity history records creation and the `workspace_status`, `form8_status` and `form11_status` changes.
- [ ] Migration `0029_llp_compliance` applies on an empty database and reverts with `downgrade -1`.

### 4.2 API behaviour

- [ ] `POST /api/v1/llp-compliance` returns 201 with upper-cased statuses; a duplicate returns 409; a non-LLP
      entity returns 400 `Entity is not an LLP`; a financial year of another entity returns 400 `Invalid financial year`.
- [ ] `GET /api/v1/llp-compliance` filters by `entity_id`, `financial_year_id` and `status` and lists newest first.
- [ ] `GET /api/v1/llp-compliance/summary` returns `fy_label`, `checklist_total`, `checklist_completed` and the
      ordered checklist for each workspace.
- [ ] `PATCH /api/v1/llp-compliance/{id}` applies only the fields sent and writes the three history event types.
- [ ] Checklist and history routes return 404 `LLP compliance workspace not found` for an unknown workspace and
      `Checklist item not found` for an unknown item.
- [ ] Every error carries `detail` and `error{code,message,request_id}`.

### 4.3 Tenancy and authorization

- [ ] A workspace of tenant A is 404 for a member of tenant B on every route.
- [ ] Creating a workspace with tenant A's entity from tenant B returns 400.
- [ ] A `member` receives 403 on all five mutation routes and 200 on reads; `owner`, `admin` and a superuser pass.
- [ ] A request without `X-Tenant-ID` returns 400; without a Bearer token returns 401.

### 4.4 Frontend

- [ ] `#llp-compliance` (sidebar LLP → LLP Dashboard) shows the summary cards, filing-status chart, upcoming
      deadlines, recent filings and the LLP tracking table with LLP names and `fy_label`; the filters narrow the rows.
- [ ] A row link opens `#llp-compliance/<id>` showing the compliance summary, checklist progress and history.
- [ ] `#llp-compliance/annual-filing` (sidebar LLP → LLP Annual Filing) lists workspaces; "Open FY Workspace"
      creates one (a duplicate shows the 409 message); "Done" / "Reopen" toggles a checklist item and the progress updates.
- [ ] Switching tenant shows only the new tenant's workspaces on both list screens.
- [ ] The dashboard "LLP Filing" menu item navigates to `#llp-compliance`.
- [ ] `npx tsc --noEmit` and `npm run build` complete without errors (recorded output).

### 4.5 Target capabilities (must be built before final acceptance)

- [ ] Form 8 and Form 11 due dates are produced by versioned compliance rules and stored with a rule reference.
- [ ] The checklist template is configurable and versioned, not a literal in the router.
- [ ] `readiness_status` is derived from required checklist items and validation results.
- [ ] Status values are an enumerated vocabulary shared by backend and frontend; `null` for non-nullable fields is rejected.
- [ ] Partner, contribution and LLP-agreement events are recorded with Form 4 / Form 3 tracking and drive the
      three compliance statuses.
- [ ] Form 8 / Form 11 preparation, validation, maker-checker review and mark-filed with SRN exist end to end.
- [ ] Every mutation is attributed to a user; readiness, due-date, note and checklist changes are recorded.
- [ ] Mutations are guarded by RBAC permission codes; the UI hides actions the user lacks.
- [ ] Screens show entity name and financial-year label, offer the actions of mocks 10.1 and 10.2, and use the
      shared `ui` primitives with loading / empty / error states.
- [ ] Lists are paginated.
- [ ] Deleting an entity or financial year does not delete compliance history.

---

## 5. Required verification commands

Run and attach output. None was run for this document.

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_llp_compliance_models.py -q
cd backend && python -m pytest tests/test_meetings_registers_llp.py -q -k llp_compliance
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

Then the manual smoke script in [TESTING.md](TESTING.md) section 6, against a local backend with the test data of
section 7 there.

---

## 6. Evidence to capture

| Evidence | Form |
|---|---|
| Alembic output showing `0029_llp_compliance` applied and `alembic heads` showing a single head | Terminal log |
| pytest summary lines for the two backend files and the full suite | Terminal log |
| `tsc`, `build` and `test` output for the frontend | Terminal log |
| Request / response pairs for section 4.2 and 4.3, including `error.request_id` values | HTTP log or API-client export |
| Screenshots of `#llp-compliance`, `#llp-compliance/<id>` and `#llp-compliance/annual-filing` next to mocks `specs/mockscreens/10-llp/10.2 llp-dashboard.png` and `10.1 llp-annual-filing.png` | Images |
| Database rows of the three tables after the smoke script (statuses, history events, checklist) | Query output |
| Git revision of the working tree the evidence was produced from | Commit hash |

---

## 7. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Technical lead (backend) | | | |
| Technical lead (frontend) | | | |
| Compliance / company-secretarial reviewer | | | |
| QA | | | |
| Security reviewer | | | |

Acceptance is granted only when every box in sections 4.1–4.4 is ticked with evidence, section 4.5 is either
complete or explicitly deferred in writing by the product owner, and every row above carries a decision.
