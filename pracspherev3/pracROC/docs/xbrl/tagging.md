# XBRL Mapping and Tagging

This document explains how the line items of a company's financial statements become XBRL facts: choosing a taxonomy concept for each line (mapping), and giving each fact a context, unit, precision, sign and, where needed, dimensions and footnotes (tagging). It then describes the review rules for mappings and the `xbrl_fact_mappings` model as built in PracROC. It is written for engineers working on the mapping workspace of [PR-030-xbrl](../../specs/PR-030-xbrl/README.md) and on the hand-off from financial statements ([PR-031-financial-statements](../../specs/PR-031-financial-statements/README.md)).

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. Mapping: line item to concept

A Schedule III balance sheet line such as "Trade receivables" or a note line such as "Rent" is matched to one concrete element of the taxonomy release in use (see [taxonomy.md](taxonomy.md)). Practical points:

- **One line can produce several facts.** The current-year and comparative columns are two facts on the same concept with different contexts. A breakdown table in a note produces one fact per cell, usually on dimensional members.
- **Subtotals and totals are facts too** if the taxonomy has a concept for them; they are later checked against the calculation linkbase.
- **Headings are not facts.** Abstract elements cannot carry values.
- **No exact match.** Under the MCA regime companies have not been allowed to extend the taxonomy, so an unmatched line goes to the closest "other" concept, a dimensional member or a text block, with the choice explained to the reviewer.
- **Prior-year mapping is the best suggestion.** Most lines repeat year on year; reusing last year's accepted mapping (when the taxonomy release has not changed) is the main productivity lever. The mapping mock-screen prompt (`specs/mockscreens/prompts/11-xbrl/mapping-workspace.md`) asks for a "previous-year mapping" column for this reason.

---

## 2. Tagging attributes

| Attribute | Meaning | Rules of thumb |
|---|---|---|
| Context | Entity identifier (the CIN), period (instant date or start/end dates) and optional dimensional qualifiers | Instant concepts use the balance-sheet date; duration concepts use the financial year. Comparative figures use the prior-year dates. One context per distinct combination, reused by many facts. |
| Unit | Measure of a numeric fact | `iso4217:INR` for amounts, `xbrli:shares` for share counts, `xbrli:pure` for ratios and percentages, a divide unit (INR per share) for earnings per share. Non-numeric facts have no unit. |
| Scale | The statements may be presented in lakhs, millions or crores | XBRL values are always reported in the base unit (full rupees). A figure of 12.34 lakh is reported as `1234000`, not `12.34`. |
| Decimals | Accuracy of the reported value | Expresses the rounding used in the statements: `decimals="-5"` for figures rounded to lakhs, `-6` for millions, `0` for whole rupees, `2` for paise. It is not a formatting instruction. |
| Sign | XBRL values follow the concept's meaning, not debit/credit signs | A concept named "Depreciation" or "Finance costs" is reported positive even though it reduces profit. A negative value is used only when the concept itself is reversed, for example a loss reported on a "Profit (loss)" concept, or a decrease on an "Increase (decrease)" concept. Brackets in the PDF do not automatically mean a negative fact. |
| Dimensions | Axis and member qualifying the fact | Share capital by class, PPE by asset class, related-party transactions by party. Expressed through the context's segment. |
| Text blocks | Whole notes or policies as one fact | Accounting policies and narrative notes are reported as text-block facts (escaped XHTML or plain text) on duration contexts. |
| Footnotes | Free-text remarks attached to one or more facts | Created through a footnote link (see [xml-generation.md](xml-generation.md)); used for explanations that have no concept of their own. |

---

## 3. Review and approval of mappings

Mapping decides what the company reports to the regulator, so it is statutory data and must be reviewed by a person before it is used (platform rule 5). The target review model:

1. **Suggest.** A suggestion can come from the previous year's mapping, a rule (keyword or line-code match) or an AI model (PR-041). It records its source and a confidence.
2. **Accept, change or reject.** A preparer accepts or edits each suggestion. Low-confidence suggestions and lines whose value changed sharply are flagged for attention.
3. **Check.** A reviewer (different from the preparer for maker-checker, platform rule 10) approves the full mapping set before instance generation.
4. **Lock.** Once the instance is generated for filing, the mapping set is frozen; later changes create a new revision rather than editing the filed one (platform rule 6).

---

## 4. How PracROC models this

### 4.1 Source lines (PR-031, as built)

`financial_statement_lines` (`backend/app/models/financial_statement_line.py`) holds `line_code`, `line_label`, `line_group`, `current_value` and `comparative_value` (`Numeric(20, 4)`), `currency` (default `INR`), `note_reference` and `xbrl_fact_reference` (`String(180)`, free text). Nothing creates `xbrl_fact_mappings` rows from statement lines: the link between the two modules is `financial_statements.xbrl_workspace_id` (nullable FK, checked by `validate_links` in `backend/app/api/v1/financial_statements.py`) plus whatever the user types into `xbrl_fact_reference`. Scale (lakhs, crores) is not recorded on the statement.

### 4.2 `xbrl_fact_mappings` (PR-030, as built)

Defined in `backend/app/models/xbrl_fact_mapping.py`, created by `backend/migrations/versions/0030_xbrl.py`; the review columns were added by `0052_compliance_xbrl_validation.py`.

| Column | Type | Notes |
|---|---|---|
| `id`, `tenant_id`, `workspace_id` | UUID | `tenant_id` and `workspace_id` indexed, `ondelete="CASCADE"` |
| `source_label` | `String(240)`, required | The statement line text |
| `source_reference` | `String(180)` | Free-text pointer to the source line; not a FK to `financial_statement_lines` |
| `taxonomy_element`, `taxonomy_namespace` | `String(240)` | Concept QName and namespace, free text |
| `context_reference`, `unit_reference` | `String(120)` | Free-text identifiers; no context or unit table |
| `fact_value` | `Text` | Value stored as text, parsed by `parse_number` during validation |
| `mapping_status` | `String(40)`, default `UNMAPPED` | Values used in code: `UNMAPPED`, `SUGGESTED`, `REVIEW_REQUIRED`, `MAPPED`, `VALIDATED`, `NOT_APPLICABLE`, `EXCLUDED` |
| `validation_status` | `String(40)`, default `NOT_RUN` | Set only by a validation run: `PASSED`, `WARNING`, `FAILED` (`fact_validation_status`) |
| `mapping_source` | `String(40)` | Schema comment lists `MANUAL`, `IMPORTED`, `AI_SUGGESTED`, `RULE_SUGGESTED`; the router also treats `AI` as automated |
| `confidence` | `Numeric(5, 2)` | 0 to 100 (`XbrlFactCreate`) |
| `reviewed_by_user_id`, `reviewed_at` | UUID (FK `users`, `SET NULL`), timestamp | The person who accepted the mapping |
| `notes` | `Text` | |

There are **no** columns for decimals, scale, sign, period, dimension or member, footnote, or text-block type.

### 4.3 Review rules enforced in `backend/app/api/v1/xbrl.py`

- `MAPPED_STATUSES = {"MAPPED", "VALIDATED"}` (from `backend/app/services/xbrl/validation.py`) count as accepted by a person.
- `create_xbrl_fact` (`POST /api/v1/xbrl/{workspace_id}/facts`): if `mapping_source` is in `AUTOMATED_MAPPING_SOURCES = {"AI", "AI_SUGGESTED", "RULE_SUGGESTED"}` and the requested status is accepted, the status is downgraded to `SUGGESTED`. A fact without `taxonomy_element` cannot be accepted (downgraded to `UNMAPPED`). Reviewer and time are stamped only when the fact starts accepted. `validation_status` is always `NOT_RUN` on create.
- `update_xbrl_fact` (`PATCH /api/v1/xbrl/facts/{fact_id}`): `validation_status` in the payload is discarded. Clearing the concept returns the line to `UNMAPPED` (unless `NOT_APPLICABLE` / `EXCLUDED`). Typing a concept without a status makes it `MAPPED` with `mapping_source = "MANUAL"` and `confidence = None`. Moving into an accepted status (or changing the concept of an accepted line) stamps `reviewed_by_user_id` / `reviewed_at` and writes an `xbrl_history` row `FACT_MAPPING_ACCEPTED`; leaving an accepted status clears the reviewer and writes `FACT_MAPPING_CLEARED`. Any content change resets `validation_status` to `NOT_RUN`.
- `refresh_fact_counts` recomputes `total_facts`, `mapped_facts`, `validated_facts` and sets the workspace `mapping_status` to `NOT_STARTED`, `IN_PROGRESS` or `COMPLETED`.
- Both mutations require `membership_role` in `{owner, admin, superuser}` (router-local `require_admin`); the same person can suggest and accept, so there is no maker-checker separation.

Tests covering these rules: `test_automated_source_cannot_create_an_accepted_mapping`, `test_accepting_a_suggestion_records_the_reviewer_and_history`, `test_clearing_a_mapping_returns_the_line_to_unmapped` and `test_validation_status_cannot_be_set_by_hand` in `backend/tests/test_compliance_xbrl_validation.py` (not executed in this review).

### 4.4 Frontend as built

`#xbrl/mapping` (workspace picker) and `#xbrl/<id>/mapping` render `XbrlMappingPage.tsx`, which is wired to `frontend/src/api/xbrl.ts`. It lists facts with `listXbrlFactDetails` (type `XbrlFactDetail`, which adds `mapping_source`, `confidence`, `reviewed_by_user_id`, `reviewed_at`); adds a line with `createXbrlFact` (always `mapping_source: 'MANUAL'`, status `MAPPED` when a concept is typed, otherwise `UNMAPPED`); and uses `updateXbrlFact` to edit (only changed fields are sent), accept one or several selected suggestions (`mapping_status: 'MAPPED'`), clear a mapping (`taxonomy_element: null`) or mark a line `NOT_APPLICABLE`. Filters cover status, a confidence band (90%+, 70–89%, below 70%, no score) and free text. Concept, context and unit are free-text inputs; there is no concept picker, previous-year column or dimension editor. `XbrlWorkspacePage.tsx` (`#xbrl/<id>`) shows workspace counters and activity, not the fact list.

---

## 5. Gaps

| # | Target | As built | Status |
|---|---|---|---|
| 1 | Facts generated from statement lines with a real FK and both periods | Manual fact creation; `source_reference` and `xbrl_fact_reference` are free text | Planned |
| 2 | Context and unit as structured records (entity, period, dimensions; measure) | Free-text `context_reference` / `unit_reference` | Planned |
| 3 | Decimals, scale and sign handling | Not modelled; values stored as text | Planned |
| 4 | Text blocks and footnotes | Not modelled | Planned |
| 5 | Previous-year suggestion, bulk map, confidence filter | No suggestion service or previous-year lookup; the mapping page offers bulk accept of selected suggestions and a confidence filter | Partial |
| 6 | Maker-checker approval and lock of the mapping set | Single-step accept by any admin; no lock | Partial (human review of automated suggestions is enforced) |

---

## Related

- Sibling docs: [architecture.md](architecture.md), [taxonomy.md](taxonomy.md), [validation.md](validation.md), [xml-generation.md](xml-generation.md), [filing-workflow.md](filing-workflow.md)
- Specs: [PR-030-xbrl](../../specs/PR-030-xbrl/README.md), [PR-031-financial-statements](../../specs/PR-031-financial-statements/README.md), [PR-041-ai-extraction](../../specs/PR-041-ai-extraction/README.md), [PR-047-enterprise-rbac](../../specs/PR-047-enterprise-rbac/README.md)
- Mock screen: `specs/mockscreens/11-xbrl/11.1 mapping-workspace.png`

_Last reviewed: 2026-10-03 (static review of the working tree)._
