# Notices

This document explains the notice that convenes a Board, committee or general meeting under the Companies Act 2013 and Secretarial Standards SS-1 and SS-2: who must receive it, the notice-period concepts, shorter notice, mandatory contents, the explanatory statement for special business, the modes of service and the proof of dispatch a company keeps. It then states precisely how far PracROC models notices today (one date column on `meetings`, an empty `templates/notices/` folder, a document-template module with a `NOTICES` category, and the PR-043 AI drafting jobs) and what the target design is. It is for engineers building the meeting workflow and for reviewers checking that nothing in the UI hard-codes a notice period.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

## What a notice is

A notice is the written call to a meeting. Without a valid notice the meeting, and every resolution passed at it, is open to challenge; with a valid notice and proof that it was served, the company can show that every person entitled to attend had the chance to do so. Notice therefore has three evidentiary parts: the document itself (with agenda and explanatory statement), the recipient list as at the record date, and the proof of service.

## Recipients

| Meeting | Who must be served (orientation) |
| --- | --- |
| Board / committee | Every director, including those outside India (section 173(3); SS-1 says at the address registered with the company, by hand, post, courier or electronic means) |
| General meeting | Every member, the legal representative of a deceased member and the assignee of an insolvent member, the auditor(s), and every director (section 101(3)); SS-2 extends the list to others such as the secretarial auditor and debenture trustees where they exist, and listed companies also inform the stock exchanges |
| Class meeting | Holders of that class |

Accidental omission to give notice to, or non-receipt by, a member or other person does not invalidate the proceedings (section 101(4)), which is why proof of dispatch, not proof of receipt, is the operative evidence.

## Notice-period concepts

| Meeting | Orientation value | Shorter notice |
| --- | --- | --- |
| Board / committee | Not less than seven days' notice in writing (section 173(3)); SS-1 counts these as clear days excluding the day of dispatch and the day of the meeting | Permitted to transact urgent business, subject to the presence of at least one independent director (if the company has one) or ratification by one; SS-1 adds that notice must still be given to every director |
| General meeting | Not less than clear 21 days' notice in writing or by electronic mode (section 101(1)); "clear" excludes the day of service and the day of the meeting, and a further period is conventionally added for service by post | Permitted with consent of the prescribed proportion of members entitled to vote (the 95 % threshold concept; the exact test differs for AGMs and other general meetings after the 2017 amendment) given in writing or electronically before or at the meeting |
| Postal ballot | Notice despatched and voting window of 30 days from dispatch (Rule 22 of the Companies (Management and Administration) Rules, 2014) | Not applicable |

The period, the counting convention and the shorter-notice thresholds are compliance rules by entity class; they must not be constants in UI or router code.

## Contents

A general-meeting notice states the place, date, day and hour of the meeting and the statement of business to be transacted (section 101(2)). SS-2 adds the route map for the venue, the proxy statement printed prominently ("a member entitled to attend and vote is entitled to appoint a proxy… a proxy need not be a member"), the e-voting instructions and cut-off date where e-voting applies, the record date or book-closure dates, and the instructions for authorised representatives of bodies corporate. A Board-meeting notice states the serial number, day, date, time, venue and mode (physical, video conference or both) and is accompanied by the agenda and notes on agenda (see `agendas.md`).

## Explanatory statement for special business

Section 102 requires a statement annexed to the notice for every item of **special business** setting out all material facts, the nature of concern or interest, financial or otherwise, of every director, manager, other key managerial personnel and their relatives, and any other information needed to understand the item. At an AGM, four items are **ordinary business** (consideration of the financial statements and the reports of the Board and auditors; declaration of dividend; appointment of directors in place of those retiring; appointment of and fixing remuneration of auditors) and everything else is special; at any other general meeting all business is special. Where an item concerns another company in which a director or KMP holds more than the prescribed shareholding (two per cent concept), that shareholding is disclosed too. Benefits obtained because of non-disclosure must be held in trust for the company, so the explanatory statement is drafted carefully and preserved with the notice.

## Service modes and proof of dispatch

| Mode | Evidence to keep |
| --- | --- |
| Hand delivery | Acknowledgement on the office copy |
| Registered post / speed post / courier | Postal receipt or courier docket with dispatch date; register of dispatch |
| Electronic mode (e-mail to the address registered with the company, under section 20 and Rule 18 of the Management and Administration Rules) | Sent-item log with timestamp, recipient address and attachment; bounce reports; SS-2 asks the company to keep proof of sending for the record |
| Advertisement / website | Newspaper cutting; website publication record (listed companies and postal ballots) |

The proof of dispatch is what the secretarial auditor and the Registrar ask for. SS-1 and SS-2 expect the proof of sending and delivery to be kept for a period the Board decides, subject to a minimum (three years from the meeting is the orientation value), and office copies of the notice, agenda and notes on agenda to be preserved for longer (as long as they remain current or eight financial years, whichever is later, is the orientation value). Minutes themselves are preserved permanently; see `minutes.md`.

## How PracROC models this

### As built

| Piece | Where | What exists |
| --- | --- | --- |
| Notice date | `meetings.notice_date` (`Date`, nullable) in `backend/app/models/meeting.py`; settable through `POST`/`PATCH /api/v1/meetings` | The only notice field. No notice status, no recipient list, no dispatch record, no shorter-notice consent, no computed gap between `notice_date` and `meeting_date` |
| Notice templates folder | `templates/notices/.gitkeep` | Empty. The repository `templates/` tree (`agendas`, `agreements`, `aoa`, `certificates`, `minutes`, `moa`, `notices`, `reports`, `resolutions`) holds only `.gitkeep` files |
| Document templates module | `backend/app/api/v1/document_templates.py` (tag `document-templates`), models `document_template.py` and `document_template_version.py`, migration `0052_documents_slice` | Tenant-owned templates with `category` validated against `TEMPLATE_CATEGORIES` in `backend/app/schemas/document_templates.py` (`AGENDAS`, `AGREEMENTS`, `AOA`, `CERTIFICATES`, `MINUTES`, `MOA`, `NOTICES`, `REPORTS`, `RESOLUTIONS`); generated template codes for notices take the `NTC` prefix (`CODE_PREFIXES` in the router). Status moves `DRAFT` → `PUBLISHED` → `ARCHIVED` through `/document-templates/{template_id}/publish`, `/archive`, `/unarchive`; versions are snapshotted on publish and can be restored. `POST /document-templates/render` fills `{{merge_fields}}` from `backend/app/services/documents/merge_fields.py` |
| Merge fields relevant to notices | `MERGE_FIELDS` in `backend/app/services/documents/merge_fields.py` | `company_name`, `cin`, `registered_office`, `roc` and other entity values come from the entity (`source` `ENTITY`); `meeting_date`, `meeting_time`, `meeting_type`, `meeting_venue` are `INPUT` fields "Entered at generation" — they are not read from the `meetings` table |
| Template screens | `#templates` → `frontend/src/pages/templates/TemplateLibraryPage.tsx`, `#templates/editor` → `TemplateEditorPage.tsx` | Both render `PendingScreen`; the template API has no wired UI |
| AI-drafted notices | `backend/app/api/v1/ai_drafting.py` (`/api/v1/ai-drafting/jobs`, `/versions`, `/history`), model `backend/app/models/ai_drafting_job.py` | A job has free-text `drafting_type` (String 100; the test suite uses `BOARD_RESOLUTION`), `template_reference`, `source_reference_type`/`source_reference_id`, `status` (default `QUEUED`) and `review_status` (default `PENDING`). No provider is called (`backend/app/ai/*` are placeholders). Draft versions (`/ai-drafting/jobs/{job_id}/versions`) carry a status that a person changes, and a status change records the caller as `reviewer_reference`; nothing promotes a draft into a meeting record. Nothing links a job to `meetings.notice_date` |
| Dispatch channel | `backend/app/api/v1/communications.py` (PR-037) with `communication_threads`, `communication_messages` (`channel`, `status` default `DRAFT`, `sent_at`, `delivered_at`, `provider_name`, `external_message_reference`, `document_reference`) and `communication_recipients` (`recipient_type`, `address`, `contact_reference_type/id`) | A message log that could hold proof of dispatch, but no e-mail provider is integrated and nothing on the meetings side creates a thread or message |

There is no `meeting_notices` table, no notice status on `meetings`, no recipient snapshot and no check of the notice period. The Board Meetings and AGM mock screens (`specs/mockscreens/prompts/08-meetings/board-meetings.md`, `agm.md`) ask for a "Generate Notice" action and a "Notice status" column / `Notice Issued` state. Neither exists as stored data. The only notice signal in the UI is derived: `MeetingsDashboardPage.tsx` tags an upcoming meeting "Notice Pending" when `notice_date` is empty, and the create-meeting modal (`frontend/src/pages/meetings/components/meetingShared.tsx`) lets the user enter a notice date.

### Target design (not yet implemented)

```text
meetings ──< meeting_notices            (one per issue; re-issue creates a new row)
               ├── notice_status        DRAFT → APPROVED → DISPATCHED → (WITHDRAWN)
               ├── template_version_id  -> document_template_versions (PUBLISHED only)
               ├── document_id          -> documents (rendered notice, immutable version)
               ├── notice_period_rule   -> compliance_rules (period, counting basis, shorter-notice threshold)
               ├── shorter_notice flag  + consent evidence document_id
               └──< meeting_notice_recipients   (snapshot of directors / members / auditor
                                                 as at record date; address; channel;
                                                 communication_message_id; dispatched_at;
                                                 proof_document_id)
```

Design rules for whoever builds it:

1. Recipient lists are snapshots taken from PR-009 (directors), PR-010 (members, `ShareholderRegisterRow`) and PR-011 (auditors) at issue time, never live joins, so that a later cessation does not rewrite who was served.
2. The notice period is evaluated by the rule engine from `notice_date`, `meeting_date`, entity class and meeting type; the UI shows the result and the rule version, nothing more.
3. The rendered notice, its explanatory statement and every proof of dispatch are `documents` rows with immutable versions (platform rule 6); re-issue adds a new notice row rather than editing the old one.
4. AI-drafted notice text (PR-043) enters `meeting_notices` only after `review_status` records a human review, mirroring the `ai_source_reference` guard already built for minutes in `backend/app/api/v1/resolutions.py`.
5. Dispatch goes through the PR-037 communications adapter so that `sent_at`, `provider_name` and `external_message_reference` form the proof of sending.

## Gaps

1. `notice_date` is the entire notice model; there is no status, recipient list, dispatch record or consent for shorter notice.
2. No notice period is computed or validated against a rule; `notice_date` may be after `meeting_date` without error.
3. `templates/notices/` is empty and the template screens are placeholders, so no standard Board, AGM, EGM or postal-ballot notice exists in the product.
4. Template merge fields for meetings are typed in at generation time rather than drawn from the meeting record, so a generated notice can disagree with the meeting it is for.
5. The explanatory statement has no home: agenda items (`meeting_agenda_items.description`) are the only place to put it, and nothing marks an item as special business (see `agendas.md`).
6. No proof-of-dispatch linkage between a meeting and `communication_messages`; no e-mail provider is integrated.

## Related

- Specs: [`../../specs/PR-024-meetings/README.md`](../../specs/PR-024-meetings/README.md), [`../../specs/PR-013-documents/README.md`](../../specs/PR-013-documents/README.md), [`../../specs/PR-037-communications/README.md`](../../specs/PR-037-communications/README.md), [`../../specs/PR-043-ai-drafting/README.md`](../../specs/PR-043-ai-drafting/README.md), [`../../specs/PR-014-compliance-engine/README.md`](../../specs/PR-014-compliance-engine/README.md)
- Sibling docs: [`meetings.md`](meetings.md), [`agendas.md`](agendas.md), [`proxy.md`](proxy.md), [`minutes.md`](minutes.md)
- AI and documents: [`../ai/drafting.md`](../ai/drafting.md), [`../ai/human-review.md`](../ai/human-review.md), [`../architecture/document-engine.md`](../architecture/document-engine.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
