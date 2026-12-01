# Event-based filing (companies)

This document explains event-driven ROC filings under the Companies Act, 2013: filings that are due because something happened in the company (a director joined, capital was increased, a charge was created, the registered office moved) rather than because a financial year ended. It describes the common shape of every such filing (trigger, approval, form, time limit, evidence), lists the common events and their forms, and maps the concepts to the PracROC event-filing workspace (PR-020) and the compliance engine (PR-014). It is written for an engineer new to Indian corporate compliance. Each event family has its own document: [`director-events.md`](director-events.md), [`capital-events.md`](capital-events.md), [`charge-events.md`](charge-events.md), [`auditor-events.md`](auditor-events.md) and [`registered-office-events.md`](registered-office-events.md).

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

## The anatomy of an event filing

Every event filing follows the same five-part pattern. The details differ by event, but the chain does not.

```text
 Trigger            Approval / resolution           Form                Time limit            Evidence
 ───────            ─────────────────────           ────                ──────────            ────────
 the event   ──►   Board resolution, or members'  ──►  e-form on the  ──►  counted from the  ──►  SRN, challan,
 (date it            resolution (ordinary or           MCA V3 portal,      event date or the      acknowledgement /
  happened)          special), or an order of          signed with DSC,    resolution date        approval mail, filed
                     the Regional Director / NCLT      with attachments                           copy, register update
```

| Part | What it means | Why it matters for software |
| --- | --- | --- |
| Trigger | The legal event and its effective date (appointment date, allotment date, date the charge was created) | The due date is counted from it; it must be captured as a date, not inferred |
| Approval | The corporate approval that makes the event valid: a Board resolution, an ordinary or special resolution of members, or an external order | Special resolutions and certain Board resolutions themselves need an MGT-14 filing (s.117), so one event can produce two filings |
| Form | The prescribed e-form (DIR-12, SH-7, PAS-3, CHG-1, ADT-1, INC-22, MGT-14 …) with mandatory attachments and a certifying professional where required | Field sets and attachment rules change with form versions; they belong in versioned form definitions (PR-017) |
| Time limit | Usually 30 days, sometimes 15 (ADT-1, PAS-3 for private placement) or 60; late filing attracts additional fees under s.403 and, for some forms, a condonation route | Due dates must come from versioned compliance rules (PR-014), not from UI code |
| Evidence | SRN and challan on payment, then the approval or acknowledgement; the company then updates its statutory registers | Evidence is permanent and must never be overwritten (platform rule 6) |

Additional fees for late filing are set by the Companies (Registration Offices and Fees) Rules, 2014 and differ between forms (a slab multiple of the normal fee for most forms; special regimes for some, such as charge forms). Treat every amount as rule data.

## Common events and forms

| Event | Typical approval | Form(s) | Orientation time limit | Detail in |
| --- | --- | --- | --- | --- |
| Appointment of director / additional director | Board (s.161) or members (s.152); consent in DIR-2 | DIR-12 | 30 days from appointment | [`director-events.md`](director-events.md) |
| Change in designation (regularisation, MD / WTD) | Members at general meeting; Board for MD / WTD with members' approval (s.196) | DIR-12; MGT-14 where the resolution requires it; MR-1 for some managerial appointments in public companies | 30 days | [`director-events.md`](director-events.md) |
| Resignation of director | Notice to the company (s.168) | DIR-12 by the company; DIR-11 optionally by the director | 30 days | [`director-events.md`](director-events.md) |
| Removal of director | Ordinary resolution with special notice (s.169) | DIR-12 | 30 days | [`director-events.md`](director-events.md) |
| Increase / alteration of authorised capital | Members (s.61), plus articles authority | SH-7 (and MGT-14 if a special resolution was passed) | 30 days | [`capital-events.md`](capital-events.md) |
| Allotment of shares (rights, bonus, private placement, ESOP) | Board; members' special resolution for preferential / private placement and ESOP | PAS-3 (MGT-14 for the special resolution; PAS-4 / PAS-5 records for private placement) | 30 days; 15 days for private placement under s.42 | [`capital-events.md`](capital-events.md) |
| Creation / modification of charge | Board (borrowing powers s.179 / s.180) | CHG-1 (CHG-9 for debentures) | 30 days, extendable with additional fees | [`charge-events.md`](charge-events.md) |
| Satisfaction of charge | Lender's no-dues / satisfaction | CHG-4 | 30 days | [`charge-events.md`](charge-events.md) |
| Appointment of auditor (incl. casual vacancy) | Members at AGM; Board for first auditor and most casual vacancies | ADT-1 | 15 days from the meeting | [`auditor-events.md`](auditor-events.md) |
| Resignation / removal of auditor | Auditor's notice; special resolution and Central Government approval for removal | ADT-3 (by the auditor); ADT-2 (removal application) | ADT-3 within 30 days of resignation | [`auditor-events.md`](auditor-events.md) |
| Change of registered office | Board (within local limits); special resolution (outside local limits); Regional Director approval (change of ROC or state) | INC-22; MGT-14; INC-23; INC-28 | INC-22 within 30 days of the change | [`registered-office-events.md`](registered-office-events.md) |
| Special resolutions and specified Board resolutions | Members or Board | MGT-14 (s.117) | 30 days from passing | this document |
| Change of name, conversion, alteration of objects | Special resolution, Central Government / ROC approval | INC-24, INC-27, MGT-14 | varies | not modelled separately |

MGT-14 is the connective tissue of event filing. Section 117 requires every special resolution, and the resolutions listed in s.117(3) including several Board resolutions under s.179(3), to be filed within 30 days. Private companies are exempted from filing s.179(3) Board resolutions by notification; the exemption list itself is rule data.

## How PracROC models this

### Event filing workspace (PR-020)

- Table `event_filing_workspaces` (`backend/app/models/event_filing_workspace.py`, migration `backend/migrations/versions/0020_event_filing.py`, `down_revision = "0019_annual_filing"`). Columns: `entity_id` (FK `entities`, cascade), `financial_year_id` (FK `entity_financial_years`, set null), `compliance_item_id` (FK `compliance_items`, set null), `event_type` (`String(100)`), `event_category` (`String(80)`), `event_date` (required), `filing_due_date`, `form_code`, `workspace_status` (default `"NOT_STARTED"`), `readiness_status` (default `"NOT_READY"`), `related_reference_type` / `related_reference_id` (free text), `notes`. All tenant-scoped through `tenant_id`.
- Table `event_filing_checklist_items`: `code`, `title`, `category`, `sort_order`, `required`, `completed`, `status` (default `"PENDING"`), `related_reference_type/_id`, `notes`. `create_event_filing` in `backend/app/api/v1/event_filings.py` seeds the same six items for every event: `EVENT_DATA`, `BOARD_APPROVAL`, `DOCUMENTS`, `FORM_PREP`, `VALIDATION`, `FINAL_REVIEW`. The list is hard-coded in the router, not derived from the event type or form.
- Table `event_filing_history`: `event_type`, `from_status`, `to_status`, `event_at`, `user_id`, `notes`. The router writes `WORKSPACE_CREATED` on create and `WORKSPACE_STATUS_CHANGED` when `workspace_status` changes; other changes are only historised if a client posts a history row.
- Routes (`tags=["event-filings"]`, prefix `/api/v1`): `GET /event-filings` (filters including `status`), `GET /event-filings/tracking` (workspaces plus `checklist_total` / `checklist_completed`), `POST /event-filings`, `GET|PATCH /event-filings/{workspace_id}`, `GET|POST /event-filings/{workspace_id}/checklist`, `PATCH /event-filings/{workspace_id}/checklist/{item_id}`, `GET|POST /event-filings/{workspace_id}/history`. `validate_links` rejects an entity, financial year or compliance item from another tenant with 400. Writes use the router's local `require_admin` (`membership_role` in `{owner, admin, superuser}`); reads need tenant membership through `X-Tenant-ID`.
- Status strings (`event_type`, `event_category`, `workspace_status`, `readiness_status`, checklist `status`) are free text, upper-cased on write and not validated against an enumeration.

### Frontend

- `#event-filings` → `frontend/src/pages/event-filing/EventFilingDashboardPage.tsx`: wired through `frontend/src/api/eventFilings.ts` (`listEventFilingTracking`, `createEventFiling`). It shows summary cards, filters (entity, event type, form, status, search), a tracking table, CSV export and a "Create Event" modal whose category options are `CORPORATE_EVENT`, `DIRECTOR_CHANGE`, `SHARE_CAPITAL`, `CHARGE`, `AUDITOR`, `OTHER`. "Prepare Form" navigates to `#mca/forms`.
- `#event-filings/<id>` → `EventFilingWorkspacePage.tsx`: wired but read-only (workspace details, checklist progress, history; no status change or checklist toggle).
- Two module pages open event workspaces for their own events and tick checklist items through `updateEventFilingChecklistItem`: `#directors/appointments` (`AppointmentWorkflowPage.tsx`, event type `DIRECTOR_APPOINTMENT`, category `DIRECTOR_CHANGE`, reference type `director_appointment`) and `#share-capital/pas-3` (`Pas3WorkspacePage.tsx`, category `SHARE_CAPITAL`, form `PAS-3`, then sets `event_filing_workspace_id` on the allotment).
- Mock screen `specs/mockscreens/06-mca-roc/6.3 event-based-filing.png`, prompt `specs/mockscreens/prompts/06-mca-roc/event-based-filing.md` (responsible user, reviewer, signatory, risk, status set Draft … Overdue, actions Validate / Send for Review / Mark Filed).

### Links to other modules

- Compliance engine (PR-014): `compliance_rules` has `trigger_type` (default `"SCHEDULED"`), `form_code`, `due_date_basis`, `due_offset_days`; `compliance_rule_applicability` holds `entity_type`, `company_class`, `listing_status`, `condition_key`, `operator`, `condition_value`. These columns can describe an event rule ("DIR-12 = event date + 30 days"), but nothing evaluates them; `compliance-rules/event-based/` contains only `.gitkeep`. A workspace can point at a `compliance_items` row, which users create by hand through `POST /api/v1/compliance/items`.
- Filing register (PR-021): `filing_register` (`backend/app/models/filing_record.py`) has `event_filing_workspace_id`; `backend/app/api/v1/filings.py` validates that the workspace belongs to the tenant and protects recorded `srn`, `challan_number` and `acknowledgement_number` (`EVIDENCE_FIELDS`) from being changed.
- Resolutions (PR-025): `resolutions` carry `filing_required` and `form_code`, which is where an MGT-14 obligation is flagged. Nothing creates an event workspace from a resolution.
- Share capital (PR-027): `share_capital_transactions.event_filing_workspace_id` is the only foreign-key back-link from a domain record to an event workspace.
- Form definitions: `form-definitions/company/{DIR-12,MGT-14,PAS-3,CHG-1,INC-22,ADT-1}/definition.json` exist as placeholders (a few bytes each); SH-7, DIR-11, ADT-3, CHG-4 have no folder.

## Gaps

1. **No rule-driven due dates.** `filing_due_date` is typed by the user or left empty (the director and PAS-3 workflows do not set it). The target is a versioned rule per event and form evaluated by `backend/app/compliance/` (placeholder package).
2. **No event catalogue.** `event_type` and `event_category` are free text; there is no table that maps an event to its approvals, forms, attachments and time limits, so the same generic six-item checklist is seeded for a charge, an allotment and an office shift.
3. **One event, several filings.** An event that needs both MGT-14 and a primary form (special resolution + SH-7, or INC-23 + INC-28 + INC-22) is modelled as one workspace with one `form_code`; a parent-child or multi-form structure does not exist.
4. **Read-only workspace page and no maker-checker.** Status and checklist changes are only possible from the director and PAS-3 pages or the API; `FINAL_REVIEW` is a checklist tick, not an approval record (platform rule 10).
5. **Weak links.** Apart from share capital, links between an event workspace and its source record (appointment, resolution, office history row) are free-text `related_reference_*` pairs; the filing register is not updated when a workspace is completed, and statutory registers are not updated when a filing is approved.
6. **No form preparation or submission.** Form definitions are empty and `backend/app/integrations/mca/*` are placeholders, so SRNs are entered manually. Nothing in this review was executed.

## Work orders and playbooks (2026-10-05)

An event filing workspace can now be raised as a **work order** for a client job from a **playbook** (first: change of name, 14 steps). The playbook lives in code (`backend/app/services/event_filing/playbooks.py`, versioned) and each step carries plain-language guidance, a type (inputs, generate a document, upload evidence, meeting, review, file a form, task), its dependency, its template codes and its form. Time limits are never written into the guidance; they come from compliance rules.

- The employee enters the job facts once (old and new name, directors, place, RUN approval, EGM details, new registered office); every document is generated from the standard templates merged with those inputs and the entity master, versioned (a regeneration supersedes, nothing is overwritten) and downloadable as Word or text (PDF is the browser print view).
- Draft, print, sign, upload the signed scan (linked to the draft it signs), then a different person reviews; the reviewer cannot be the person who submitted. Filing steps (MGT-14, INC-24, INC-22 when a new registered office is entered) write the SRN, challan and acknowledgement to the filing register and the evidence is never replaced.
- Each open step appears in the assignee's My Work as a task; completing the step closes it. The client engagement link is optional; when linked, step progress feeds the engagement's progress.
- Statuses: DRAFT, ASSIGNED, IN_PROGRESS, IN_REVIEW, READY_TO_FILE, FILED, CLOSED, CANCELLED, with enforced transitions.

Endpoints and tables: [`../../specs/PR-020-event-filing/API.md`](../../specs/PR-020-event-filing/API.md) section 8 and [`DATABASE.md`](../../specs/PR-020-event-filing/DATABASE.md) section 12. This closes gaps 4 and 5 below for work orders only; ordinary workspaces are unchanged.

## Related

- Specs: [`../../specs/PR-020-event-filing/README.md`](../../specs/PR-020-event-filing/README.md), [`../../specs/PR-014-compliance-engine/README.md`](../../specs/PR-014-compliance-engine/README.md), [`../../specs/PR-017-mca-form-engine/README.md`](../../specs/PR-017-mca-form-engine/README.md), [`../../specs/PR-021-filing-register/README.md`](../../specs/PR-021-filing-register/README.md), [`../../specs/PR-022-srn-challan-ack/README.md`](../../specs/PR-022-srn-challan-ack/README.md), [`../../specs/PR-025-resolutions-minutes/README.md`](../../specs/PR-025-resolutions-minutes/README.md)
- Sibling docs: [`annual-filing.md`](annual-filing.md), [`director-events.md`](director-events.md), [`capital-events.md`](capital-events.md), [`charge-events.md`](charge-events.md), [`auditor-events.md`](auditor-events.md), [`registered-office-events.md`](registered-office-events.md), [`../mca/forms.md`](../mca/forms.md), [`../mca/srn.md`](../mca/srn.md), [`../secretarial/resolutions.md`](../secretarial/resolutions.md), [`../architecture/compliance-engine.md`](../architecture/compliance-engine.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
