# PR-067 report - worker 1 (issues 8, 9, 11, 7, 6 and part of the draft pack)

Date: 2026-11-01. Nothing deployed; no live database touched; no git commits (other sessions have staged work in the
monorepo). Tests ran on a Linux copy of the toolchain (Python 3.13 venv outside the repo; frontend checks on a synced copy).

## Issue 8 - invalid capital accepted
- **Cause:** entity create / edit stored `authorised_capital` and `paid_up_capital` as free strings with no check; the
  company capital profile (PUT) and share capital profile (POST / PATCH) accepted any Decimals; the incorporation import
  wrote authorised capital without checking it against paid-up. Only the Share Capital Setup screen checked the hierarchy,
  client-side.
- **Fix:** one validator `backend/app/services/capital_validation.py` (Decimal only; Indian-format parsing; negatives,
  zero authorised / face value, paid-up <= subscribed <= issued <= authorised, whole share counts, count x face value).
  422 body `{message, errors[], fields[{field, message}]}`. Wired into `api/v1/entities.py` (create, edit on merged values),
  `api/v1/company_master.py` (capital profile), `api/v1/share_capital.py` (profile create / edit on merged values),
  `services/incorporation_import/service.py` (apply, code `CAPITAL_INVALID`). Frontend mirror
  `frontend/src/utils/capitalRules.ts` (integer paise, no float money) with field rules and server field errors on
  `AddEntityPage` and the Company Master edit form; examples shown under the fields.
- **Before / after:** 1,00,000 authorised with 2,00,000 paid-up -> before 201; after 422 on `paid_up_capital` with
  "Paid-up capital (Rs.2,00,000) cannot be more than authorised capital (Rs.1,00,000)...", on create, edit, both profiles
  and import.
- **Tests:** `backend/tests/test_pr067_capital_validation.py` (7), `frontend/src/utils/capitalRules.test.ts` (4).

## Issue 9 - shareholder classification
- **Cause:** Shareholders dashboard and the MGT-1 register computed Non-Promoter as `total - promoter`, so unclassified
  holders were counted as non-promoter, while Capital Overview (shareholding pattern) labelled them "Not classified".
- **Fix:** `promoterCategory` / `holdingBreakdown` in `frontend/src/pages/shareholders/components/promoter.ts`: PROMOTER,
  NON_PROMOTER, NOT_CLASSIFIED (blank or unrecognised text). `ShareholdersPage.tsx` (stat cards, donut, filter adds
  "Not classified") and `registers/Mgt1RegisterPage.tsx` (adds a Not Classified stat) use it.
- **Before / after:** dummy company (5,100 + 4,900 shares, no status) -> before Non-Promoter 100%; after Not classified
  100%, Non-Promoter 0%, matching Capital Overview.
- **Tests:** `frontend/src/pages/shareholders/components/promoterCategory.test.ts` (3).
- Not changed: the backend person-role label maps NON_PROMOTER and blank both to "Shareholder" (a role, not a classification).

## Issue 11 - inconsistent master summaries
- **Cause:** the Company Master "Members" fact read the free-text `number_of_members` on the company profile, not the
  register. The director list "Upcoming Attention Items" only looked at DSC expiry and pending KYC, so missing DINs and
  appointment data never showed.
- **Fix:** Company Master shows Members and Directors from `/entities/{id}/overview` (register counts) with the profile
  figure as a cross-check hint, "None on the register", or "Unknown (register not loaded)"
  (`frontend/src/pages/entities/components/registerFact.ts`). Director attention list moved to
  `frontend/src/pages/directors/components/directorAttention.ts`: DIN not recorded, no appointment, appointment date or
  designation missing, DIN / KYC / DSC status not recorded, then DSC / KYC; shows "and N more". Backend open issues
  (`services/entities/overview.py`) now add APPOINTMENT_DATE_MISSING and DESIGNATION_MISSING.
- **Before / after:** dummy company -> before "Members: Not recorded", "Nothing needs attention"; after "Members: 2 (From the
  register)", and DIN / appointment-date / status items for both directors.
- **Tests:** `backend/tests/test_pr067_master_summaries.py` (1), `directorAttention.test.ts` (3), `registerFact.test.ts` (3);
  `test_clients_workspace.py` fixture given appointment dates.

## Issue 7 - capital-increase form
- **Cause:** Capital Overview > New Capital Action > Increase Authorised Capital opened the generic transaction dialog
  (date, face value, amount, premium, reference, notes) and saved a PENDING share-capital transaction that nothing used.
  The real guided job (playbook INCREASE_AUTHORISED_CAPITAL) existed but was not reachable from there, did not stop a
  second job for the same company, accepted any capital inputs, and on SH-7 filing updated only the company master.
- **Fix:**
  - `services/capital_increase.py`: current capital from the share capital register (else company master), the plan
    (increase, face value, authorised shares now / after / additional, paid-up after = unchanged), problems
    (new total <= current, i.e. the increase typed instead of the total; not a whole number of shares; missing figures).
  - `api/v1/capital_increase.py`: `GET /entities/{id}/capital-increase/plan`, `POST /entities/{id}/capital-increase`
    (raises the work order prefilled with capital figures, Articles answer and directors' names / DINs as recorded).
  - `api/v1/event_filing_work_orders.py`: one open capital job per company (409 `DUPLICATE_WORK_ORDER` with the open
    job's id, also on the generic route); capital inputs validated on create and edit (422 field errors); completion
    trigger = SH-7 recorded as filed: company master, share capital profile and the single equity class's authorised
    shares are updated with history; issued / subscribed / paid-up untouched.
  - Frontend `share-capital/components/CapitalIncreaseModal.tsx` replaces the dialog for this action: current capital
    and classes, new total with live worked figures, Articles check (Yes / No / Not checked), clause and article refs,
    what happens next; opens the existing job on 409. Premium and other allotment fields removed for this action.
- **Before / after:** saving 10,00,000 -> before a PENDING transaction, capital unchanged, no papers; after a work order
  with Rs.9,00,000 increase, 10,000 -> 1,00,000 shares (+90,000), paid-up Rs.1,00,000 unchanged; second save opens the same job.
- **Tests:** `backend/tests/test_pr067_capital_increase.py` (8), `CapitalIncreaseModal.test.tsx` (2).
  `test_capital_increase_pack.py::raise_capital_order` now cancels the previous open job (tests compare several scenarios).

## Issue 6 - SH-7 preparation dead end
- **Cause:** no `form-definitions/company/SH-7` existed, so a tenant had no SH-7 form version: "Prepare Form" failed with
  "No current SH-7 form version", SH-7 stayed Not Started, and Validate was disabled with no explanation. The instance was
  linked to the event only through its notes text. The Validate action reported "validated" without the outcome, and
  "Passed" was shown for zero issues next to "Not validated".
- **Fix:**
  - `form-definitions/company/SH-7/definition.json` + README (seed 2026.1, PENDING_PROFESSIONAL_REVIEW; attachments:
    notice + s.102 statement, certified resolution, complete altered MOA, altered AOA if applicable; no MGT-14).
  - Migration `0092_form_instance_event_workspace` + model column `mca_form_instances.event_filing_workspace_id`.
  - `services/filing_readiness.py` + `api/v1/filing_readiness.py`: `POST /event-filings/{id}/forms/{code}/prepare`
    (reuses the linked instance; imports the definition into the tenant on demand; 422 `FORM_NOT_SUPPORTED` with a plain
    explanation when no definition exists) and `GET .../readiness` (blockers with an action each: CIN / e-mail /
    registered office, signatory with DIN, valid DSC, approvals - EGM held and reviewer approval for the playbook, or a
    linked resolution recorded PASSED on a non-future date otherwise - signed papers, required attachments, blank required
    fields; validation state NOT_VALIDATED / VALIDATED_WITH_ISSUES / VALIDATED_NO_ISSUES / STALE; `ready` needs zero blockers
    and zero issues).
  - Frontend `event-filing/components/FormReadinessPanel.tsx` (Prepare / Open, Validate with the result, blockers with
    links, attachment checklist, printable readiness report via `readinessText.ts`); shown on the read-only event
    workspace for each unfiled form and on the work order's FILE_FORM steps (e.g. File SH-7). Validate on the forms table
    now reports error / warning counts; zero issues reads "Validated - 0 issues".
- **Tests:** `backend/tests/test_pr067_sh7_readiness.py` (4), `readinessText.test.ts` (2); `test_form_catalogue.py`
  updated (SH-7 now has a definition).

## Draft pack (worker 1 part)
- Altered MOA capital clause: existing `capital-altered-moa-clause` template verified for the dummy figures
  (1,00,000 shares, 90,000 additional); `backend/tests/test_pr067_draft_pack.py`.
- SH-7 preparation and attachment checklist: SH-7 definition attachments + readiness panel; existing
  `capital-filing-checklist` verified to omit MGT-14 for an ordinary resolution.
- Final readiness report: readiness endpoint + printable report on the panel.

## Results
- Backend full suite (3 shards): 569 + 412 passed, shard 2: 547 passed, 1 failed -
  `test_audit_runner_rules.py::test_merge_migrations_with_several_parents_form_one_head`, expected until the final pass
  re-links the chain: no 0089 was needed (batch A has no schema change); worker 2's `0090_meeting_lifecycle_facts` points
  at a missing 0089 and my `0092` points at `0091_placeholder`. Re-link 0090 -> 0088 and 0092 -> worker 2's last, then move
  the pin in `scripts/audit/database_integrity_audit.py` to 0092 (or later).
- New PR-067 backend tests: 22 passed. Ruff: my files clean (4 findings remain in worker 2 / pre-existing files:
  `ai_drafting.py`, `meetings.py`, `services/meetings/attendance.py`, `tests/test_meeting_truthfulness.py`).
- Frontend: `tsc --noEmit` clean; vitest run per area (entities, shareholders, directors, share-capital, event-filing,
  registers, utils) all passed; whole-suite vitest and `vite build` not run (the full suite exceeds the 3-minute call limit).
- Audit scripts not run in write mode (they rewrite tracked `docs/audits/*` and git restore is unavailable here); in-memory
  scans show no CRITICAL / HIGH for these files.
- No browser test: no local stack can run from this environment, and the live site does not have these changes.

## Limitations and legal questions for Sai
1. SH-7 definition is a header-level AI-drafted seed: verify fields / attachments against the current MCA V3 SH-7.
2. The existing capital pack still prints a ROC fee and stamp duty *estimate* from
   `compliance-rules/share-capital/capital-increase-costs.parameters.json`. The batch rules say not to compute these; it is
   labelled an estimate and is data-driven, so it was left as is - decide whether to keep it.
3. Readiness DSC check matches DSC records by DIN or holder name; a DSC recorded for a company secretary signatory is not
   yet matched.
4. Completion updates authorised shares only when the company has exactly one equity class; with preference classes the
   class-wise split is left to the user (the modal says so).
5. The "Articles authorise the increase" answer is captured as the user's confirmation, never inferred.
6. Fees, stamp duty, SS-1 / SS-2 applicability and the private-company s.101 exemption remain for professional confirmation.
