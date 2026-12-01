# PR-066-incorporation-data-gaps — BACKEND.md

## 1. Purpose

Backend modules added or changed by PR-066.

---

## 2. Built (item 2)

| Module | Change |
| --- | --- |
| `app/services/company_classification.py` (new) | `ENTITY_TO_PROFILE` / `PROFILE_TO_ENTITY` column maps, `CLASSIFICATION_FIELDS`, `classification_value(entity, profile, field)` (entity first, profile copy as fallback), `load_profile(db, entity)`, `sync_profile_copies(entity, profile)`, `split_profile_classification(data, fields_set)` |
| `app/api/v1/entities.py` `update_entity` | Trims the four values; after applying, `sync_profile_copies(entity, load_profile(...))` when any of them was sent |
| `app/api/v1/company_master.py` `upsert_company_profile` | Splits the copies out of the payload; values sent are written to the entity with `record_edits` against the entity; then `sync_profile_copies` |
| `app/api/v1/company_master.py` `review_company_master` | `ACCEPT_MCA` on a classification field refreshes the profile copy |
| `app/services/company_master_service.py` `internal_value` | Uses `classification_value()` |
| `app/api/v1/intelligence.py` `company_subtype` | Reads the class from the entity (profile copy as fallback) and works without a profile; a class containing "One Person" gives `OPC`; profile flags (`is_opc`, `is_section_8`, `is_small_company`) still take precedence |

Rules enforced: history for every changed value (`record_edits`), tenant-scoped profile lookup, no value guessed when
entity and profile disagree.

---

## 3. Built (item 1)

| Module | Change |
| --- | --- |
| `app/services/address_format.py` (new) | `pick_address` (primary, then newest `created_at`, then `id`), `registered_office` (registered, else any primary), `format_address` (line 1, line 2, city, district unless it repeats the city, state - PIN), `normalise_type` |
| `app/services/entity_office.py` (new) | `set_office`, `add_address`, `update_address`, `record_office_change`, `clean_address`. They never commit, so a caller can save an entity and its office in one transaction. `record_office_change` writes `record_history` and the office-history rows |
| `app/api/v1/entities.py` | `PUT .../offices/{office_type}`, `PATCH .../addresses/{address_id}`; POST and list use the service and the new order |
| `app/api/v1/company_master.py` | Office-history list order; `district` on the direct POST |
| `app/services/company_master_service.py` | `pick_address` / `format_address` come from `address_format` (deterministic, with district) |
| `app/api/v1/event_filing_work_orders.py` `entity_office`, `app/services/event_filing/work_orders.py` `registered_office_text`, `app/api/v1/document_templates.py` render | Use `registered_office` + `format_address`, so generated documents print the same address, now with the district |
| `app/api/v1/incorporations.py` convert | First registered office through `set_office` (INC-32, Part B SRN, incorporation date) |

## 4. Built (item 3)

| Module | Change |
| --- | --- |
| `app/services/roc_offices.py` (new) | `load_roc_master()` (validates codes and that no alias points at two offices or is also ambiguous), `roc_offices()`, `roc_office_by_code()`, `find_roc_office(text)`, `canonical_roc_name(text)`, `offices_for_state(state)`, `default_office_for_state(state)`, `match_key(text)`, `normalise_roc_input(value)` (schema validator; keeps the value if the master cannot be read) |
| `app/services/cin_decoder.py` (new) | `decode_cin(value, today=None)` → dict (see API.md), `load_cin_codes()` (refuses a class from any code but PTC / PLC / OPC), `clean_cin()`, `SUGGESTION_FIELDS` |
| `app/api/v1/company_reference.py` (new) | `GET /company-reference/roc-offices`, `GET /company-reference/cin-decode` |
| `app/schemas/company_reference.py` (new) | Response models |
| `app/schemas/entity.py` | `EntityCreate.registered_office`, `is_opc`, `is_section_8`; ROC validator on create / update |
| `app/api/v1/entities.py` `create_entity` | Creates the profile when a flag is set (`sync_profile_copies`), calls `entity_office.set_office(... "REGISTERED" ...)` after the flush, then the single commit; duplicates checked without the office |
| `app/schemas/incorporation.py`, `llp_master.py`, `settings.py` | ROC validator on `roc_jurisdiction` / `default_roc_office` |

## 5. Built (item 7)

| Module | Change |
| --- | --- |
| `app/forms/catalogue.py` (new) | `build_catalogue(db, tenant_id, definitions_root=None, rules_root=None)`; file entries cached per folder pair (`_file_entries`); `_name_from_rule`. Reads `form-definitions/` via `app.forms.loader.DEFINITIONS_ROOT` and `compliance-rules/` via `rule_loader.rules_dir()` (both `parents[3]`; the Docker image copies both folders and `.dockerignore` allows them) |
| `app/api/v1/mca_forms.py` | `GET /mca/form-catalogue` |
| `app/schemas/mca_forms.py` | `FormCatalogueEntry` |

## 6. Built (item 5)

| Module | Change |
| --- | --- |
| `app/services/person_link.py` (new) | `normalise_pan`, `normalise_name`, `same_person`, `link_shareholder_if_same_person(db, tenant_id, shareholder, actor=None)`, `link_director_if_same_person(db, tenant_id, director, actor=None)` (both flush, never commit, idempotent; return `LinkOutcome` with `possible_matches`), `link()` (explicit; raises `PersonLinkConflict`), `unlink()`, `director_candidates()`, `shareholder_candidates()`, `linked_director()`, `linked_shareholder()`. Audit rows `PERSON_LINKED` / `PERSON_UNLINKED` |
| `app/services/entities/overview.py` (new) | `build_people()` (one card per person, member roles merged), `open_issues()`, `needs_din()`, `member_role_label()`, `member_percentages()`, `format_percent()` |
| `app/api/v1/entities.py` `get_entity_overview` | Uses the overview service; adds `open_issues` |
| `app/api/v1/shareholders.py`, `directors_kmp.py` | Auto-link on create and on PAN / name edits; `possible_same_person` in the save response; `GET / PUT / DELETE .../person-link` |
| `app/api/v1/incorporations.py` (conversion) | Links each new director to an existing shareholder record of the same person |
| `app/models/shareholder_person.py`, `app/schemas/person_link.py` (new), `shareholders.py`, `directors_kmp.py`, `entity.py` | `director_person_id`; `PersonRef`, `PersonLinkRead`; overview schemas |

## 7. Built (item 4)

| Module | Change |
| --- | --- |
| `app/services/shareholders/subscriber_allotment.py` (new) | `SubscriberInput`, `AllotmentPlan`, `AllotmentLine`, `SubscriberAllotmentError(errors)`; `plan_subscriber_allotment()` (no writes), `record_subscriber_allotment()` (flushes, never commits; raises before writing when any line has a problem), `existing_holdings_subscribers()`, `subscriber_transactions()`, `folio_settings()`, `ensure_mgt1_register()`. Numbering masters are written through `company_masters.service.plan_changes` / `apply_plan` |
| `app/services/shareholders/promoter.py` (new) | `PROMOTER_STATUSES`, `promoter_code()`, `clean_promoter_status()`, `is_promoter_holding()` |
| `app/services/company_masters/registry.py` | New `folio_numbering` master (Capital Records group, one record) |
| `app/services/entities/overview.py` | `member_role_label()` reads promoter status through `promoter_code()` |
| `app/api/v1/share_capital.py` | `GET / POST /share-capital/{profile_id}/subscribers-allotment` |
| `app/api/v1/shareholders.py` | `PATCH /shareholders/{id}/memberships/{membership_id}` (audited); first membership on `POST /shareholders` |
| `app/schemas/subscriber_allotment.py` (new), `app/schemas/shareholders.py` | Request / read models; `MembershipBase`, `MembershipUpdate`, `FirstMembership`, `PromoterStatusChecked` (validation on writes only, so reads of old free text still work) |

Service signature (item 6 calls it directly, inside its own transaction):

```python
record_subscriber_allotment(
    db, entity, subscribers: list[SubscriberInput], *,
    incorporation_date: date | None = None,   # default entity.incorporation_date
    folio_prefix: str | None = None,          # None = the folio_numbering master
    next_folio_number: int | None = None,
    folio_digits: int | None = None,
    use_existing_holdings: bool = False,
    actor=None,                                # User, for person-link and master audit rows
) -> AllotmentPlan
```

The company's share capital profile and its share classes must exist first.

## 8. Built (item 6)

| Module | Change |
| --- | --- |
| `requirements.txt`, `constraints.txt` | `pypdf` (pure Python, 6.21.3 pinned); the Dockerfile installs both files, so no `pdftotext` is needed |
| `app/services/incorporation_import/pdf_text.py` (new) | `extract_pages(bytes)`: NFKC-normalised text per page; `PdfTextError` for non-PDF, password-protected or damaged files |
| `app/services/incorporation_import/parsers.py` (new) | `detect_type()`, `parse_coi`, `parse_epan`, `parse_din_letter`, `parse_emoa`, `parse_eaoa`, `parse_udyam`; helpers `date_in_words`, `split_address`, `split_name_address`; each value with page and excerpt |
| `app/services/incorporation_import/service.py` (new) | `analyse()` (read, tag, fields, cross-checks), `build_fields()`, `snapshot()` / `current_values()` / `comparison()` / `outcome()`, `decide()`, `apply_import()` (flush-only; raises `ApplyBlocked`) |
| `app/api/v1/incorporation_import.py`, `app/schemas/incorporation_import.py` (new) | Endpoints in [API.md](API.md) section 8 |
| `app/models/ai_extraction_field.py`, `ai_extraction_job.py` | `source_document_id`, `sort_order`; `result_json` |
| `app/api/router.py` | Router registered |

## Related

[API.md](API.md)

_Last reviewed: 2026-10-27._
