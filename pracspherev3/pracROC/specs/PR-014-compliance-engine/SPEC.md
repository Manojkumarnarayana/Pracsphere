# PR-014-compliance-engine — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-014 |
| Name | Compliance Engine |
| Product | PracROC |
| Status | Partial — data model, CRUD API, compliance dashboard and stage checklist are built; rule evaluation and item generation are not |
| Priority | Critical (the checklist, calendar, workflow and filing batches hang off compliance items) |
| Type | Feature batch (backend schema + API + frontend screens) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-012; migration follows PR-013 (`0013_documents`) |
| Requirement code | `CMP` |

---

## 2. Purpose

PracROC compliance is rule-driven. A firm must not rely on a developer editing code when a due date, an applicability threshold or a form changes. This batch defines the compliance rule master, the applicability conditions attached to each rule, the compliance items (obligations) an entity owes for a financial year or after an event, and the history of each item.

The original batch note said: "This batch creates the data and API foundation. Advanced rule evaluation and scheduler execution will be expanded later." That is still the state of the code on 2026-10-03: the foundation exists, the evaluation does not.

---

## 3. Objectives

The engine must support:

1. Recurring annual obligations tied to a financial year.
2. Event-triggered obligations (an appointment, an allotment, a charge, a change of office).
3. Entity-type applicability (company, LLP and their classes).
4. Financial-year applicability.
5. Due-date rules expressed as data: a basis date plus an offset, with exceptions.
6. Generated compliance items, one per applicable rule per entity per period or event.
7. Status tracking of each item from creation to completion.
8. Evidence and history for every item.
9. Versioned rules, so an item always points to the rule version that produced it.

Objectives 1 to 6 and 9 are **target**: the tables can hold the metadata, but nothing evaluates it. Objectives 7 and 8 are **partial**.

---

## 4. Scope

### 4.1 In scope

- Tables `compliance_rules`, `compliance_rule_applicability`, `compliance_items`, `compliance_item_history`.
- REST API under `/api/v1/compliance` for rules, items and item history.
- Applicability evaluation, due-date computation, item generation and exceptions (target).
- Screens: Compliance Dashboard (`#compliance`), Compliance Checklist (`#compliance/checklist`), Compliance Rules (`#compliance/rules`).

### 4.2 Out of scope

- Calendar events and reminders (PR-015), tasks and approvals (PR-016), MCA form preparation (PR-017), filing workspaces (PR-019, PR-020), LLP workspaces (PR-029), AI assistance (PR-044).
- Sending notifications of any kind.
- Fee and additional-fee computation.

---

## 5. Domain Model and Business Rules

### 5.1 Concepts

| Concept | Table | Meaning |
| --- | --- | --- |
| Compliance rule | `compliance_rules` | A definition of one obligation: what it is, which form it uses, how often or on what trigger it arises, and how the due date is derived |
| Applicability condition | `compliance_rule_applicability` | A row that narrows a rule to an entity type, company class or listing status, or states a generic `condition_key` / `operator` / `condition_value` test |
| Compliance item | `compliance_items` | One obligation of one entity, optionally for one financial year, optionally produced by one rule, with a due date, status, priority and owner |
| Item history | `compliance_item_history` | An event on an item: a status change, an owner change or a manually recorded event |

### 5.2 Values that actually appear in the code

No column in this batch has an enum or a CHECK constraint. All classification fields are free-text strings; the router upper-cases most of them on write. The only literal values in the source are:

| Field | Literal in code | Where |
| --- | --- | --- |
| `compliance_rules.trigger_type` | default `SCHEDULED` | model, schema, migration `server_default` |
| `compliance_rules.priority`, `compliance_items.priority` | default `NORMAL` | model, schema, migration `server_default` |
| `compliance_items.status` | default `UPCOMING` | model, schema, migration `server_default` |
| `compliance_item_history.event_type` | `STATUS_CHANGED`, `OWNER_CHANGED` | written by `update_item` in `backend/app/api/v1/compliance.py` |
| `compliance_items.status` (closing values) | `DONE_STATUSES = {"COMPLETED", "COMPLETE", "FILED", "CLOSED", "DONE"}` | module constant in `backend/app/api/v1/compliance.py`; used only to stamp `completed_date` |
| `compliance_rules.module` | `ANNUAL_FILING` | example value in `backend/tests/test_compliance_models.py` |
| `compliance_rules.compliance_type` | `ANNUAL` | example value in the same test |
| `compliance_rule_applicability.entity_type` | `COMPANY` | example value in the same test |

The frontend recognises more status strings than the backend defines:

- The dashboard, checklist and calendar derive one state per item with `complianceState` (`frontend/src/utils/complianceLifecycle.ts`): Completed, Overdue (past due date), Due Soon (within 15 days), Under Review, In Preparation, Upcoming; the stored status only decides the working stage.
- `frontend/src/utils/compliance.ts` treats `COMPLETED`, `COMPLETE`, `FILED`, `CLOSED`, `DONE` and `NOT_APPLICABLE` as done, recognises `OVERDUE` and `NOT_STARTED`, and derives the buckets `ON_TRACK`, `DUE_SOON`, `OVERDUE`, `NOT_STARTED` using `DUE_SOON_DAYS = 15`.
- The dashboard mock prompt lists `Upcoming, Due Soon, Overdue, In Preparation, Under Review, Completed`; the checklist prompt lists `Not Started, Documents Pending, Preparing, Review, Filing, Completed`.

### 5.3 Rules enforced as built

1. A rule, an item and a history row always carry the `tenant_id` of the request context; the client cannot supply it.
2. An item must reference an entity of the same tenant (`Invalid entity`, 400).
3. If an item names a financial year, that year must belong to the same tenant **and** the same entity (`Invalid financial year`, 400).
4. If an item names a rule, the rule must belong to the same tenant (404 otherwise).
5. If an item names an owner (`owner_user_id`), that user must hold an active membership of the same tenant (`validate_owner`, `Invalid owner`, 400). On `PATCH` the check runs only when a non-null owner different from the stored one is sent.
6. When `PATCH /compliance/items/{item_id}` changes `status`, one `STATUS_CHANGED` history row is written in the same transaction with `from_status`, `to_status` and `changed_by_id = context.user.id`. If the new status is in `DONE_STATUSES` and `completed_date` is empty, `completed_date` is set to `date.today()` (server date). Reopening does not clear it.
7. When `PATCH` changes `owner_user_id`, one `OWNER_CHANGED` history row is written with the acting user (`from_status` and `to_status` both hold the current status; the old and new owner are not stored).
8. A manually recorded history row always takes its actor from the authenticated session, never from the payload.
9. Rules are never deleted through the API; they are deactivated with `is_active = false`. Items are never deleted through the API.

### 5.4 Target rules (not yet implemented)

1. **Applicability.** A rule applies to an entity when every applicability row for that rule matches the entity (entity type, company class, listing status, and each key / operator / value condition evaluated against entity and financial-year facts).
2. **Due date.** `due_date = basis date (named by due_date_basis) + due_offset_days`, adjusted by any exception that applies. The basis date comes from the financial year (for example the FY end or the AGM date) or from the triggering event.
3. **Generation.** For each active, applicable rule the engine creates at most one open item per entity per financial year (scheduled rules) or per triggering event (event rules). Generation must be idempotent.
4. **Lifecycle.** A defined status set with validated transitions (as built only `completed_date` is stamped on a closing status; any string is still accepted); an item whose due date has passed is reported as overdue by derivation, not by a nightly rewrite of the row.
5. **Versioning.** Editing a rule creates a new version with an effective-from date. Items keep the version that produced them.
6. **Exceptions.** Exemptions, extensions and relaxations are recorded as data with a source reference and are applied at evaluation time.

### 5.5 Statutory orientation

The rules this engine must be able to represent include, for example, the annual filings of a company under the Companies Act 2013 (financial statements under section 137 in form AOC-4; the annual return under section 92 in form MGT-7 or MGT-7A), the annual filings of an LLP under the LLP Act 2008 (Form 11 annual return; Form 8 statement of account and solvency), the director KYC under the Companies (Appointment and Qualification of Directors) Rules 2014 (DIR-3 KYC) and event filings such as auditor appointment (ADT-1) or director changes (DIR-12). Several of these are due a fixed number of days after a basis date such as the AGM, the financial-year end or the event date, which is exactly what `due_date_basis` and `due_offset_days` are meant to hold.

No statutory rule is seeded in the repository. Due dates, fees, thresholds and form versions change by MCA notification; the authoritative values must be held in versioned compliance rules, carry a source reference, and be re-verified against current MCA notifications before use. Nothing in this folder is a guaranteed current statutory value.

---

## 6. Architecture and Flow

### 6.1 As built

```text
Browser (#compliance, #compliance/rules)
  └─ frontend/src/api/compliance.ts  (listComplianceItems, listComplianceRules)
       └─ apiClient  →  Authorization: Bearer <jwt>, X-Tenant-ID: <uuid>
            └─ FastAPI  backend/app/api/v1/compliance.py
                 ├─ get_tenant_context  (membership check)
                 ├─ require_admin       (mutations only)
                 └─ SQLAlchemy Session  →  compliance_rules
                                           compliance_items  → compliance_item_history
                                           (compliance_rule_applicability is never touched)
```

The router talks to the session directly. There is no service, repository, event or worker.

### 6.2 Target (not yet implemented)

```text
Triggers:  FY opened / FY facts changed / entity classified / event recorded / rule version published / manual "generate"
     │
     ▼
rule_loader   → active rule versions for the tenant (plus seeded statutory library from compliance-rules/)
applicability → entity + FY facts  ×  rule conditions  →  applicable rules
due_dates     → basis date + offset − exceptions       →  due date
engine        → upsert compliance_items (idempotent)   →  compliance_item_history (GENERATED / REGENERATED)
     │
     ▼
PR-015 calendar events and reminders · PR-016 tasks and approvals · checklist screen
```

The file names in the target diagram are the placeholder modules that already exist under `backend/app/compliance/`.

---

## 7. Data Model Summary

Four tables, all with `tenant_id` (FK to `tenants.id`, `ON DELETE CASCADE`, indexed) and `created_at` / `updated_at`. See [DATABASE.md](DATABASE.md).

| Table | Key links |
| --- | --- |
| `compliance_rules` | tenant |
| `compliance_rule_applicability` | tenant, rule (`CASCADE`) |
| `compliance_items` | tenant, rule (`SET NULL`), entity (`CASCADE`), financial year (`SET NULL`), owner user (`SET NULL`) |
| `compliance_item_history` | tenant, item (`CASCADE`), changed-by user (`SET NULL`) |

---

## 8. API Summary

Ten routes, all declared in `backend/app/api/v1/compliance.py`. See [API.md](API.md).

| Resource | Routes |
| --- | --- |
| Rules | `GET`, `POST /api/v1/compliance/rules`; `GET`, `PATCH /api/v1/compliance/rules/{rule_id}` |
| Items | `GET`, `POST /api/v1/compliance/items`; `GET`, `PATCH /api/v1/compliance/items/{item_id}` |
| Item history | `GET`, `POST /api/v1/compliance/items/{item_id}/history` |

There is no route for applicability, generation, summary counts or deletion.

---

## 9. Frontend Summary

| Hash | Component | State |
| --- | --- | --- |
| `#compliance` | `ComplianceDashboardPage` | Built: cards, charts, panels, Add Compliance, export |
| `#compliance/checklist` | `ComplianceChecklistPage` | Built: stage checklist; `?item=<id>` selects an item |
| `#compliance/rules` | `ComplianceRulesPage` | Wired to `listComplianceRules`; read-only |

See [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-Rule Compliance

| # | Platform rule | Position of this batch |
| --- | --- | --- |
| 1 | No hard-coded MCA form logic in UI | Met as far as it goes: the pages render API rows and contain no form logic. `form_code` is a free-text label, not a link to a versioned form definition (PR-017). |
| 2 | Configurable, versioned compliance rules; no hard-coded due dates | Partial. Rules are configurable rows and no due date is hard-coded anywhere in this module. Rules are **not** versioned and are not evaluated. |
| 3 | Tenant isolation | Met in the router: every select filters on `context.tenant.id` and cross-references to entity, financial year, rule and owner (active tenant membership) are tenant-checked. |
| 4 | Audit sensitive mutations | Partial. Item status and owner changes produce an attributed history row (`changed_by_id = context.user.id`, no `event_at`). Due-date, priority and notes changes, and all rule creation and edits, leave no trace. There is no central audit service. |
| 5 | Human review of AI-derived data | Not applicable; this module takes no AI input. |
| 6 | Never overwrite filing evidence | No evidence is stored here. History rows cannot be edited or deleted through the API, but nothing at database level prevents it. |
| 7 | Schema change through migrations | Met: `0014_compliance_engine`. |
| 8 | Integration adapters | Not applicable. |
| 9 | Preserve historical rule versions; provenance | Not met: in-place rule edits, no version, no source reference. |
| 10 | Maker-checker on critical workflows | Not met: a rule edit or an item completion takes effect immediately. |
| 11 | Acceptance checklist must pass | Open — see [ACCEPTANCE.md](ACCEPTANCE.md). |

---

## 11. Non-Functional Requirements

| Area | Requirement | As built |
| --- | --- | --- |
| Determinism | The same rule version and the same entity facts must always yield the same items and due dates | Planned (no evaluation) |
| Idempotency | Re-running generation must not create duplicates | Planned |
| Explainability | Each generated item must record which rule version and which facts produced it | Planned (`rule_id` only) |
| Performance | List endpoints must be paginated and filterable by indexed columns | Not met: unbounded lists; `status` and `due_date` are not indexed |
| Auditability | Every mutation attributable to a user and a time | Partial: item status and owner changes only |
| Time zone | Due dates are calendar dates in Indian Standard Time | `due_date` is a `DATE`; the frontend helper compares against the browser clock |
| Availability of the engine | Generation runs in a background worker, not in a request | Planned (`backend/app/workers/*` are placeholders) |

---

## 12. Risks and Open Questions

1. **Condition language.** `condition_key` / `operator` / `condition_value` are three free-text columns. The set of keys (paid-up capital, turnover, listing status, AGM date present, and so on), the operators and how multiple rows combine (all-of or any-of) are undefined.
2. **Tenant rules versus statutory library.** Rules are tenant-owned rows. Whether a shared statutory library is seeded into every tenant from `compliance-rules/` or referenced globally is undecided; `rule_loader.py` is empty.
3. **Status vocabulary.** Several vocabularies exist (backend default, dashboard page, helper, the two mock prompts). One canonical list must be chosen before a CHECK constraint or transition table is added.
4. **Overdue.** Overdue is partly a stored status (`OVERDUE`) and partly derived from `due_date` in `frontend/src/utils/compliance.ts`. The two can disagree.
5. **Cascade on entity delete.** `compliance_items.entity_id` is `ON DELETE CASCADE`, which would erase compliance history if an entity row were ever hard-deleted. This conflicts with "permanent compliance history" in the core flow.
6. **Unhandled integrity errors.** By reading the code, a `PATCH` that sends an explicit `null` for a NOT NULL rule column (for example `name` or `is_active`), or an explicit `null` for `status` or `priority` on an item, would reach the database and surface as a 500. Not executed in this review.
7. **Link to events.** `related_reference_type` / `related_reference_id` are untyped strings; how an event-triggered item points at its event is undefined.

---

## 13. Definition of Done

- [ ] Rules are versioned and effective-dated; an item records the rule version that produced it.
- [ ] Applicability conditions can be managed through the API and are evaluated against entity and financial-year facts.
- [ ] Due dates are computed from rule metadata; no due date is typed by hand for a generated item.
- [ ] Items are generated idempotently for a financial year and for events; exceptions are applied.
- [ ] Item status has a defined vocabulary with validated transitions and a complete, attributed history.
- [ ] Rule and item mutations are audited with actor and time; rule changes support maker-checker.
- [ ] List endpoints are paginated; mutations use permission codes.
- [ ] Dashboard, checklist and rules screens match their mock screens and handle loading, empty and error states.
- [ ] API, tenant-isolation, authorization and engine tests exist and have been run.
- [ ] Every criterion in [ACCEPTANCE.md](ACCEPTANCE.md) is signed off.
