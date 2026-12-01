# Minutes

This document explains minutes of Board, committee and general meetings under the Companies Act 2013 (section 118) and Secretarial Standards SS-1 and SS-2, for an engineer new to Indian corporate compliance: what minutes must contain, how they are drafted, circulated, finalised and signed, how the minutes book is kept and numbered, when minutes may and may not be altered, and how long they are preserved. It then maps these concepts to the PR-025 `meeting_minutes`, `meeting_minutes_versions` and `meeting_minutes_comments` tables and the resolutions router, and lists what the code does not yet enforce. It is for engineers working on the meeting workflow and for reviewers checking evidence immutability.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

## Why minutes matter

Minutes are the legal evidence of what a meeting decided. Section 118(8) treats minutes kept in accordance with the section as evidence of the proceedings, and under section 118(9) a meeting whose minutes are properly kept is presumed to have been duly called and held. Every certified true copy of a resolution attached to an MCA form (MGT-14, PAS-3, DIR-12, ADT-1 and others) is extracted from signed minutes. Section 118(12) makes tampering with minutes an offence. For a filing platform this means a signed minute is filing evidence and must never be silently overwritten (platform rule 6).

## Contents of minutes

The orientation list below follows section 118 and SS-1 / SS-2; the exact list is held in the Secretarial Standards and must be treated as configurable.

| Element | Board / committee (SS-1) | General meeting (SS-2) |
| --- | --- | --- |
| Heading | Serial number and type of meeting, company name, day, date, venue, start and end time | Same, plus whether AGM or EGM |
| Chairperson | Name of the chairperson of the meeting | Name, and how the chairperson was elected |
| Attendance | Directors present (in person or by video conference), company secretary, invitees and their capacity, leave of absence granted | Directors and KMP present, number of members present in person and by proxy, authorised representatives |
| Quorum | Record that quorum was present | Record that quorum was present at the start and throughout |
| Business | Each agenda item, a fair and correct summary of the proceedings, the resolution text where passed, and the names of directors who dissented or abstained | Each item, the resolution text, the type of resolution, and the result of voting (show of hands, poll, e-voting) |
| Interests | Directors who were interested in an item and did not participate | Not applicable in the same form |
| Closure | Time of conclusion | Time of conclusion |

Minutes must not contain matter that the chairperson reasonably regards as defamatory, irrelevant or detrimental to the company's interests (section 118(5)); the chairperson has absolute discretion over such exclusions.

## Drafting, circulation, finalisation and signing timeline

```text
Meeting concludes (day 0)
  |
  +-- Draft prepared by the company secretary (or a person the Board authorises)
  |
  +-- SS-1: draft circulated to all directors within 15 days            [Board / committee]
  |        directors send comments within 7 days of the date of circulation
  |
  +-- Minutes entered in the minutes book within 30 days                 [section 118(1)]
  |
  +-- Signing
        Board / committee: by the chairperson of the meeting, or by the chairperson
                           of the next meeting, and in any case dated
        General meeting:   by the chairperson of the meeting within 30 days of its conclusion;
                           if the chairperson dies or is unable to sign, by a director
                           duly authorised by the Board
```

Each page of the minutes book is initialled or signed and the last page of each meeting's minutes is signed and dated. Minutes may be maintained in electronic form with electronic signatures, subject to the electronic-records provisions of the Companies (Management and Administration) Rules, 2014 (Rules 27 and 28, orientation). The 15-day, 7-day and 30-day periods are orientation values; they belong in compliance rules, not in code.

## Minutes book and numbering

- Separate minutes books are kept for general meetings, Board meetings and each committee; resolutions passed by circulation and by postal ballot are recorded in the minutes of the next meeting or in the general-meeting minutes book respectively.
- Pages are consecutively numbered and the book is bound or, if loose-leaf, bound at reasonable intervals. In electronic form, the system must prevent re-ordering or substitution of pages.
- Meetings are numbered serially (for example the 45th Board meeting), and many companies number resolutions within a meeting (see `resolutions.md`).
- Minutes books are kept at the registered office (or another place approved by the Board for Board minutes). Members may inspect general-meeting minutes and obtain copies (section 119); Board minutes are not open to members.

## Alteration rules

Once entered in the minutes book and signed, minutes are not altered. SS-1 and SS-2 allow a correction only by express approval at a subsequent meeting, and that approval is itself recorded in the minutes of the subsequent meeting. The original text stays in the book. A platform therefore needs:

1. A draft state in which text can change freely, with comments from directors.
2. A finalised and signed state in which the text is read-only.
3. A correction path that creates a new, linked record pointing to the subsequent meeting that approved it, while the signed text remains visible.

## Preservation

Minutes of all meetings are preserved permanently (SS-1 and SS-2), in physical or electronic form. Where the company's registered office moves or the company changes custodians, the books move with it. A platform should treat signed minutes and their scans as permanent evidence with no delete path for ordinary users.

## How PracROC models this

### Tables (PR-025 migration `0025_resolutions_minutes`, extended by `0052_meetings_records`)

| Table | Model file | Notes |
| --- | --- | --- |
| `meeting_minutes` | `backend/app/models/meeting_minutes.py` | One row per meeting, enforced by unique constraint `uq_meeting_minutes_tenant_meeting` on (`tenant_id`, `meeting_id`). Columns: `minutes_text`, `draft_status` (default `DRAFT`), `review_status` (default `PENDING`), `approval_status` (default `PENDING`), `signing_status` (default `UNSIGNED`), `approved_on`, `signed_on`, `signatory_name`, `document_reference`, `notes`, `version_number`, `ai_source_reference` |
| `meeting_minutes_versions` | `backend/app/models/meeting_minutes_version.py` | Append-only snapshot of text, all four statuses, dates, signatory and document reference after each tracked change, with `event_type`, `change_note`, `changed_by_user_id`, `changed_by_name`. Added by `0052_meetings_records` |
| `meeting_minutes_comments` | `backend/app/models/meeting_minutes_comment.py` | Reviewer comments: `comment_text`, `status` (default `OPEN`), `author_user_id`, `author_name`, `resolved_at`, `resolved_by_name`. Added by `0052_meetings_records` |

All three carry an indexed `tenant_id` and cascade on tenant and meeting delete; versions and comments also cascade on delete of their `meeting_minutes` row (`minutes_id`), and `changed_by_user_id` / `author_user_id` are `SET NULL` on user delete. The four status columns are free-text `String(40)` values that the router upper-cases; there is no enumeration.

### Endpoints (`backend/app/api/v1/resolutions.py`, prefix `/api/v1`)

| Method | Path | Behaviour as built |
| --- | --- | --- |
| GET | `/meetings/{meeting_id}/minutes` | Returns the minutes or `null`; meeting must belong to the tenant |
| POST | `/meetings/{meeting_id}/minutes` | `require_admin`; 409 `Minutes already exist for this meeting` on the unique constraint; writes version event `MINUTES_CREATED` |
| PATCH | `/minutes/{minutes_id}` | `require_admin`; see rules below |
| GET | `/meetings/{meeting_id}/minutes/versions` | Version log, newest first |
| GET / POST | `/meetings/{meeting_id}/minutes/comments` | Comments are attributed to the caller; POST needs `require_admin` and existing minutes |
| PATCH | `/minutes-comments/{comment_id}` | Sets `status`; `RESOLVED` stamps `resolved_at` and `resolved_by_name` |

### Immutability rules actually enforced in `update_minutes`

- `minutes_are_record` treats minutes as a record when `signing_status == "SIGNED"` or `approval_status == "APPROVED"`.
- Changing the text of a record without a `revision_note` returns 409 (`Approved or signed minutes are a record...`).
- With a revision note, the change becomes event `REVISION_STARTED`: the signed state is kept as an earlier row in `meeting_minutes_versions`, the live row is reset to `DRAFT` / `PENDING` / `PENDING` / `UNSIGNED` with `approved_on` and `signed_on` cleared, and status fields sent in the same request are ignored.
- Other events: `TEXT_UPDATED` (draft text change, `version_number` incremented), `STATUS_CHANGED`, `DETAILS_UPDATED`, and `BASELINE` for minutes created before versioning existed.
- AI provenance: when `ai_source_reference` is set, approval (`APPROVED`) is refused with 409 unless `review_status` is in `HUMAN_REVIEWED_STATUSES = {"REVIEWED", "APPROVED", "COMPLETED"}`; once recorded, `ai_source_reference` cannot be cleared. Nothing in PR-043 (`/ai-drafting/jobs`) writes this field automatically; the caller supplies the reference.

These behaviours are covered by tests in `backend/tests/test_meetings_records.py` (for example `test_signed_minutes_text_cannot_be_overwritten_without_a_revision_note`, `test_ai_drafted_minutes_cannot_be_approved_before_human_review`); the tests were not executed in this review.

### Frontend

`#meetings/<uuid>/minutes` renders `frontend/src/pages/resolutions/MeetingMinutesPage.tsx`, which is wired to the API through `frontend/src/api/resolutions.ts` (`getMinutesRecord`, `createMinutes`, `updateMinutes`, `listMinutesVersions`, `listMinutesComments`, `addMinutesComment`, `updateMinutesComment`, `listResolutions`) and to `getMeeting`, `listMeetingAgenda` and `listMeetingAttendees`. As built:

- **Save Draft** creates the minutes on first save, then patches `minutes_text`.
- **Outline from Agenda** fills the editor in the browser with a heading, the present attendees, the chairperson and one "Discussion / Decision" block per agenda item; nothing is generated on the server.
- **Send for Review** sets `review_status` to `IN_REVIEW`.
- **Approve Minutes** (disabled while review comments are open) sends `approval_status: APPROVED`, `review_status: REVIEWED`, `draft_status: FINAL` and today's `approved_on`.
- **Mark Signed** (enabled only once approved) sends `signing_status: SIGNED`, today's `signed_on` and the meeting's `chairperson_name` as `signatory_name`.
- Editing approved or signed text opens a modal that asks for a revision note (at least five characters) and sends it as `revision_note`.
- Tabs show content, attendance, the meeting's resolutions and the version history; reviewer comments can be added and marked `RESOLVED`.

These are UI conveniences over the free-text status fields. The server does not require them in this order. The mock screen `specs/mockscreens/08-meetings/8.3 draft-minutes.png` (prompt `specs/mockscreens/prompts/08-meetings/draft-minutes.md`) also asks for generated clauses, an "Add Clause" action, action items and linked compliance; none of these exists.

## Gaps

1. **No timeline enforcement.** Nothing computes the SS-1 circulation window, the comment window or the 30-day signing deadline from `meetings.meeting_date`; no reminder is generated.
2. **Status values are not a state machine.** Four independent free-text statuses can be set in any combination (for example `SIGNED` while `review_status` is `PENDING` for non-AI minutes). There is no maker-checker between approval and signing.
3. **Signing is a label.** `signing_status`, `signed_on` and `signatory_name` are typed in; there is no link to a DSC or e-signature (PR-023), no check that the signatory was the chairperson, and `document_reference` is a free string rather than an immutable document version (PR-013).
4. **Correction path differs from SS-1.** A revision reopens the same row as a draft; it is not linked to the subsequent meeting that approved the alteration.
5. **No minutes book.** There is no page numbering, book per meeting type, or bound export; minutes of circular resolutions and postal ballots have no home.
6. **Version history is not tamper-evident** and there is no central audit log (`backend/app/audit/*` are placeholders). `require_admin` is a role check; no permission codes are used.
7. **No server-side generation from agenda.** The page's "Outline from Agenda" is a client-side text skeleton; the server does not seed minutes from `meeting_agenda_items`, attendance or resolutions, and nothing links a minutes paragraph to an agenda item or resolution.
8. **Signing in the UI is a button.** "Mark Signed" stamps today's date and the meeting's recorded chairperson name; it does not capture a signature or check who clicked it.

## Related

- Specs: [`../../specs/PR-025-resolutions-minutes/README.md`](../../specs/PR-025-resolutions-minutes/README.md), [`../../specs/PR-024-meetings/README.md`](../../specs/PR-024-meetings/README.md), [`../../specs/PR-043-ai-drafting/README.md`](../../specs/PR-043-ai-drafting/README.md), [`../../specs/PR-013-documents/README.md`](../../specs/PR-013-documents/README.md), [`../../specs/PR-023-dsc/README.md`](../../specs/PR-023-dsc/README.md)
- Sibling docs: [`meetings.md`](meetings.md), [`agendas.md`](agendas.md), [`attendance.md`](attendance.md), [`resolutions.md`](resolutions.md)
- AI: [`../ai/drafting.md`](../ai/drafting.md), [`../ai/human-review.md`](../ai/human-review.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
