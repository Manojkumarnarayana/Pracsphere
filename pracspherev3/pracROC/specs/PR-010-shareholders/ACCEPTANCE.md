# PR-010-shareholders — ACCEPTANCE.md

## 1. Purpose

This document defines the criteria that must be observed and signed off before PR-010 — Shareholders is
accepted. Acceptance is a human decision recorded in the sign-off table. A static review of the source
(see [CHECKLIST.md](CHECKLIST.md)) is not acceptance.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

No criterion below has been executed or witnessed in this review. Criteria marked "(target)" depend on
functionality that is not yet built; the batch cannot be accepted in full until they are delivered or
formally deferred to a named batch by the product owner.

---

## 3. Dependencies

- PR-001-foundation, PR-002-authentication and PR-003-tenancy are available in the environment under test.
- PR-006-entity-master is available and at least one entity exists in each test tenant.
- The database is migrated to head (includes `0010_shareholders`).
- Test users exist with roles `owner`, `admin` and an ordinary member role in two different tenants.

---

## 4. Data and API — original batch criteria

These twelve criteria are carried over from the original batch acceptance list.

- [ ] A shareholder / member can be created through `POST /api/v1/shareholders` and is returned by the list.
- [ ] An entity membership can be stored through `POST .../memberships` for an entity of the same tenant.
- [ ] A folio number can be stored on the membership and is returned by `GET .../memberships`.
- [ ] A current holding can be stored under a membership and is returned by `GET .../holdings`.
- [ ] Joint holders can be stored and listed.
- [ ] Nominees can be stored and listed.
- [ ] Beneficial owners can be stored and listed.
- [ ] Holding history can be stored and is listed newest first.
- [ ] The shareholder list UI exists at `#shareholders` and shows stored members with their folios and holdings.
- [ ] The shareholder detail UI exists at `#shareholders/<id>` and shows the stored sub-records.
- [ ] The migration applies cleanly on an empty database and downgrades cleanly.
- [ ] The module tests run and pass.

---

## 5. Validation and normalisation

- [ ] A `name` shorter than 2 characters is rejected with `422` and the platform error body.
- [ ] `percentage_holding`, `ownership_percent` and `percentage_after` outside 0–100 are rejected with `422`.
- [ ] `holder_order` outside 2–10 is rejected with `422`.
- [ ] `holder_type`, `status`, `share_class`, `event_type` and `pan` are stored in upper case; `email` in lower case.
- [ ] Search by part of a name, PAN or email returns the holder; `holder_type` and `status` filters narrow the list.
- [ ] `GET /api/v1/shareholders/register` returns one row per holding and one row for a membership without
      holdings, sorted by name then folio; `entity_id` restricts the rows to one entity.
- [ ] On the register, a nominee, joint holder or beneficial owner recorded without `membership_id` appears
      only when its holder has exactly one membership.
- [ ] (target) Unknown status / type codes are rejected.
- [ ] (target) A duplicate folio number for the same entity is rejected.
- [ ] (target) Share quantities are numeric and history arithmetic is checked.

---

## 6. Tenant isolation

- [ ] A holder created in tenant A is not listed for tenant B, by `GET /shareholders` or by `GET /shareholders/register`.
- [ ] Requesting tenant A's holder with tenant B's `X-Tenant-ID` returns `404 Shareholder not found`.
- [ ] Creating a membership with an entity of another tenant returns `400 Invalid entity`.
- [ ] Creating a holding, joint holder, nominee, beneficial owner or history row with a membership of
      another tenant or another holder returns `400 Invalid membership`.
- [ ] A request without `X-Tenant-ID` returns `400`; a user who is not a member of the tenant receives `403`.

---

## 7. Authorization

- [ ] An ordinary member can call all nine `GET` routes.
- [ ] An ordinary member receives `403 Shareholder administration permission required` on all eight mutations.
- [ ] `owner` and `admin` can perform all eight mutations.
- [ ] A request without a valid bearer token returns `401`.
- [ ] (target) Access is governed by PR-047 permission codes, and the UI hides actions the user cannot perform.
- [ ] (target) PAN is masked for users without the permission to view it.

---

## 8. Audit and history

- [ ] (target) Every create and update writes an audit record with actor, time and before / after values.
- [ ] (target) A change to a holding writes a history row automatically.
- [ ] No API route allows a history row to be modified or deleted.

---

## 9. Frontend

- [ ] "Share Capital → Shareholders / Members" in the sidebar opens `#shareholders`.
- [ ] The list shows one row per holding with name, company, folio, PAN, share class, shares, percentage,
      certificates, distinctive numbers, member-since date, beneficial owners, nominees, joint holders, status
      and contact; the five summary cards and the ownership chart match the loaded rows.
- [ ] The Company, Share Class, Holding Type, Promoter Status, Status and search filters narrow the rows, and
      "Export Register of Members" downloads the filtered rows as CSV.
- [ ] "Add Shareholder" creates a holder, shows a success message and opens the new holder's details screen.
- [ ] A failed create (for example by a non-admin member) shows an error message.
- [ ] Clicking a holder opens the details screen with the master, memberships / folios, current holdings,
      beneficial ownership, nominees and holding history cards, each with an empty state.
- [ ] (target) The details screen shows joint holders and the entity name for each membership.
- [ ] The list shows a retryable error when the register request fails.
- [ ] (target) The details screen shows an error state when a request fails and reloads when the organisation changes.
- [ ] (target) The list matches mock screen `specs/mockscreens/05-share-capital/5.5 shareholders-members.png`
      (including the Beneficial Ownership filter and the Transmission action) or deviations are approved in writing.
- [ ] (target) Both screens use the shared `components/ui` primitives and conform to `DESIGN.md`.

---

## 10. Documentation and tests

- [ ] The twelve spec documents are complete and consistent with the code at the time of acceptance.
- [ ] API, tenant-isolation and authorization tests listed in TESTING.md section 4 exist and pass.
- [ ] Frontend type check, build and unit tests pass.

---

## 11. Required verification commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_shareholder_models.py -q
cd backend && python -m pytest tests/test_directors_shareholder_register.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

Then perform the manual smoke script in [TESTING.md](TESTING.md) section 6.

---

## 12. Evidence to capture

- Console output of each command above, with date, commit hash and environment name.
- `alembic current` output showing the revision at head.
- Request / response captures (with `X-Request-ID`) for one success and one rejection in each of sections 5–7.
- Screenshots of the list, the "Add Shareholder" modal, and the details screen with data and with empty states.
- For the two-tenant checks: the tenant identifiers used and the responses received.
- A list of "(target)" criteria deferred, each with the batch that will deliver it and the approver's name.

---

## 13. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Company-secretarial domain reviewer | | | |
| Engineering lead | | | |
| QA | | | |
| Security reviewer | | | |
