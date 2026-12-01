# PR-066-incorporation-data-gaps — API.md

## 1. Purpose

Endpoints changed or added by PR-066. Base path `/api/v1`; headers as in
[PR-006 API.md](../PR-006-entity-master/API.md).

---

## 2. Built (item 2)

| Method | Path | Change |
| --- | --- | --- |
| PATCH | `/entities/{entity_id}` | `category`, `entity_class`, `sub_category`, `listing_status` are trimmed (blank becomes `null`); after they change, the company profile copies are set equal when a profile exists. History via `record_edits` as before. |
| PUT | `/entities/{entity_id}/company-profile` | `company_category`, `company_class`, `company_sub_category`, `listing_status` in the body are written to the entity (history under `category`, `entity_class`, `sub_category`, `listing_status`). When the body omits them, the entity keeps its values. The profile copies are then set equal to the entity. The response shape is unchanged. |
| POST | `/entities/{entity_id}/company-master-review` | `ACCEPT_MCA` on `category`, `entity_class`, `sub_category` or `listing_status` also refreshes the profile copy. |
| GET | `/entities/{entity_id}/company-master-comparison` | Internal value for the four fields: entity first, profile copy only when the entity is empty (unchanged behaviour, now through `classification_value()`). |

No request or response schema changed.

---

## 3. Built (item 1)

| Method | Path | Change |
| --- | --- | --- |
| PUT | `/entities/{entity_id}/offices/{office_type}` | New. Sets the current office of a type (`registered`, `corporate`, case-insensitive), creating it when there is none. Body `OfficeAddressInput`: `line1`, `line2`, `city`, `district`, `state`, `postal_code`, `country`, plus `effective_from` (default today), `related_form`, `related_srn`, `notes`. Returns `EntityAddressRead`. Admin. |
| PATCH | `/entities/{entity_id}/addresses/{address_id}` | New. Partial update of one address (`EntityAddressUpdate`, same change context, `is_primary`). 404 when the address is not the entity's in this tenant. Admin. |
| POST | `/entities/{entity_id}/addresses` | `district` and the change context accepted; `is_primary` clears the flag only on the same type; a new current address is recorded. |
| GET | `/entities/{entity_id}/addresses` | Ordered by type, then current first (primary, newest, id); `district` returned. |
| GET / POST | `/entities/{entity_id}/company-office-history` | `district` (both) and `source` (read); list has open rows first, then `effective_from` descending with blanks last. |

Every change of a current office writes one `company_master_history` row (`registered_office`, `corporate_office` or `<type>_address`) and closes the open `company_office_history` row (`effective_to` = day before `effective_from`, or its own start for a same-day correction) before adding a new open row (`source` `ADDRESS_UPDATE`). An effective date before the open row's start is 422. Saving the same address again changes nothing.

## 4. Built (item 3)

| Method | Path | Change |
| --- | --- | --- |
| GET | `/company-reference/roc-offices` | New. `{offices: [{code, name, full_name, states, part_states, districts, jurisdiction_note, aliases}], ambiguous_legacy_names, legally_verified, source}` from `compliance-rules/company/roc-offices.json`. Any tenant member. |
| GET | `/company-reference/cin-decode?cin=` | New. `CinDecodeRead`: `valid`, `errors`, `warnings`, `listing_code`, `listing_status`, `nic_code`, `state_code`, `state`, `year`, `ownership_code`, `ownership_label`, `registration_number`, `roc_office`, `roc_candidates`, `suggestions` (entity field values), `flags` (`is_opc`, `is_section_8`), `legally_verified`. Bad input is `200` with `valid: false`. Any tenant member. |
| POST | `/entities` | `EntityCreate` gains `registered_office` (`OfficeAddressInput`, saved in the same transaction, effective from the incorporation date unless given), `is_opc` and `is_section_8` (a company profile is created only when one is true, with the classification copies). A 409 duplicate or a 422 office leaves nothing saved. |
| POST / PATCH | `/entities`, `/entities/{id}`, `/incorporations/{id}`, `/entities/{id}/llp-profile`, MCA / ROC settings | A `roc_jurisdiction` / `default_roc_office` that matches an ROC office alias is saved as the office name; anything else is kept as typed. |

## 5. Built (item 7)

| Method | Path | Change |
| --- | --- | --- |
| GET | `/mca/form-catalogue` | New. `[{form_code, form_name, module, sources}]`, sorted by code (numbers compared as numbers). The union of the tenant's `mca_form_definitions` (`TENANT`, wins for name and module), the non-empty `form-definitions/*/*/definition.json` (`DEFINITION`) and the form codes named in `compliance-rules/**` (`RULES`: `form_code` with the rule name before " (", or `form_codes` lists with no name). Does not depend on `scripts/import_forms.py`; writes nothing. Any tenant member. |
| POST | `/documents/upload` | Unchanged (one file per request). The dialog sends one request per file. |

## 6. Built (item 5)

| Method | Path | Change |
| --- | --- | --- |
| GET | `/entities/{entity_id}/overview` | `key_people[]` gains `roles` (each role), `director_person_id`, `shareholder_id`, `din_missing`; `role` is the roles joined with " · ". One card per person (a director merged with their member record). New `open_issues[]`: `kind` (`DIN_MISSING` / `DATA_CONFIRMATION`), `title`, `detail`, `reference_type` (`DIRECTOR_KMP` / `WORK_TASK`), `reference_id`, `due_date`. Computed at read time. |
| POST / PATCH | `/shareholders`, `/shareholders/{id}` | `ShareholderRead` gains `director_person_id` and, on these two calls only, `possible_same_person[]` (`PersonRef`: `id`, `name`, `kind`, `din`, `reason` `SAME_PAN_DIFFERENT_NAME` / `SAME_PAN_SAME_NAME`). Auto-links on create and on a PAN / name edit. |
| POST / PATCH | `/directors-kmp`, `/directors-kmp/{id}` | `possible_same_person[]` on these two calls; auto-links the same way. DIN stays optional. |
| GET | `/shareholders/{id}/person-link`, `/directors-kmp/{id}/person-link` | New. `PersonLinkRead`: `director`, `shareholder`, `possible_matches[]`. Any tenant member. |
| PUT | `/shareholders/{id}/person-link` (`{director_person_id}`), `/directors-kmp/{id}/person-link` (`{shareholder_id}`) | New. Explicit link (names may differ). 409 when the PANs differ or the director is linked to another shareholder; 400 for a record of another tenant. Admin. |
| DELETE | `/shareholders/{id}/person-link`, `/directors-kmp/{id}/person-link` | New. Unlink. Admin. |

## 7. Built (item 4)

| Method | Path | Change |
| --- | --- | --- |
| GET | `/share-capital/{profile_id}/subscribers-allotment` | New. `SubscriberAllotmentStatus`: `recorded`, `transaction_count`, `incorporation_date` (Company Master), `folio_prefix`, `next_folio_number`, `folio_digits`, `existing_holdings[]` (the saved active holdings as subscriber lines, by folio then entry order; free-text promoter status that does not map is returned blank), `holdings_without_allotment`. Any tenant member. |
| POST | `/share-capital/{profile_id}/subscribers-allotment` | New. Body `SubscriberAllotmentRequest`: `subscribers[]` (`shareholder_id` or `name`, `pan`, `holder_type`, contact and address fields; `share_class` code or name; `shares` > 0; optional `face_value` (must equal the class), `promoter_status`, `folio_number`), `incorporation_date` (default Company Master), `folio_prefix`, `next_folio_number`, `folio_digits`, `use_existing_holdings`, `preview`. Returns `SubscriberAllotmentRead`: `lines[]` (`status` `TO_RECORD` in a preview, `RECORDED`, `ALREADY_RECORDED`; folio, distinctive range, percentage, amount, promoter status, transaction and register-entry ids, warnings), `recorded_count`, `already_recorded_count`, `errors` (preview only), `possible_same_person[]`. A preview writes nothing and returns problems in `errors`; a save with any problem is `422` `{detail: {message, errors[]}}` and writes nothing. Admin. |
| PATCH | `/shareholders/{id}/memberships/{membership_id}` | New. `MembershipUpdate`: `folio_number`, `member_since`, `cessation_date`, `promoter_status`, `membership_status` (only fields sent change; `null` status = unchanged). Audited `SHAREHOLDER_MEMBERSHIP_UPDATED` with before / after. 404 for a membership of another shareholder; 422 for an uncontrolled promoter status. Admin. |
| POST | `/shareholders` | `ShareholderCreate.membership` (optional `{entity_id, folio_number, member_since, promoter_status}`) is saved with the person in one transaction; an unknown company is 400 and saves nothing. |
| POST | `/shareholders/{id}/memberships` | `promoter_status` must be PROMOTER / PROMOTER_GROUP / NON_PROMOTER (common spellings mapped); other text is 422. Reads still return old free text. |
| GET | `/share-capital/transactions?transaction_type=SUBSCRIBERS_TO_MEMORANDUM` | Unchanged route; lists the subscribers' allotment rows. |

## 8. Built (item 6)

Owner / admin for every write (403 otherwise); reads need a tenant session. Values are never written before apply.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/incorporation-imports/document-types` | The recognised documents with document type and related form |
| GET | `/incorporation-imports?entity_id=` | Recent imports (summary) |
| POST | `/incorporation-imports` | `{document_ids (1-12, already uploaded), entity_id?, client_id?}`. Reads each file, detects its type, tags it (category INCORPORATION, document type, related form, `related_reference_type` INCORPORATION_IMPORT), creates the job and returns the review (201) |
| GET | `/incorporation-imports/{id}` | Review: `mode` CREATE / UPDATE, `documents`, `checks`, `duplicates`, `witness`, `fields[]` (`extracted_value`, `corrected_value`, `current_value`, `comparison`, `outcome` WRITE / KEEP / SKIP / DECIDE / INFO, `review_status`, source document, page, excerpt), `pending_decisions`, `apply_result` |
| PATCH | `/incorporation-imports/{id}/fields/{field_id}` | `{decision: ACCEPT / CORRECT / REJECT / RESET, corrected_value}`; corrections validated by type (date, PAN, DIN, CIN, TAN, number, amount, promoter status), 422 otherwise |
| POST | `/incorporation-imports/{id}/decisions` | `{field_ids, decision}` for ACCEPT / REJECT / RESET (not CORRECT) |
| POST | `/incorporation-imports/{id}/target` | `{entity_id}`: import into that company instead of creating one (409 once applied) |
| POST | `/incorporation-imports/{id}/apply` | One transaction; `{result, job}`. 409 `DECISIONS_REQUIRED` (differing values undecided, with field labels), `DUPLICATE_ENTITY` (duplicate detail as Add Entity), `NAME_REQUIRED`, `FACE_VALUE_REQUIRED`, `ALLOTMENT_FAILED` (errors, PAN-redacted), DIN in use (409 from the directors rule). Re-running changes nothing |

## Related

[BACKEND.md](BACKEND.md)

_Last reviewed: 2026-10-27._
