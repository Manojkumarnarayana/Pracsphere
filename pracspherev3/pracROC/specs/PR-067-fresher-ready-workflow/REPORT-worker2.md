# PR-067 report: worker 2 (issues 10, 4, 5, 1, 2, 3, 12 and the meeting draft templates)

Date: 2026-11-01. Not deployed. Nothing was run against the live database or Docker stack; no browser test of the
live site (it does not have these changes). Tests: backend pytest (SQLite, in-memory), frontend tsc + Vitest.

## Issue 10: company context leakage
- **Cause.** Inside the company workspace, `DocumentsPage` filtered only the table by `entityId`; totals, the category
  chart, Recent Uploads and open requests used the unscoped firm-wide list. `MeetingsDashboardPage` filtered meetings but
  not "Recent Resolutions" or the compliance-trigger list, and loaded every company's data. `DocumentsDashboardPage`
  had the same pattern for its entity filter.
- **Backend authorization.** Checked separately: `/documents`, `/document-requests`, `/meetings/summary`, `/resolutions`
  and `/compliance/items` all filter by `tenant_id`. The leaked rows were other companies **of the same tenant**: a
  scoping bug, not a cross-tenant breach.
- **Fix.** `documentShared.inCompanyScope()` applied to everything on the documents pages (totals, charts, recent,
  requests, export); meetings dashboard queries pass `entity_id` to the API and recent resolutions / triggers are
  filtered by company. Other workspace sections (annual filing, compliance) checked: already scoped.
- **Files.** `frontend/src/pages/documents/{DocumentsPage,DocumentsDashboardPage}.tsx`, `components/documentShared.tsx`,
  `pages/meetings/MeetingsDashboardPage.tsx`.
- **Tests.** `pages/documents/components/companyScope.test.ts`.
- **Limitation.** `/document-requests` has no `entity_id` query parameter; it is filtered in the browser.

## Issue 4: false attendance and quorum
- **Cause.** `intelligence._quorum_for` defaulted every director missing from the register to `PRESENT`; the page said
  "Counted as Present by default". "Record Attendance" created every director as `PRESENT`. New attendees defaulted to
  `INVITED`, which the frontend mapped to `ABSENT`. General meetings used a client-side count against an optional
  `quorum_required` (usually blank → "Quorum not set"). The meeting row's quorum fields were written by the browser.
- **Fix.**
  - `NOT_RECORDED` is the default attendance (model, schema, quorum service). It never counts as present; when it could
    change the outcome the status is `NOT_DETERMINABLE` ("Quorum not determined") instead of met / not met.
  - One backend computation: `services/meetings/attendance.py meeting_quorum()`, served at
    `GET /meetings/{id}/quorum` and written to the meeting row (`quorum_present`, `quorum_status` MET / NOT_MET /
    NOT_DETERMINED) on every attendance change, so the meeting page, register, summaries and minutes agree.
  - Board: s.174 rule (existing `BOARD_QUORUM` data). General meetings: new `MEMBERS_QUORUM` rule in
    `compliance-rules/company/quorum.rules.json` (private 2 personally present; public tiers 5/15/30; only MEMBER and
    AUTHORISED_REPRESENTATIVE count; proxies never; `verified_by: null`). `quorum_required` on the meeting is now the
    number the Articles require (optional; raises the statutory number).
  - `POST /meetings/{id}/attendees/load-register`: board → directors in office on the meeting date; EGM/AGM → members
    from the register of members. All added as Not Recorded; nobody is marked present. Being a director never adds a
    member row.
  - Register UI: capacity is editable (Director, Member, Proxy, Authorised Representative, Invitee, Auditor, CS);
    attendance select starts at Not Recorded; "Counts to Quorum" follows the same rule as the server.
- **Files.** `backend/app/services/meetings/{quorum,attendance}.py`, `api/v1/meetings.py`, `api/v1/intelligence.py`,
  `models/meeting_attendee.py`, `schemas/meetings.py`, `compliance-rules/company/quorum.rules.json`;
  `frontend/src/api/meetings.ts`, `pages/meetings/MeetingDetailsPage.tsx`, `components/meetingDetails.ts`.
- **Tests.** `backend/tests/test_meeting_truthfulness.py` (fresh board meeting not quorate; load-register; recorded
  attendance drives quorum and the stored row; EGM from members, director-as-director and proxy not counted; Articles
  minimum), updated `tests/test_intelligence_api.py` (the old test asserted the bug), `meetingDetails.test.ts`.

## Issue 5: false future status
- **Cause.** Frontend `meetingStage()` showed NOTICE_SENT whenever `notice_date` was set (even in the future) and HELD
  whenever the date had passed. Recording a resolution with a date (meeting page always; Resolution Master whenever a
  date was entered — and picking a meeting filled its date) saved `result/status = PASSED`. The backend accepted any of it.
- **Fix.**
  - Migration `0090_meeting_lifecycle_facts`: `meetings.notice_dispatched_on`, `notice_dispatch_mode`, `held_on`
    (additive, nullable). `notice_date` stays the planned / issue date printed on the notice.
  - `services/meetings/lifecycle.py` + `POST /meetings/{id}/transitions` (CONFIRM_NOTICE_DISPATCH, MARK_HELD, CANCEL,
    REOPEN) with actual date, never in the future; each act writes `MeetingHistory` (who, when, note).
  - Evidence locks (allowed by the checklist rule, each with its reason): NOTICE_SENT needs a confirmed dispatch;
    HELD needs a past date; a resolution is PASSED only with a passing date not in the future and, for a meeting
    resolution, the meeting recorded as held and the date equal to the held date. Applied on create, PATCH and status
    edits. Historical entry: create with `meeting_status=HELD` / `notice_dispatched_on` in the past is accepted.
  - UI: "Confirm Notice Dispatched" and "Mark Held" buttons with a date modal; stage shows TO_CONFIRM for a past
    meeting not confirmed; resolutions are recorded as Proposed with an explicit Result select (Passed only once held),
    and a per-row "Record result". Resolution Master: explicit Result select; picking a meeting no longer fills a date.
  - **For worker 1:** `Resolution.result == "PASSED"` is now trustworthy for new writes (server-enforced).
- **Files.** `backend/migrations/versions/0090_meeting_lifecycle_facts.py`, `models/meeting.py`, `schemas/meetings.py`,
  `services/meetings/lifecycle.py`, `api/v1/meetings.py`, `api/v1/resolutions.py`; `frontend/src/api/meetings.ts`,
  `pages/meetings/{MeetingDetailsPage.tsx,components/meetingDetails.ts,components/meetingShared.tsx}`,
  `pages/resolutions/ResolutionsPage.tsx`, `components/ui/StatusTag.tsx`.
- **Tests.** `test_meeting_truthfulness.py` (future notice date stays SCHEDULED; NOTICE_SENT without dispatch 422;
  future dispatch 422; confirmed dispatch audited; future meeting cannot be held; historical entry; resolution passed
  only after held and on the held date; future-dated / circular future PASSED refused), `meetingDetails.test.ts`.
- **Limitation.** Rows already in the live DB with future-dated PASSED results are not changed (no data edits); they
  are re-checked the next time their result, date or meeting changes.

## Issue 1: wrong EGM notice
- **Cause.** `MeetingDetailsPage.generateNotice()` picked `AGM_NOTICE` for every general meeting; there was no EGM
  template, and the AGM template printed all items under "ORDINARY BUSINESS".
- **Fix.** `noticeTemplateFor()` maps BOARD / AGM / EGM to their own template. New `EGM_NOTICE`: "NOTICE OF
  EXTRA-ORDINARY GENERAL MEETING", s.100, SPECIAL BUSINESS with each recorded resolution as "an Ordinary / a Special
  Resolution" and its text, proxy and body-corporate notes, shorter-notice note only when applicable, and a s.102
  explanatory statement (capital-increase material facts with placeholders for figures, Articles clause and interest
  disclosure). AGM notice now splits ordinary business (accounts, dividend, rotation, auditors) from special business
  with its own statement. Incompatible template/meeting combinations are blocked in the UI (error banner, Generate
  disabled) and by the API (`POST /ai-drafting/jobs` → 422).
- **Files.** `frontend/src/pages/ai-drafting/{components/draftTemplates.ts,AiDraftingReviewPage.tsx}`,
  `pages/meetings/MeetingDetailsPage.tsx`, `backend/app/api/v1/ai_drafting.py`.
- **Tests.** `draftTemplates.test.ts` (template mapping and mismatch; EGM wording throughout, no AGM / s.96 / ordinary
  business; resolution type wording; statement), `test_meeting_truthfulness.py::test_agm_notice_cannot_be_prepared_from_an_egm`.

## Issue 2: source records not used
- **Cause.** The drafting page built the agenda only from its free-text box, so saved agenda items were ignored and
  `{{agenda_item}}` was left; recorded resolutions were never read; notices and certified copies were dated "today".
- **Fix.** The draft context now loads the meeting's saved agenda (used when the box is empty), recorded resolutions,
  attendance, notice date, held date and shorter-notice status. Business is built from resolutions plus agenda items no
  resolution covers (matched by subject, never by position). Dates kept apart: notice signature = recorded notice date
  (else `{{notice_date}}`), certified copies = `{{certification_date}}`, extracts = held date, minutes signing date
  separate. Missing facts stay `{{placeholders}}`; approval is blocked while any remain (frontend Approve now checks too,
  and `PATCH /ai-drafting/jobs/{id}` refuses APPROVED while the latest version has placeholders).
- **Draft-pack templates owned here:** Board notice + agenda (existing, fixed dates), EGM notice + explanatory
  statement, consent to shorter notice (`SHORTER_NOTICE_CONSENT`, with the AGM vs other-meeting consent test), certified
  Board resolution (uses the single passed resolution's text), certified members' resolution extract
  (`MEMBERS_RESOLUTION`, only PASSED resolutions), attendance and voting record (`ATTENDANCE_VOTING_RECORD`), Board and
  EGM minutes (issue 3). The capital-increase work-order pack in `services/documents/capital_increase_pack.py`
  (event-filing, worker 1's area) was not changed.
- **Tests.** `draftTemplates.test.ts` (notice date not generation date; agenda not duplicated; extract only passed;
  unrecorded attendance stays a placeholder; shorter-notice day count), `test_meeting_truthfulness.py::test_draft_with_unresolved_placeholders_cannot_be_approved`.

## Issue 3: incomplete minutes
- **Cause.** "Outline from Agenda" produced title + "Present" + per item "Discussion: / Decision:".
- **Fix.** `pages/resolutions/minutesDraft.ts buildMinutesDraft()` ("Draft from Meeting Records"): particulars (held
  date), attendance by capacity (members in person, authorised representatives, proxies, directors in attendance,
  invitees; leave of absence; absent), chairperson, quorum from the server computation, notice (planned date, confirmed
  dispatch, mode; shorter-notice consent; s.170 register at AGMs), each item with proposer / seconder, resolution type
  and text, recorded votes and result, conclusion, signature block (signing date, place, entry date). Every fact not on
  record is an explicit `{{confirmation}}`; nothing is invented. Approve / Mark Signed are disabled while confirmations
  remain or the meeting is not held; the server enforces the same (`PATCH /minutes/{id}` → 422) and refuses a future
  signing date. Mark Signed asks for the actual signing date and signatory instead of stamping today.
- **Files.** `frontend/src/pages/resolutions/{minutesDraft.ts,MeetingMinutesPage.tsx}`, `backend/app/api/v1/resolutions.py`.
- **Tests.** `minutesDraft.test.ts`, `tests/test_meetings_records.py::test_minutes_with_open_confirmations_cannot_be_approved_or_signed`
  (and the AI-minutes approval test now supplies a held meeting).

## Issue 12: dates, times and recovery
- **Cause (dates).** A shared `DateInput` (typed DD/MM/YYYY etc., invalid text kept with a field error, Enter does not
  submit) already existed and was used by company creation, but the meeting modal and most other forms used a raw
  antd `DatePicker format="DD MMM YYYY"`, which silently clears 10/11/2026. Times used `hh:mm A`, and dayjs's strict
  `A` only reads upper-case AM/PM.
- **Fix.** Meeting create, transition and Resolution Master dates use `DateInput` + `validDateRule` + `toIsoDate`; the
  meeting form has `preventEnterSubmitFromWidgets` and examples. `TIME_INPUT_FORMATS` / `parseTimeText` (any-case
  am/pm and 24-hour) in the shared module, used by the meeting time picker with a placeholder. 26 other files' raw
  pickers now parse all `DATE_INPUT_FORMATS` and display DD/MM/YYYY (worker 1's directories skipped:
  share-capital, share-certificates, event-filing, directors, entities).
- **Cause (Company Not Found).** Not reproducible here; code paths that produce it were fixed: (a) a remembered
  organisation that is no longer in the user's list was kept, so every request carried a stale `X-Tenant-ID` and records
  looked missing (and Retry failed again) → `reconcileActiveTenant()` in `AuthBootstrap`; (b) the workspace header said
  "Company not found" for any error, including a 401 during token refresh or a network error, and the entity query had
  `retry: false` → status-aware wording, a Retry link, default retry for transient errors, and a refetch when the access
  token is renewed.
- **Cause (blank Corporate Actions).** A lazy page import failing after a redeploy (stale hashed assets) had no error
  boundary. → `app/chunkRecovery.ts lazyPage()` reloads once (sessionStorage guard, 5-minute window, storage errors
  caught, so no reload loop) and `components/ui/PageErrorBoundary.tsx` shows a recovery screen; all 170 lazy pages in
  `App.tsx` and `WorkspaceSectionPage.tsx` use it. Autosaved workspace drafts survive the reload.
- **Tests.** `components/ui/DateInput.test.ts` (time parsing; 10/11/2026 = 10 Nov 2026), `app/chunkRecovery.test.ts`,
  `features/auth/tenantChoice.test.ts`.
- **Limitation.** Pages still on raw pickers revert unreadable text on blur (antd behaviour); only `DateInput` keeps it
  with an error. Worker 1's directories still use `DD MMM YYYY` display.

## Test results (2026-11-01)
- Backend full suite, 3 shards: 569 + 412 + 547 passed, **1 failed**:
  `test_audit_runner_rules.py::test_merge_migrations_with_several_parents_form_one_head` — caused by worker 1's
  `0092_form_instance_event_workspace` (`down_revision = "0091_placeholder"`). My `0090` now revises
  `0088_certificate_paid_up_per_share`; re-link it to `0089` if Batch A adds one, and move the audit pin in the final pass.
- Frontend `tsc --noEmit`: clean except one error in worker 1's `pages/share-capital/components/CapitalIncreaseModal.test.tsx`.
- Vitest (my areas: app, features, components, layouts, meetings, resolutions, ai-drafting, documents, entities):
  39 files, 218 tests passed.

## Legal questions for Sai (all rule data has `verified_by: null`)
1. Members' quorum for private companies: s.103 (2 personally present) applies unless the Articles provide otherwise
   (2015 exemption). Confirm, and whether authorised representatives of body corporates count as "personally present".
2. 21 clear days for EGM notice and the 95% consent rule for shorter notice (majority in number + 95% of paid-up for
   non-AGM; 95% of members for AGM): confirm wording in `compliance-rules/company/meeting-notice.rules.json`.
3. EGM notice and s.102 statement wording (including the capital-increase material facts) and the AGM split of ordinary
   vs special business by keyword: confirm the house style.
4. SS-1 / SS-2 applicability to private companies for the minutes layout (proposer/seconder, entry date, s.118 30-day
   entry) — confirm which parts are mandatory.
5. Board shorter notice (s.173(3), urgent business with independent director) is noted in rule data only; no lock is applied.
