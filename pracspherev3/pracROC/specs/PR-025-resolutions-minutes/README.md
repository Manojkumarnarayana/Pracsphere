# PR-025-resolutions-minutes — README.md

## Overview

**PR-025 — Resolutions & Minutes** is the company-secretarial record of what a meeting decided. It holds the resolutions passed by a board, committee or general meeting of an entity (type, class, text, voting, result, whether an MCA filing follows) and the minutes of each meeting (text, draft / review / approval / signing status, signatory), together with their change history.

It sits directly after [PR-024-meetings](../PR-024-meetings/README.md): a resolution may link to a meeting, and minutes always belong to exactly one meeting. Later batches consume it — share-capital transactions (PR-027) carry a foreign key to `resolutions.id`.

What exists today, in two migrations:

- `0025_resolutions_minutes` (the original batch) creates `resolutions`, `meeting_minutes` and `resolution_history`.
- `0052_meetings_records` (a later "meetings slice", merged into the head by `0053_mockscreen_merge`) adds `meeting_minutes_versions`, `meeting_minutes_comments` and version / provenance columns, and the router gained record-locking: approved or signed minutes and final or decided resolutions cannot have their wording changed without a revision note, and every change is kept as a version or history row instead of being overwritten.

Thirteen tenant-scoped endpoints serve this. The resolutions screen lists, filters, exports and records resolutions; the minutes screen is an editor with save, outline-from-agenda, send-for-review, approve, mark-signed, reviewer comments and a version list. The master-plan items **reusable clauses** and a server-enforced **approval** sequence with maker-checker separation are not built.

---

## Specification ID

```text
PR-025
```

Module code used in requirement IDs: `RES`.

---

## Status

Status values: `Built` (present in the working tree), `Partial` (present but incomplete against this spec), `Planned` (not present). Nothing was executed in this review.

| Area | Status | Evidence |
|---|---|---|
| Resolution, minutes and resolution-history models | Built | `backend/app/models/resolution.py`, `meeting_minutes.py`, `resolution_history.py` |
| Minutes versions and review-comment models | Built | `backend/app/models/meeting_minutes_version.py`, `meeting_minutes_comment.py` |
| Migrations | Built | `backend/migrations/versions/0025_resolutions_minutes.py`, `0052_meetings_records.py` |
| Pydantic schemas | Built | `backend/app/schemas/resolutions.py` (12 models) |
| Resolution list / create / read / patch | Built | `backend/app/api/v1/resolutions.py` |
| Meeting linkage with same-tenant and same-entity validation | Built | `create_resolution` |
| Minutes read / create / patch, one per meeting | Built | Router + `uq_meeting_minutes_tenant_meeting` |
| Resolution history (create, wording revision, status change, manual entry, actor name) | Partial | `resolution_history`; actor is a name string, not a user id; changes to votes, dates, result or form code are not recorded |
| Minutes versioning (snapshot after every change) | Built | `snapshot_minutes`, `meeting_minutes_versions` |
| Record-locking of approved / signed minutes and final / decided resolutions | Partial | 409 without `revision_note`; only wording (minutes text, resolution subject and text) is locked |
| Review comments on minutes | Built | `/meetings/{meeting_id}/minutes/comments`, `/minutes-comments/{comment_id}` |
| AI-provenance guard on minutes approval | Partial | `ai_source_reference` blocks approval until a reviewed status; the same admin can set both in one request |
| Status lifecycle enforcement | Planned | Status fields are free text, upper-cased only |
| Maker-checker on minutes approval | Planned | No reviewer or approver identity stored |
| Reusable clauses / resolution template library | Partial | No clause model or endpoint in this module; the PR-013 document-template library (`/api/v1/document-templates`, `#templates`) has a `RESOLUTIONS` category but is not linked to resolutions or minutes |
| Filing trigger into event filing | Planned | `filing_required` / `form_code` are stored only |
| Resolutions screen `#resolutions` | Partial | Wired: list, filters, detail panel, CSV export, create modal; no edit or history view |
| Minutes screen `#meetings/<id>/minutes` | Built | Wired editor with workflow buttons, comments, versions, revision modal |
| Frontend API client | Partial | `frontend/src/api/resolutions.ts`; no client for resolution read-by-id or history |
| Backend tests | Partial | `test_resolution_models.py` (3 constructor tests), `test_meetings_records.py` (13 handler-level tests with a fake session for this module) |
| HTTP-level API, database, migration and frontend tests | Planned | None exist for this module |

---

## Scope

- Resolution master: number, type, class, subject, text, passed-on and effective dates.
- Voting and result metadata.
- Filing-required flag and related MCA form code.
- Meeting linkage (optional for a resolution, mandatory for minutes).
- Minutes master: text, draft / review / approval / signing status, approval and signing dates, signatory, document reference.
- Drafting of resolutions and minutes, including reusable clauses and templates.
- Approval of minutes with maker-checker separation.
- History of resolutions and versions of minutes; review comments.
- Tenant-scoped APIs, resolutions UI, minutes UI, migrations, tests.

---

## Out of Scope

- Scheduling meetings, notices, agenda, attendance and quorum — [PR-024-meetings](../PR-024-meetings/README.md).
- Statutory registers and minute-book style register outputs — [PR-026-statutory-registers](../PR-026-statutory-registers/README.md).
- Preparing and filing the resulting MCA form (for example MGT-14) — [PR-020-event-filing](../PR-020-event-filing/README.md) and [PR-017-mca-form-engine](../PR-017-mca-form-engine/README.md).
- Document storage of signed minutes — [PR-013-documents](../PR-013-documents/README.md).
- AI-generated draft text — [PR-043-ai-drafting](../PR-043-ai-drafting/README.md). This batch only stores the provenance reference and guards approval.
- Digital signing of minutes with a DSC, e-voting and postal-ballot platforms.

---

## Dependencies

**Upstream (this batch builds on):**

| Batch | What PR-025 uses |
|---|---|
| [PR-002-authentication](../PR-002-authentication/README.md) | `get_current_user` (Bearer token); `users.id` for version and comment authors |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `get_tenant_context`, `X-Tenant-ID`, `tenants.id` foreign keys |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities.id` — every resolution belongs to an entity |
| [PR-024-meetings](../PR-024-meetings/README.md) | `meetings.id` — resolution linkage and minutes ownership; agenda and attendance feed the minutes outline |

**Downstream (relies on this batch):**

| Batch | Reliance |
|---|---|
| [PR-024-meetings](../PR-024-meetings/README.md) | `list_meeting_summaries` in `backend/app/api/v1/meetings.py` rolls up resolution counts and minutes status per meeting |
| [PR-026-statutory-registers](../PR-026-statutory-registers/README.md) | Migration `0026_statutory_registers` revises `0025_resolutions_minutes` |
| [PR-027-share-capital](../PR-027-share-capital/README.md) | `share_capital_transactions.resolution_id` → `resolutions.id` (`SET NULL`), validated in `backend/app/api/v1/share_capital.py` |
| [PR-020-event-filing](../PR-020-event-filing/README.md) | Target: a passed resolution with `filing_required` opens an event filing. Not wired |
| [PR-043-ai-drafting](../PR-043-ai-drafting/README.md) | Target: AI drafts set `ai_source_reference` and become approved only after human review. No caller yet |

---

## As-Built Implementation Map

| Layer | Path |
|---|---|
| Models | `backend/app/models/resolution.py` (`Resolution`), `backend/app/models/meeting_minutes.py` (`MeetingMinutes`), `backend/app/models/resolution_history.py` (`ResolutionHistory`), `backend/app/models/meeting_minutes_version.py` (`MeetingMinutesVersion`), `backend/app/models/meeting_minutes_comment.py` (`MeetingMinutesComment`) |
| Model registration | `backend/app/models/__init__.py` (imports all five) |
| Migrations | `backend/migrations/versions/0025_resolutions_minutes.py`, `backend/migrations/versions/0052_meetings_records.py`; merge `backend/migrations/versions/0053_mockscreen_merge.py` |
| Schemas | `backend/app/schemas/resolutions.py` |
| Router | `backend/app/api/v1/resolutions.py`, registered in `backend/app/api/router.py` with prefix `/api/v1` |
| Frontend pages | `frontend/src/pages/resolutions/ResolutionsPage.tsx`, `frontend/src/pages/resolutions/MeetingMinutesPage.tsx` |
| Frontend API client | `frontend/src/api/resolutions.ts` |
| Routes | `frontend/src/App.tsx` — `#resolutions` (static), `#meetings/<id>/minutes` (pattern) |
| Sidebar | `frontend/src/app/navigation.ts` — group `meetings`, child `Resolution Master` → `#resolutions` |
| Tests | `backend/tests/test_resolution_models.py`, `backend/tests/test_meetings_records.py` |
| Generator script | `scripts/P025.ps1` (record of what the batch originally wrote; the working tree is authoritative and has moved well beyond it) |

---

## Known Gaps

1. **No reusable clauses; templates are not linked.** This module has no clause table or endpoint. The `Resolution Templates` button on `#resolutions` opens `#templates`, the PR-013 `TemplateLibraryPage` over `/api/v1/document-templates` (which has a `RESOLUTIONS` category), but a template cannot be used to record a resolution or inserted into minutes.
2. **No server-enforced approval sequence.** `draft_status`, `review_status`, `approval_status` and `signing_status` are independent free-text fields. The server blocks only (a) wording changes to approved / signed minutes without a revision note and (b) approval of AI-sourced minutes without a reviewed status. A `PATCH` can still set `signing_status = SIGNED` on minutes that were never approved; the ordering lives in the UI buttons only.
3. **No maker-checker.** The same tenant admin can draft, review, approve and sign. No reviewer or approver identity is stored; the "human review" required for AI-sourced minutes can be asserted by the same admin in the same request (the UI's `Approve Minutes` button sends `review_status: REVIEWED` with `approval_status: APPROVED`).
4. **Open review comments do not block approval on the server.** Only the UI disables `Approve Minutes` while comments are open. Adding or resolving a comment needs an admin role, so a non-admin reviewer cannot comment.
5. **Resolution locking covers wording only.** On a final or decided resolution, `passed_on`, votes, `result`, `filing_required`, `form_code` and `notes` can still be changed without a note; only `status` changes are logged.
6. **History actor is a name string.** `resolution_history.actor_name` holds the user's name or email, not a user id; minutes versions do store `changed_by_user_id`.
7. **No vocabulary validation.** Type, class, result, status, voting method, the four minutes statuses and comment status accept any string. Vote counts are `String(80)`.
8. **`PATCH /resolutions/{id}` cannot change** `resolution_type`, `resolution_class`, `meeting_id` or `entity_id`, and an explicit `null` for `status`, `result` or `filing_required` is not rejected by the schema (would fail at commit — not executed).
9. **Filing trigger is metadata only.** `filing_required` and `form_code` are not checked against a form definition and create no event filing.
10. **`document_reference` is a string,** not a link to a stored, immutable PR-013 document.
11. **Lists are unbounded.** No pagination on any list route (two Medium findings in `docs/audits/pr057-performance-query-hardening.md`).
12. **Frontend gaps.** No resolution edit or detail page, no resolution history view (no client function for history), no permission-aware UI. Every 409 on the minutes page opens the revision dialog regardless of its cause.
13. **No delete, cancel or supersede** for resolutions or minutes; cascades from `meetings`, `entities` and `tenants` still remove them, with their versions and history.
14. **Tests are handler-level.** `test_meetings_records.py` calls handlers with a fake session; there is no HTTP-level, database-backed, migration or frontend test.

---

## Mock Screens

| Mock image | Prompt | As-built page |
|---|---|---|
| `specs/mockscreens/08-meetings/8.5 resolution-master.png` | [resolution-master.md](../mockscreens/prompts/08-meetings/resolution-master.md) | `ResolutionsPage.tsx` — summary cards and filters follow the mock; the mock's template library (category, statutory reference, template version, Draft / Published / Archived) has no backend |
| `specs/mockscreens/08-meetings/8.3 draft-minutes.png` | [draft-minutes.md](../mockscreens/prompts/08-meetings/draft-minutes.md) | `MeetingMinutesPage.tsx` — header, agenda rail, content / attendance / resolutions / versions tabs, reviewer comments, linked filings, Save Draft, Outline from Agenda, Send for Review, Approve; no "Add Clause" |

The PR-024 mocks `8.1 agm.png`, `8.2 board-meetings.png` and `8.4 meetings-dashboard.png` in the same folder show resolution and minutes status inside meeting screens; `DESIGN.md` lists the 08-meetings folder in its mock-screen inventory.

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Domain model, business rules, architecture, platform-rule compliance |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-RES-*` requirements with status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria and sign-off |
| [API.md](API.md) | The thirteen endpoints, schemas, errors, planned endpoints |
| [DATABASE.md](DATABASE.md) | Five tables, columns, keys, indexes, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, screens, API calls, mock mapping, gaps |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, planned services |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, record immutability, threats, gaps |
| [TESTING.md](TESTING.md) | Test inventory, required tests, commands, smoke script |
| [MIGRATION.md](MIGRATION.md) | Revisions `0025_resolutions_minutes` and `0052_meetings_records`, upgrade / downgrade |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist from static review |

---

## Related Documentation

- [docs/secretarial/resolutions.md](../../docs/secretarial/resolutions.md)
- [docs/secretarial/minutes.md](../../docs/secretarial/minutes.md)
- [docs/secretarial/meetings.md](../../docs/secretarial/meetings.md)
- [docs/architecture/workflow-engine.md](../../docs/architecture/workflow-engine.md)
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md)
- [docs/database/audit.md](../../docs/database/audit.md)
- [docs/api/errors.md](../../docs/api/errors.md)
- [DESIGN.md](../../DESIGN.md) — look and feel for the two screens
- [SECURITY.md](../../SECURITY.md) — platform authentication and authorization behaviour
