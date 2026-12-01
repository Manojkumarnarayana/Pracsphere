# Compliance rule tests

This document defines how PracROC's compliance rules must be tested once a rule evaluator exists, and records what is tested today. It covers table-driven cases per rule version, applicability, due-date computation across financial-year boundaries, extensions, and reproducibility of historical rule versions. It is for engineers building PR-014 (compliance engine) and PR-015 (calendar and reminders), and for reviewers who must judge whether a rule change is safe. Nothing here was executed in this review.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. Current implementation

### There is no evaluator to test

Every module in `backend/app/compliance/` is a placeholder of one or two comment lines: `applicability.py`, `due_dates.py`, `engine.py`, `evaluator.py`, `rule_loader.py`, and `rules/` (only `__init__.py` and `.gitkeep`). The repository folder `compliance-rules/` has sub-folders `annual-filing/`, `company/`, `directors/`, `event-based/`, `llp/`, `share-capital/`, each holding only `.gitkeep`, plus a title-only `README.md`. `backend/scripts/rebuild_compliance.py` is a placeholder. `backend/tests/compliance/` contains only `.gitkeep`.

### What the data model holds

| Table | Model | Rule-relevant columns |
| --- | --- | --- |
| `compliance_rules` | `app/models/compliance_rule.py` | `code`, `module`, `compliance_type`, `form_code`, `frequency`, `trigger_type` (default `SCHEDULED`), `due_offset_days`, `due_date_basis`, `priority`, `is_active` |
| `compliance_rule_applicability` | `app/models/compliance_rule_applicability.py` | `rule_id`, `entity_type`, `company_class`, `listing_status`, `condition_key`, `operator`, `condition_value` |
| `compliance_items` | `app/models/compliance_item.py` | `rule_id` (nullable), `entity_id`, `financial_year_id`, `due_date`, `completed_date`, `status` (default `UPCOMING`), `priority` |
| `compliance_item_history` | `app/models/compliance_item_history.py` | `compliance_item_id`, `event_type` |
| `entity_financial_years` | `app/models/entity_financial_year.py` | `start_date`, `end_date`, `agm_due_date`, `annual_filing_due_date` |

Important facts for test design:

- `compliance_rules` has no version, `effective_from` or `effective_to` column. `PATCH /api/v1/compliance/rules/{rule_id}` (`update_rule` in `app/api/v1/compliance.py`) overwrites fields in place, so a historical rule cannot be reproduced today.
- `due_offset_days` and `due_date_basis` are stored by `POST /api/v1/compliance/rules` but nothing reads them. `POST /api/v1/compliance/items` (`create_item`) takes `due_date` from the request body; `entity_financial_years.agm_due_date` and `annual_filing_due_date` are also entered by the caller (`app/api/v1/financial_years.py`).
- Rules are tenant-owned (`tenant_id` NOT NULL); there is no platform-level rule catalogue that tenants inherit.

### Tests that exist

All are model-level or router-level; none evaluates a rule.

| File | Tests | What they assert |
| --- | --- | --- |
| `test_compliance_models.py` | `test_rule_is_tenant_scoped`, `test_applicability_links_rule`, `test_item_links_entity`, `test_history_links_item` | Attribute assignment on `ComplianceRule`, `ComplianceRuleApplicability`, `ComplianceItem`, `ComplianceItemHistory` |
| `test_compliance_calendar_models.py` | `test_calendar_event_is_tenant_scoped`, `test_reminder_rule_is_tenant_scoped`, `test_reminder_history_links_compliance_item` | Attribute assignment on calendar and reminder models |
| `test_llp_compliance_models.py` | `test_llp_compliance_workspace_is_tenant_scoped`, `test_llp_checklist_links_workspace`, `test_llp_history_links_workspace` | Attribute assignment |
| `test_annual_filing_models.py`, `test_event_filing_models.py` | Workspace, checklist and history link tests | Attribute assignment |
| `test_compliance_work_api.py` | `test_completing_an_item_dates_it_and_audits_the_actor`, `test_assigning_an_owner_outside_the_tenant_is_rejected`, `test_assigning_an_owner_is_recorded_in_the_item_history` (plus task and fixed-asset tests) | Router behaviour for compliance items with a fake session: completion date, history actor, tenant check on owner |

The frontend derives due buckets from stored dates in `frontend/src/utils/compliance.ts` (`isComplianceDone`, `complianceBucket`, `complianceHealth`); these have no tests.

---

## 2. Target design

### Evaluator contract to test against

The evaluator must be a pure function so tests need no database:

```text
evaluate(rule_version, entity_facts, period, as_of) -> [ComplianceObligation]
  rule_version   immutable snapshot: code, version, effective_from/to, applicability, due-date expression, extensions
  entity_facts   entity_type, company_class, listing status, paid-up capital, turnover, incorporation date, events
  period         financial year (start_date, end_date) or triggering event (type, event_date)
  as_of          evaluation date, for choosing the effective rule version
```

Each obligation carries the rule code and rule version that produced it, so a compliance item can always be traced back.

### Table-driven cases per rule version

Rule fixtures live beside the tests as data, one file per rule version, mirroring the repository layout planned for `compliance-rules/`:

```text
backend/tests/compliance/
  cases/
    <rule-code>/<version>.cases.json   expected obligations for a list of inputs
  test_rule_cases.py                   parametrised over every cases file
  test_rule_versions.py                version selection and reproducibility
```

A case row:

```json
{
  "name": "private company, FY ending 31 March, AGM held",
  "entity_facts": {"entity_type": "COMPANY", "company_class": "PRIVATE"},
  "period": {"start_date": "2025-04-01", "end_date": "2026-03-31"},
  "events": {"agm_date": "2026-09-20"},
  "as_of": "2026-10-01",
  "expect": [{"rule_code": "<code>", "rule_version": "<version>", "due_date": "<computed>"}]
}
```

The expected values in case files are taken from the rule version under test and reviewed by a compliance professional; they are not statements that a date is currently in force.

### Required case groups

| Group | Cases |
| --- | --- |
| Applicability | Each `compliance_rule_applicability` dimension in and out (`entity_type`, `company_class`, `listing_status`); each `operator` against boundary values (equal to threshold, one below, one above); missing fact → rule not applicable and reported as "insufficient data", never silently applicable |
| Due dates from FY end | FY ending 31 March; first FY longer than 12 months; FY end on a leap day; offsets that cross a month end and a calendar year |
| Due dates from an event | Event-triggered rules (for example appointment, allotment, office change, charge creation) with `due_offset_days` counted from the event date; event on the last day of a month |
| Chained dates | Obligations based on another date (for example a return due a number of days after the AGM, where the AGM itself has an outer limit from FY end); AGM not yet held → obligation pending with provisional date; AGM held late |
| Extensions | A general extension notified for a period moves the due date only for periods it covers; an entity-specific extension; extension expiry; overlapping extensions pick the latest end date; removing an extension restores the original date |
| Holidays and weekends | Whether the rule version says a due date on a non-working day moves; tested only once the rule data defines it |
| Frequency | Annual, half-yearly and one-time rules produce the right number of obligations per FY |
| Inactive rules | `is_active=False` produces nothing |

Orientation examples an engineer will meet (verify before encoding): the AGM time limit under section 96 of the Companies Act 2013, financial statements in AOC-4 under section 137 and the annual return in MGT-7 / MGT-7A under section 92 (both counted from the AGM), and LLP Form 11 and Form 8 under the LLP Act 2008 counted from the LLP financial year.

### Historical versions stay reproducible

- A released rule version is immutable. A change creates a new version with its own `effective_from`; the old version and its case file stay in the repository.
- `test_rule_versions.py` evaluates every historical case file against its own version and must still pass after any change: regenerating an old FY reproduces the original due dates.
- Version selection: `as_of` before, on and after `effective_from` / `effective_to` picks the right version; a gap between versions is an error.
- An API test asserts that editing a released rule version is refused (409) and that the change is recorded as a new version with an audit entry.

### Engine and API level

- Rebuilding obligations for an entity and FY is idempotent: running twice creates no duplicates and does not alter completed items.
- A rule change never rewrites `compliance_items` already completed or filed; affected open items are flagged for review.
- Tenant isolation: rules, overrides and items of tenant B are never used for tenant A.
- Every generated or recomputed item writes `compliance_item_history`.

---

## 3. Gaps

1. No evaluator, loader, applicability or due-date code exists (`backend/app/compliance/*` are placeholders).
2. `compliance_rules` is not versioned and is edited in place; historical reproduction is impossible as built.
3. `due_offset_days` / `due_date_basis` are stored but never evaluated; due dates are user-entered.
4. No extension or holiday model exists.
5. `compliance-rules/` and `backend/tests/compliance/` are empty, so there are no rule data files or case files.
6. Existing compliance tests check model attributes and router guards only.

---

## Related

- [strategy.md](strategy.md), [form-regression.md](form-regression.md), [backend.md](backend.md)
- [Compliance engine architecture](../architecture/compliance-engine.md)
- [PR-014 compliance engine](../../specs/PR-014-compliance-engine/README.md)
- [PR-015 compliance calendar and reminders](../../specs/PR-015-compliance-calendar-reminders/README.md)
- [PR-012 financial year](../../specs/PR-012-financial-year/README.md)
- [PR-029 LLP compliance](../../specs/PR-029-llp-compliance/README.md)
- Mock screens: `specs/mockscreens/13-compliance/13.2 compliance-calendar.png`, `13.3 compliance-checklist.png` (prompts in `specs/mockscreens/prompts/13-compliance/`)

_Last reviewed: 2026-10-03 (static review of the working tree)._
