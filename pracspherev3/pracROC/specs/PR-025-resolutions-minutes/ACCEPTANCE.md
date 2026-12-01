# PR-025-resolutions-minutes — ACCEPTANCE.md

## 1. Purpose

This document defines the acceptance criteria for **PR-025 — Resolutions & Minutes**. The batch is complete only when every mandatory criterion has been observed to pass by a human reviewer.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Acceptance is a human sign-off. The boxes below are left unchecked by design; the static review in [CHECKLIST.md](CHECKLIST.md) is not acceptance. Criteria that the code cannot satisfy today are marked *(not built)* so the reviewer knows what to expect.

---

## 3. Dependencies

- [ ] PR-002 authentication, PR-003 tenancy, PR-006 entity master and PR-024 meetings are accepted.
- [ ] A PostgreSQL database migrated to `head` (through `0025_resolutions_minutes` and `0052_meetings_records`) is available.
- [ ] A tenant with an owner or admin user, a non-admin member, an entity and a meeting with agenda and attendance exists.
- [ ] A second tenant exists for isolation checks.

---

## 4. Resolution master

- [ ] A resolution can be recorded for an entity with type, class, subject and text, from the UI and the API.
- [ ] A resolution can be linked to a meeting of the same entity, and can exist without a meeting.
- [ ] Linking to a meeting of a different entity is rejected.
- [ ] Voting method, votes, result, filing-required flag, form code, passed-on and effective-from dates can be stored.
- [ ] A resolution can be read by id and listed with entity, meeting and status filters.
- [ ] Changing the wording of a passed or final resolution without a revision note is refused; with a note it succeeds and the previous wording appears in its history.
- [ ] Type, class, result and status accept only the documented values *(not built)*.
- [ ] Status changes follow the defined lifecycle *(not built)*.
- [ ] Votes, dates, result and form code of a decided resolution are locked *(not built)*.
- [ ] A resolution can be edited from the UI *(not built)*.
- [ ] The list is paginated *(not built)*.

---

## 5. Minutes master

- [ ] Minutes can be drafted and saved for a meeting, including from an agenda outline.
- [ ] A second minutes record for the same meeting is rejected with a conflict.
- [ ] Minutes can be sent for review, approved and marked signed from the UI.
- [ ] Every save appears in the Versions list with event type, author and time.
- [ ] Editing approved or signed minutes asks for a revision note, keeps the signed version, and returns the minutes to draft.
- [ ] Reading minutes for a meeting without minutes returns an empty result, not an error.
- [ ] Minutes cannot be signed before approval when called through the API *(not built)*.
- [ ] The signed copy is stored as an immutable document and linked by id *(not built)*.

---

## 6. Review, approval and reusable clauses

- [ ] Review comments can be added, are attributed to their author, and can be resolved.
- [ ] Approval is disabled in the UI while comments are open.
- [ ] AI-sourced minutes cannot be approved without a reviewed status, and their provenance reference cannot be removed.
- [ ] The server refuses approval while comments are open *(not built)*.
- [ ] Minutes are approved by a user other than the drafter, and approval by the drafter is refused *(not built)*.
- [ ] Reusable clauses / resolution templates can be created, versioned, published and used in a meeting *(not built)*.

---

## 7. History and audit

- [ ] Creating a resolution records `RESOLUTION_CREATED` with the acting user's name.
- [ ] Changing status records `STATUS_CHANGED` with previous and new status.
- [ ] History can be listed and a manual entry added.
- [ ] Resolution history records the actor by user id *(not built)*.
- [ ] Changes to votes, dates, result and form code are recorded *(not built)*.

---

## 8. Tenancy and security

- [ ] Every endpoint rejects a request without a valid access token or without `X-Tenant-ID`.
- [ ] A user of tenant B cannot list, read or change tenant A's resolutions, minutes, versions, comments or history.
- [ ] A resolution cannot reference another tenant's entity or meeting.
- [ ] A non-admin member can read but cannot create or update anything in the module.
- [ ] Authorization uses named permission codes and the UI hides actions the user cannot perform *(not built)*.

---

## 9. Filing linkage

- [ ] No statutory due date, fee or threshold is hard-coded in this module.
- [ ] A filing-required resolution names a form that exists in a versioned form definition *(not built)*.
- [ ] Passing such a resolution creates or links an event filing *(not built)*.

---

## 10. Frontend

- [ ] `#resolutions` shows the four summary cards, filters, search, export and the detail panel for the selected row.
- [ ] `#meetings/<id>/minutes` is reachable from the meetings dashboard and the Board Meetings / AGM registers.
- [ ] Loading and error states are shown for the primary queries.
- [ ] Screens follow mock screens 8.3 and 8.5 and the shared design-system primitives, apart from the template and clause features *(partly not built)*.

---

## 11. Migration and tests

- [ ] `alembic upgrade head` succeeds from an empty database and `alembic heads` shows one head.
- [ ] Downgrading `0052_meetings_records` and `0025_resolutions_minutes` removes their objects.
- [ ] `backend/tests/test_resolution_models.py` and `backend/tests/test_meetings_records.py` pass.
- [ ] HTTP-level API, tenant-isolation and authorization tests exist and pass *(not built)*.
- [ ] Frontend tests exist and pass *(not built)*.
- [ ] Frontend type check and build succeed.

---

## 12. Required verification commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_resolution_models.py tests/test_meetings_records.py -q
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
```

The manual smoke script is in [TESTING.md](TESTING.md) section 6.

---

## 13. Evidence to capture

- Output of each command above with date and commit id.
- Requests and responses for: record a resolution, wording change refused and accepted, history list, create minutes (201 and 409), revise signed minutes, versions list, add and resolve a comment.
- Cross-tenant request returning 403 / 404 and non-admin write returning 403.
- Screenshots of `#resolutions` and `#meetings/<id>/minutes` in draft, approved and signed states.
- `\d` output for the five tables from the migrated database.

---

## 14. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Company-secretarial domain reviewer | | | |
| Backend reviewer | | | |
| Frontend reviewer | | | |
| Security reviewer | | | |
| QA | | | |
