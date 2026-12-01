# PR-023-dsc — ACCEPTANCE.md

## 1. Purpose

This document defines the conditions under which PR-023 (DSC management) is accepted. Each criterion is
observable and testable. Acceptance is a human decision recorded in the sign-off table; a static review cannot
grant it.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

No criterion below has been demonstrated in a running system as part of this review. The current implementation
state is summarised in [README.md](README.md) and [CHECKLIST.md](CHECKLIST.md).

---

## 3. Dependencies

Acceptance of this batch assumes the following are in place and themselves accepted:

- [PR-001-foundation](../PR-001-foundation/README.md), [PR-002-authentication](../PR-002-authentication/README.md), [PR-003-tenancy](../PR-003-tenancy/README.md)
- [PR-006-entity-master](../PR-006-entity-master/README.md) — entities to assign certificates to
- [PR-021-filing-register](../PR-021-filing-register/README.md) — filings referenced by usage records
- A single Alembic head, expected through the merge revision `0053_mockscreen_merge` (see [MIGRATION.md](MIGRATION.md) section 5)

Criteria in section 4.7 additionally depend on [PR-015-compliance-calendar-reminders](../PR-015-compliance-calendar-reminders/README.md),
[PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md) and [PR-048-audit-security](../PR-048-audit-security/README.md).

---

## 4. Acceptance Criteria

### 4.1 Inventory

- [ ] A DSC can be created with holder name, holder type, DIN / PAN, serial number, class, certifying authority, token label, custodian and storage location.
- [ ] Holder details are stored and returned exactly as entered, with code fields upper-cased.
- [ ] Issue date, validity start and expiry (`valid_to`) are stored and returned.
- [ ] Status can be tracked: a status change is saved and appears in the history with the previous and new value.
- [ ] Renewal metadata (`renewal_status`, `renewal_reference`, new `valid_to`) can be stored, and the change appears in the history.
- [ ] The same serial number cannot be registered twice in one tenant.
- [ ] Status, renewal status, holder type and usage result accept only values from the configured vocabulary.

### 4.2 Assignment

- [ ] A DSC can be linked to one or more entities with a signatory role.
- [ ] Linking to an entity of another tenant is refused.
- [ ] A duplicate link is refused, and an existing link can be ended without deleting its record.
- [ ] The entity overview shows the certificates assigned to that entity.

### 4.3 History and usage

- [ ] History is maintained: creation, status change, renewal change, assignment and usage each produce a history row.
- [ ] Each history row identifies the acting user and the time it was recorded.
- [ ] A usage record stores date, certificate, entity, form, SRN, user, purpose, action type, device / custodian, result and audit reference.
- [ ] Usage and history rows cannot be edited or deleted through any API route.

### 4.4 Expiry and alerts

- [ ] A certificate whose `valid_to` falls within the configured window is reported as expiring soon without manual status edits.
- [ ] A certificate past `valid_to` is reported as expired.
- [ ] The window is configuration, not a constant in code.
- [ ] A renewal reminder can be sent and is recorded.

### 4.5 Security

- [ ] No table, API field, log line or screen holds a private key, certificate file, token PIN or password.
- [ ] A request containing such a field is rejected.
- [ ] Every DSC route returns `401` without a valid token and `400` / `403` / `404` for a missing header, a non-member and an unknown tenant.
- [ ] A user of tenant B cannot read, change, link or record usage on a certificate of tenant A (`404`).
- [ ] A user without the managing role or permission receives `403` on every mutation.
- [ ] PAN is masked for users without the sensitive-data permission.

### 4.6 User interface

- [ ] DSC Dashboard UI exists at `#dsc` and matches mock 7.1: summary cards, expiry distribution, filters, upcoming expiries, recent usage, and the actions Add DSC, Assign DSC, Send Renewal Reminder, View Usage History.
- [ ] DSC Register UI exists at `#dsc/register` and matches mock 7.2, including custodian, location and last-used date.
- [ ] DSC Usage History UI exists at `#dsc/usage-history` and matches mock 7.3, including export.
- [ ] DSC Details UI exists at `#dsc/<id>` and shows certificate details, linked entities (by name) and activity history.
- [ ] Every screen shows a loading, an empty and an error state, and refreshes when the organisation is switched.
- [ ] Screens use the shared primitives and tokens described in [DESIGN.md](../../DESIGN.md).

### 4.7 Platform integration

- [ ] DSC mutations emit central audit events (PR-048).
- [ ] DSC routes are guarded by permission codes (PR-047).
- [ ] Expiry alerts are delivered through the reminders module (PR-015).
- [ ] Usage rows are written by the filing flow when a filing is signed or submitted.

### 4.8 Quality gates

- [ ] Migration applies cleanly on an empty database and on a database at the previous revision.
- [ ] Downgrade and re-upgrade succeed on a database containing DSC rows only in a test environment.
- [ ] Verification checks run successfully: backend tests, TypeScript check, frontend build, frontend tests.
- [ ] API, tenant-isolation, authorization and frontend tests listed in [TESTING.md](TESTING.md) section 4 exist and pass.
- [ ] All list routes are paginated.

---

## 5. Required Verification Commands

To be run by the person performing acceptance; not executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m pytest tests/test_dsc_models.py tests/test_mca_slice_endpoints.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

Then follow the manual smoke script in [TESTING.md](TESTING.md) section 6.

---

## 6. Evidence to Capture

- Output of `alembic heads` and `alembic upgrade head`.
- Test run output for the DSC test files and for the full backend suite.
- TypeScript and build output.
- Screenshots of the four screens with data, with no data, and with a simulated API error.
- Request / response captures for one create, one patch (status), one link, one usage, one cross-tenant `404` and one member `403`.
- A query result showing the columns of the four DSC tables (to evidence the absence of secret columns).
- The list of audit events produced by the smoke script.

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Product owner | | | |
| Engineering lead | | | |
| Compliance / company-secretarial reviewer | | | |
| Security reviewer | | | |
| QA | | | |
