# PR-030-xbrl — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-030 |
| Name | XBRL |
| Product | PracROC |
| Status | Partial — workspace, fact-mapping, review and structural-validation records are built; taxonomy, tagging, instance generation and MCA validation are not |
| Priority | High for entities that must file financial statements in XBRL; not applicable to others |
| Type | Feature batch (domain module) |
| Dependencies | PR-002, PR-003, PR-004, PR-006, PR-012 upstream; PR-031 and PR-019 downstream |

---

## 2. Purpose

PracROC XBRL coordinates financial-statement tagging and filing preparation. For each entity and financial year it tracks the taxonomy and taxonomy version, applicability, mapping progress, the mapped facts, validation state, pre-scrutiny state, the instance document and XML references, and the workspace history.

The batch as originally generated provided persistence and workflow foundations only. That statement still holds: the code does not implement the official MCA validation engine, does not read a taxonomy and does not write XBRL XML. This specification records that foundation and defines the remaining target.

---

## 3. Objectives

1. Give every XBRL-applicable entity and financial year one workspace that shows how far tagging has progressed.
2. Hold the mapping between financial-statement lines and taxonomy concepts as reviewable, attributable records.
3. Never let an automated mapping suggestion count as mapped until a person accepts it.
4. Validate on the server so every client sees the same findings, and keep each run and its findings.
5. Generate the instance document from accepted, validated facts against a specific taxonomy version (target).
6. Keep generated instance documents and validation reports as immutable, versioned filing evidence (target).
7. Feed XBRL readiness to the annual-filing workflow (target).

---

## 4. Scope

### In

- Workspace, fact mappings, validation runs and results, history.
- Taxonomy catalogue and version preservation.
- Contexts, units, dimensions, footnotes.
- Instance XML generation and storage.
- Structural, taxonomy and calculation validation; pre-scrutiny status.
- Dashboard, mapping workspace, validation screen, workspace detail.

### Out

- Financial-statement capture and import (PR-031).
- AOC-4 XBRL form preparation, DSC signing, MCA upload, SRN capture (PR-019, PR-023, PR-033, PR-022).
- Generating AI suggestions (PR-041); this module stores and reviews them.
- Cost-audit XBRL.

---

## 5. Domain model and business rules

### 5.1 Domain background

> Statutory references are for orientation. Applicability thresholds, taxonomy versions and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

Section 137 of the Companies Act, 2013 requires companies to file financial statements with the Registrar. The Companies (Filing of Documents and Forms in Extensible Business Reporting Language) Rules, 2015 require specified classes of companies to file them in XBRL using Form AOC-4 XBRL. The classes are defined by listing status, paid-up capital, turnover and Ind AS applicability, with sector exemptions. PracROC must not encode these classes in code or UI: applicability is a target compliance rule ([PR-014-compliance-engine](../PR-014-compliance-engine/README.md)).

An XBRL filing consists of a **taxonomy** (the dictionary of concepts published by the MCA, with label, presentation, calculation, definition and reference linkbases, issued in versions) and an **instance document** (the company's facts). Each fact names a concept, a **context** (entity, period, optional dimensions), a **unit** for numeric values, a value and optional **footnotes**. The MCA publishes a validation tool; a file is validated and pre-scrutinised before upload.

### 5.2 Concepts as built

| Concept | Table | Notes |
|---|---|---|
| Workspace | `xbrl_workspaces` | Unique per `(tenant_id, entity_id, financial_year_id)` |
| Fact mapping | `xbrl_fact_mappings` | One source line and, once mapped, its concept, context, unit and value |
| Validation run | `xbrl_validation_runs` | One server-side pass over a workspace's facts |
| Validation result | `xbrl_validation_results` | One failed or warning check from a run |
| History event | `xbrl_history` | Append-only log per workspace |

### 5.3 Status values quoted from the code

| Field | Values | Source |
|---|---|---|
| `xbrl_workspaces.workspace_status` | Default `NOT_STARTED`. No other value is defined in code; any upper-cased text up to 40 characters is accepted | `models/xbrl_workspace.py`, `api/v1/xbrl.py` |
| `xbrl_workspaces.mapping_status` | Default `NOT_STARTED`; `refresh_fact_counts` sets `NOT_STARTED`, `IN_PROGRESS` or `COMPLETED` | `api/v1/xbrl.py` |
| `xbrl_workspaces.validation_status` | Default `NOT_RUN`; a run sets `PASSED`, `WARNINGS` or `FAILED` | `services/xbrl/validation.py` (`ValidationOutcome.status`) |
| `xbrl_workspaces.prescutiny_status` | Default `NOT_RUN`; otherwise free text | model |
| `xbrl_fact_mappings.mapping_status` | Default `UNMAPPED`; `MAPPED`, `VALIDATED` (`MAPPED_STATUSES`); `SUGGESTED`, `REVIEW_REQUIRED` (`PENDING_REVIEW_STATUSES`); `NOT_APPLICABLE`, `EXCLUDED` (left out of validation) | `services/xbrl/validation.py` |
| `xbrl_fact_mappings.validation_status` | Default `NOT_RUN`; a run sets `PASSED`, `WARNING` or `FAILED` | `fact_validation_status` |
| `xbrl_fact_mappings.mapping_source` | Schema comment lists `MANUAL`, `IMPORTED`, `AI_SUGGESTED`, `RULE_SUGGESTED`; the router treats `AI`, `AI_SUGGESTED`, `RULE_SUGGESTED` as automated | `schemas/xbrl.py`, `AUTOMATED_MAPPING_SOURCES` |
| `xbrl_validation_runs.status` | `PASSED`, `WARNINGS`, `FAILED` | service |
| `xbrl_validation_results.severity` | `WARNING`, `ERROR`, `CRITICAL` | `CHECKS` |
| `xbrl_validation_results.status` | `WARNING` or `ERROR` | `Finding.status` |
| `xbrl_validation_results.validation_type` | `TAXONOMY`, `BUSINESS_RULE`, `MANDATORY`, `CALCULATION` | `CHECKS` |
| `xbrl_history.event_type` | Written by the router: `WORKSPACE_CREATED`, `WORKSPACE_STATUS_CHANGED`, `FACT_MAPPING_ACCEPTED`, `FACT_MAPPING_CLEARED`, `VALIDATION_RUN`; any other upper-cased text through the manual endpoint | `api/v1/xbrl.py` |

None of these is a database enum or check constraint.

### 5.4 Business rules as built

1. One workspace per tenant, entity and financial year (unique constraint; a duplicate create returns 409).
2. The entity must belong to the tenant, and the financial year must belong to the tenant and to that entity.
3. A fact created with an automated `mapping_source` and a mapped status is stored as `SUGGESTED`.
4. A fact cannot be `MAPPED` or `VALIDATED` without a `taxonomy_element`; it is stored as `UNMAPPED`.
5. Typing a concept into a fact without sending a status makes it `MAPPED` with `mapping_source = MANUAL` and clears `confidence`.
6. Clearing the concept returns the fact to `UNMAPPED` unless it is `NOT_APPLICABLE` or `EXCLUDED`.
7. Moving a fact into a mapped status, or changing the concept of a mapped fact, records the reviewer, the time and a `FACT_MAPPING_ACCEPTED` history event. Leaving a mapped status clears the reviewer and records `FACT_MAPPING_CLEARED`.
8. Changing a fact's concept, namespace, context, unit, value or mapping status resets its `validation_status` to `NOT_RUN`.
9. A fact's `validation_status` is only ever written by a validation run; it is ignored in create and update payloads.
10. Workspace counters and `mapping_status` are recomputed whenever a fact is created or updated and after each validation run.
11. The eight structural checks are listed in [BACKEND.md](BACKEND.md) section 6.

### 5.5 Target rules (not yet implemented)

- Applicability decided by a versioned compliance rule, with the rule version recorded on the workspace.
- `taxonomy_version` chosen from a catalogue; concept, context and unit validated against that version.
- Calculation-linkbase and mandatory-element validation.
- A workspace cannot reach a ready state with unreviewed suggestions, failed validation or a stale validation run.
- Maker-checker: the reviewer of a mapping and the approver of the workspace differ from the preparer.
- Generated instance documents are stored as immutable document versions; a regeneration creates a new version.

---

## 6. Architecture and flow

As built:

```text
Browser (hash route #xbrl, #xbrl/<id>)
   │  axios client adds Authorization + X-Tenant-ID
   ▼
FastAPI router  backend/app/api/v1/xbrl.py
   │  get_tenant_context → TenantContext(tenant, membership_role, user)
   │  require_admin(context) on every mutation
   ├── workspace CRUD ───────────────► xbrl_workspaces
   ├── fact create / update ─────────► xbrl_fact_mappings ──► refresh_fact_counts(workspace)
   │        └── accept / clear ──────► xbrl_history
   ├── POST /{id}/validate
   │        └── services/xbrl/validation.py: validate_facts(facts)
   │                 ├──► xbrl_validation_runs
   │                 ├──► xbrl_validation_results
   │                 ├──► fact.validation_status, workspace.validation_status
   │                 └──► xbrl_history (VALIDATION_RUN)
   └── history list / manual append ─► xbrl_history
```

Target (not yet implemented):

```text
Financial statements (PR-031) ─► import lines as facts ─► suggestion source (rules / AI, PR-041)
        ─► human review ─► tagging (contexts, units, dimensions, footnotes)
        ─► taxonomy + calculation validation ─► instance XML generation
        ─► document store (PR-013, immutable version) ─► MCA validation / pre-scrutiny adapter (PR-033)
        ─► annual filing AOC-4 XBRL (PR-019) ─► SRN / acknowledgement (PR-022) ─► audit trail (PR-048)
```

There is no service layer other than the validation module, no repository, no worker and no event emission. The router holds the persistence logic.

---

## 7. Data model summary

Five tables, all with `tenant_id` (indexed, `ON DELETE CASCADE` to `tenants`): `xbrl_workspaces`, `xbrl_fact_mappings`, `xbrl_history` (revision `0030_xbrl`), `xbrl_validation_runs`, `xbrl_validation_results` (revision `0052_compliance_xbrl_validation`, which also adds four review columns to `xbrl_fact_mappings`). Detail in [DATABASE.md](DATABASE.md).

---

## 8. API summary

Twelve routes under `/api/v1/xbrl`: workspace list/create/read/update, fact list/create/update, validation report read, validation run, tenant-wide validation-run list, history list/append. Reads need tenant membership; mutations need `owner`, `admin` or `superuser`. Detail in [API.md](API.md).

---

## 9. Frontend summary

Hash routes `#xbrl`, `#xbrl/mapping`, `#xbrl/validation`, `#xbrl/<id>`, `#xbrl/<id>/mapping` and `#xbrl/<id>/validation`. The dashboard lists workspaces with a derived stage and creates workspaces; the mapping page adds, edits, accepts and clears fact mappings; the validation page runs the server-side checks and shows the latest report and run trend. Detail in [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-rule compliance

| Rule | Position |
|---|---|
| No hard-coded MCA form logic in UI | Met for what exists: the pages only display records. No taxonomy or form logic is in the UI. |
| Versioned form definitions / preserved versions | Not met: `taxonomy_version` is free text; there is no taxonomy catalogue to preserve. |
| Configurable compliance rules | Not met: applicability is a manual boolean; validation checks are a Python constant (`CHECKS`), not versioned configuration. |
| Tenant isolation | Met in the router: every query filters by `context.tenant.id`; entity and financial year are checked against the tenant. |
| Audit sensitive changes | Partial: module history only, incomplete event coverage, no central audit log. |
| Human review of AI-derived statutory data | Partial: enforced on fact creation and recorded on acceptance; no maker-checker separation; `IMPORTED` facts may be created as `MAPPED` directly. |
| Never overwrite filing evidence | Not applicable yet for generated files (none exist). References are overwritable strings; validation runs and results are insert-only. |
| Database migrations | Met: `0030_xbrl.py`, `0052_compliance_xbrl_validation.py`. |
| Integration adapters | Not started: no MCA validation or pre-scrutiny adapter. |
| Source provenance | Partial: `mapping_source`, `confidence`, `source_reference` on facts. |
| Maker-checker | Not met. |

---

## 11. Non-functional requirements

- Validation of a workspace runs in the request and loads every fact into memory; the target is a background job for large workspaces (no worker exists).
- Fact lists and history lists are unpaginated; the target is server-side pagination and filtering.
- Numeric parsing accepts Indian digit grouping and bracketed negatives (`parse_number`); values are stored as text.
- All timestamps are timezone-aware columns.
- The module must keep working when XBRL is not applicable to an entity: no workspace is required.

---

## 12. Risks and open questions

1. Structural checks passing does not mean the MCA validation tool will pass the file. The UI must not present `PASSED` as filing-ready until taxonomy validation exists.
2. Free-text statuses allow values the UI and counters do not understand.
3. `prescutiny_status` is misspelt in the column, schema and client; renaming it is a breaking change that needs a migration and a coordinated client update.
4. Nine `0052_*` revision files, including the XBRL one, declare `down_revision = "0051_release_acceptance"`; the merge revision `0053_mockscreen_merge` joins them. That `alembic heads` reports a single head was not confirmed by running Alembic (see [MIGRATION.md](MIGRATION.md)).
5. Open: taxonomy storage format (database tables or packaged files), and whether instance generation runs in-process or through an external tool behind an adapter.
6. Open: how standalone and consolidated filings for the same entity and year fit the one-workspace-per-entity-year constraint.

---

## 13. Definition of done

- All requirements in [REQUIREMENTS.md](REQUIREMENTS.md) are `Built`.
- Taxonomy versions are stored and selectable; concepts, contexts and units validate against the selected version.
- An instance document can be generated, stored as an immutable version and revalidated.
- The mapping and validation screens are wired and match their mock screens.
- Permission codes replace the role check; maker-checker is enforced.
- Every mutation is audited with actor, time, before and after.
- API, tenant-isolation, authorization and frontend tests exist and have been executed.
- [ACCEPTANCE.md](ACCEPTANCE.md) is signed off.
