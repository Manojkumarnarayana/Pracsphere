# PR-067 v2 - worker B report (items 3, 5, 6A-C)

Branch `fix/pracroc-live-verification-2`. Prompt: `prompts/fresher-ready-02-live-verification.md`. Nothing deployed; no live
database, Docker or MCA access; tests use the in-memory SQLite world with the dummy company figures.

## Item 3 - consistent prefill (one source of company facts)

Cause
- SH-7 definitions bound capital fields to `share_capital_profiles.*`, which the prefill binding catalogue does not know
  ("unknown binding" -> blank). Registered office, share counts, face value and the revised figures had no binding at all.
- `ensure_version` imported a form only when the tenant had none, so a tenant on an earlier SH-7 seed never received a
  newer version.
- Standalone meeting documents (AI drafting) fill capital placeholders from nothing; there was no shared source.

Fix
- New `backend/app/services/document_facts.py`: company facts with value, source label, status (KNOWN / PROPOSED / MISSING)
  and the task for each missing fact; conflicts between Company Master and the share capital register, and between the
  work order and the register, are listed. Current capital comes from the register (fallback Company Master); revised
  figures come only from a capital-increase work order and are labelled "proposed, not yet approved"; the resolution date
  only once the EGM is recorded as held. Read-only: no register is changed. CIN / ROC / DIN are never invented.
- `GET /api/v1/entities/{id}/document-facts?workspace_id=` (in `api/v1/capital_increase.py`).
- Prefill (`app/forms/mapping.py`): `document_facts.<key>` bindings and aliases for `share_capital_profiles.*`; every row
  carries `source_label`, `proposed_only` and `action`; response carries `conflicts`. User-typed values stay unless the
  preparer ticks them (unchanged rule).
- SH-7 definition `2026.3` (current): 23 bound fields (company, office, capital, break-up, revised structure, resolution
  date). `ensure_version` imports a newer repository version; prepared instances keep theirs.
- Frontend "Fill from company records": Source column with a Proposed tag, conflict alerts, a count summary, the task for
  each missing value, and success / partial / failure messages after applying (`prefillOutcome`).
- Hook for standalone documents (not wired - worker A owns the drafting page): `frontend/src/api/documentFacts.ts`
  (`getDocumentFacts`) and `frontend/src/utils/documentFacts.ts` (`factPlaceholderValues`, `fillKnownPlaceholders`) map
  facts to `{{current_authorised_capital}}`, `{{current_authorised_shares}}`, `{{face_value}}`, `{{new_authorised_capital}}`,
  `{{new_authorised_shares}}`, `{{additional_shares}}`, `{{increase_amount}}`, `{{company_name}}`, `{{cin}}`,
  `{{registered_office}}`, `{{company_email}}`, `{{current_paid_up_capital}}`. To wire: query `getDocumentFacts(entityId)` in
  `AiDraftingReviewPage.tsx` and pass the generated text through `fillKnownPlaceholders(text, factPlaceholderValues(facts))`.

## Item 5 - master summaries

Cause: Capital & Membership "Total Members" read the free-text company profile figure; the summary read the register.
Fix: one definition (`member_count`: distinct shareholders with an ACTIVE membership) used by the overview and the
comparison; "Total Members" now shows the register count with its source, the profile figure as a discrepancy with an
action, and cannot be "accepted from MCA" into the profile. Authorised / paid-up show a discrepancy when the share capital
register disagrees with the Company Master. Summaries refresh after register changes (existing tenant-wide invalidation;
test covers a membership ceasing).

## Item 6A-C - regression

- A: hierarchy refused on share capital create with the field named (issued, subscribed, paid-up, negative); entity edit
  stores amounts without grouping ("1,00,000" -> "100000") and survives a reload; a refused edit leaves the saved value.
  Found and fixed: the incorporation import accepted an authorised capital below what the subscribers take (and one not
  equal to authorised shares x face value); it is now blocked with CAPITAL_INVALID.
- B: holdings must be whole numbers above zero (zero, negative, fractional, junk refused, field `shares_held`); face value
  must match the class; members' total may not exceed the class's subscribed shares; 51% / 49% computed from shares;
  directors are not counted as members; a membership created without a classification stays unclassified.
- C: DIN must be 8 digits on create and edit (422, field `din`, message says the DIN is not verified with MCA); frontend
  rule and server error shown on the field; a well-formed DIN is never recorded as verified (status stays blank; Directors
  list shows "Not verified"). SH-7 readiness adds DIN_FORMAT_INVALID and DIRECTOR_DATA_INCOMPLETE (missing DIN, appointment
  date, designation, per director).

## Tests

New: `backend/tests/test_pr067_v2_prefill.py` (7), `backend/tests/test_pr067_v2_regression.py` (17 incl. parametrised),
4 tests appended to `test_pr067_master_summaries.py`, 1 to `test_incorporation_import.py`; `test_clients_workspace.py` fake
queue updated for the two register reads. Frontend: `utils/documentFacts.test.ts`, 4 tests in `pages/mca/components/prefill.test.ts`.

Results (2026-11-02, while worker A was still editing): all tests in my files pass. Whole suite: 3 shards, 557+418+566 passed, 23 failures (18 + 1 + 4), all
in worker A's area (`test_capital_increase_pack.py`, `test_work_orders.py`, `test_work_order_freshness.py`,
`test_objects_change_pack.py` - minutes / notice / consent facts) plus `test_scheduler.py::test_run_now_does_not_repeat_due_date_occurrences`
(date-dependent; fails when the run crosses midnight IST/UTC; untouched code). `tsc --noEmit` clean. Vitest for mca,
entities, directors, shareholders, share-capital, utils pass (one modal test needs `--testTimeout` under load).

## Not done / limits
- Standalone document wiring of the facts (hook provided; drafting page is worker A's).
- Capital work-order papers still prefill through their own code; they agree with the facts for the dummy figures but do
  not call the shared service.
- The facts read one equity class; with preference or several equity classes share counts are left missing.
- Browser verification not possible from here (no local stack; live site needs a redeploy).
