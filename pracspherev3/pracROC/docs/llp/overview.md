# LLP overview

This document introduces the Limited Liability Partnership (LLP) as a legal form under the Limited Liability Partnership Act 2008 and the LLP Rules 2009: how an LLP is identified (LLPIN), who runs it (partners and designated partners with a DIN / DPIN), what governs it (the LLP agreement), what funds it (contribution), where it is registered (registered office), and how its compliance cycle differs from a company's. It then maps each concept to the PracROC modules that hold it (PR-006 entity master, PR-008 LLP master, PR-029 LLP compliance) and records the gaps between the master plan and the code. It is written for engineers new to Indian corporate compliance.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. What an LLP is

An LLP is a body corporate formed by registration under the LLP Act 2008 (in force from 31 March 2009). It combines the internal flexibility of a partnership with the limited liability of a company:

- It is a separate legal entity with perpetual succession (section 3); it can own property, sue and be sued in its own name.
- A partner is not personally liable for the LLP's obligations merely by being a partner, and is not liable for another partner's wrongful act (sections 27 and 28); liability is limited to the agreed contribution, except in cases of fraud (section 30).
- Its internal affairs (profit sharing, decision making, admission and exit of partners) are governed by the LLP agreement, not by a statutory structure of shareholders, board and general meetings.
- It is administered by the Ministry of Corporate Affairs and registered with a Registrar of Companies in the same way as a company, and files on the MCA21 V3 portal (LLP forms moved to V3 in 2022; see [../mca/mca-v3.md](../mca/mca-v3.md)).

The LLP (Amendment) Act 2021 decriminalised many defaults, introduced the **small LLP** category (contribution and turnover below notified thresholds, with lower fees and penalties) and enabled accounting and auditing standards for LLPs (section 34A). A 2022 notification under section 67 applied selected Companies Act 2013 provisions (for example significant beneficial ownership and disqualification rules) to LLPs with modifications. Treat the exact thresholds and the list of applied provisions as values to be looked up, not remembered.

## 2. Key concepts

| Concept | What it is | Governing provision (orientation) | Detail |
|---|---|---|---|
| **LLPIN** | The LLP Identification Number allotted on incorporation, a seven-character code of the form `AAA-1234`. It plays the role a CIN plays for a company and appears on every filing. | Certificate of incorporation, section 12 | This document, section 5 |
| **Partner** | Any individual or body corporate that has become a partner under the LLP agreement. Minimum two partners (section 6); an LLP that carries on business with one partner for more than six months exposes that partner to unlimited liability. | Sections 5, 6, 22 | [partners.md](partners.md) |
| **Designated partner** | At least two partners who are individuals, at least one resident in India, responsible for compliance with the Act and liable to penalties for the LLP's defaults. A body-corporate partner acts through a nominated individual. | Sections 7, 8, 9 | [partners.md](partners.md) |
| **DIN / DPIN** | The identification number every designated partner must hold. Section 7(6) applies the company-law DIN provisions to the Designated Partner Identification Number, and in practice one DIN serves as both; a designated partner today obtains a DIN (through FiLLiP at incorporation or DIR-3 later) and must keep it active through the periodic DIR-3 KYC. | Section 7(6); LLP Rules rule 10 | [partners.md](partners.md) |
| **LLP agreement** | The written agreement between the partners, or between the LLP and its partners, that sets out mutual rights and duties. It must be filed with the Registrar within 30 days of incorporation and every change must be filed within 30 days (Form 3). Where the agreement is silent, the First Schedule applies (equal profit sharing, decision by majority, and so on). | Section 23; rule 21 | [contribution.md](contribution.md), [forms.md](forms.md) |
| **Contribution** | What each partner undertakes to bring in: money, tangible or intangible property, or services. The obligation is stated in the agreement; non-monetary contribution must be valued and disclosed in the accounts. There is no share capital and no shares. | Sections 32, 33; rule 23 | [contribution.md](contribution.md) |
| **Registered office** | The address to which all communications and notices are sent. Every LLP must have one from incorporation; a change is notified to the Registrar within 30 days (Form 15), with extra conditions when the office moves between states. | Section 13; rule 17 | This document, section 5 |
| **Financial year** | 1 April to 31 March. An LLP incorporated after 30 September may close its first financial year on 31 March of the following year (up to 18 months). | Section 2(1)(l) | [annual-filing.md](annual-filing.md) |
| **Books of account, Statement of Account and Solvency, Annual Return** | The LLP keeps books on a cash or accrual basis, files Form 8 (Statement of Account and Solvency) and Form 11 (Annual Return) every year, and is audited only above a threshold. | Sections 34, 35; rules 24, 25 | [annual-filing.md](annual-filing.md) |

## 3. How an LLP differs from a company

The differences below are what an engineer coming from the company modules must unlearn.

| Topic | Company (Companies Act 2013) | LLP (LLP Act 2008) | Consequence for PracROC |
|---|---|---|---|
| Identifier | CIN (21 characters) | LLPIN (7 characters) | `entities.cin` and `entities.llpin` are separate nullable columns; `entity_type` decides which is relevant. |
| Owners / managers | Shareholders own; directors manage; KMP are appointed | Partners both own and manage; designated partners carry the compliance duty | No shareholder, share capital or director modules apply; PR-008 `llp_partners` replaces PR-009 / PR-010 for LLPs. |
| Capital | Authorised, issued, paid-up share capital; allotments (PAS-3), alterations (SH-7) | Contribution (obligation and received), monetary and non-monetary; changed by amending the agreement (Form 3) | `llp_contribution_profiles` and `llp_partners.contribution_amount`; the PR-027 share-capital module does not apply. The `AddEntityPage` relabels the `authorised_capital` box as "Total Contribution (₹)" for LLPs. |
| Constitution | Memorandum and Articles of Association | LLP agreement | `llp_agreements` holds agreement metadata and Form 3 status. |
| General meetings | Annual General Meeting mandatory (section 96); board meetings | No statutory requirement for an AGM or board meetings; the agreement decides how decisions are taken | `entity_financial_years.agm_due_date` is not meaningful for an LLP; PR-024 meetings is optional for LLPs. |
| Annual accounts filing | AOC-4 / AOC-4 XBRL (financial statements, section 137) | Form 8, Statement of Account and Solvency (section 34) | PR-029 tracks `form8_status`; PR-030 XBRL does not apply to LLPs. |
| Annual return | MGT-7 / MGT-7A (section 92) | Form 11 (section 35) | PR-029 tracks `form11_status`. |
| Audit | Statutory audit for every company | Audit unless the LLP falls within the rule 24(8) exemption (turnover or contribution not exceeding the prescribed limits); in practice audit applies when both exceed them | Audit applicability is a rule input, not a constant (see [annual-filing.md](annual-filing.md)). |
| Statutory registers | Members, directors, charges, and so on (PR-026) | No statutory registers in the company sense; records of partners and the agreement | PR-026 registers are company-oriented. |
| Director KYC | DIR-3 KYC for every DIN holder | Same, because designated partners hold a DIN | PR-009 `director_kmp_compliance_status.dir3_kyc_status` is the only KYC field in the schema and is keyed to `director_kmp_people`, not to `llp_partners`. |
| Late filing | Additional fee under section 403 and the fee rules | Additional fee under section 69 and the LLP fee rules (revised in 2022, with lower amounts for small LLPs; verify current rates) | Fees are recorded, not computed (PR-021 `filing_register`). |

## 4. The LLP lifecycle and its forms

```text
Name reservation (RUN-LLP)
   -> Incorporation (FiLLiP; LLPIN allotted; DINs can be allotted here to a limited number of proposed designated partners)
      -> LLP agreement filed within 30 days (Form 3)
         -> Running the LLP
              partner admitted / ceases / changes designation ..... Form 4 (+ Form 3 if the agreement changes)
              agreement amended (contribution, profit share) ....... Form 3
              registered office moved .............................. Form 15
              name changed ......................................... Form 5
              every financial year ................................. Form 11 (annual return), Form 8 (accounts and solvency)
              every DIN holder, periodically ....................... DIR-3 KYC
         -> Closure: strike-off application (Form 24) or winding up
```

The catalogue with triggers, time limits and signatories is in [forms.md](forms.md).

## 5. How PracROC models this

PracROC treats an LLP as an entity (PR-006) with LLP-specific master data (PR-008) and an annual compliance workspace per financial year (PR-029). All three are CRUD modules with per-tenant tables; there is no rule engine, workflow engine or MCA connector behind them (see [../architecture/compliance-engine.md](../architecture/compliance-engine.md)).

### 5.1 Entity master (PR-006)

- Table `entities` (`backend/app/models/entity.py`): `entity_type` is a free-text column that the entities router upper-cases; the LLP routers accept only the literal `"LLP"` (`get_llp_entity` in `backend/app/api/v1/llp_master.py` raises 400 "Entity is not an LLP" for anything else). `llpin` is a nullable, indexed `String(30)`; `roc_jurisdiction`, `incorporation_date`, `pan`, `tan`, `gstin`, `business_activity` and `assigned_manager_id` are shared with companies.
- Registered office: `entity_addresses` (`address_type` defaults to `"REGISTERED"`, `is_primary` flag) through `GET/POST /api/v1/entities/{entity_id}/addresses`. There is no registered-office change event or Form 15 tracking.
- Financial years: `entity_financial_years` (`fy_label`, `start_date`, `end_date`, `is_current`, `status` default `"OPEN"`, `agm_due_date`, `annual_filing_due_date`) through `backend/app/api/v1/financial_years.py`. Due dates are typed in; nothing derives the Form 8 / Form 11 dates from the year end.
- Frontend: `AddEntityPage.tsx` offers `LLP` as an entity type and shows an LLPIN field for it; `EntityDetailsPage.tsx` computes `isLlp` and links "Master Data" to `#entities/<id>/llp-master`.

### 5.2 LLP master (PR-008)

Migration `backend/migrations/versions/0008_llp_master.py` (revision `0008_llp_master`, revises `0007_company_master`) creates five tables, each with `tenant_id` and `entity_id` foreign keys (`ondelete="CASCADE"`) and indexes `ix_<table>_tenant_id` / `ix_<table>_entity_id`:

| Table | Model | One row per | Purpose |
|---|---|---|---|
| `llp_profiles` | `LlpProfile` | entity (`uq_llp_profiles_tenant_entity`) | `llp_name`, `llpin`, `roc_jurisdiction`, `business_activity`, `total_partners`, `designated_partners`, `total_contribution_text`, `status_detail` (all nullable text; the counts are `String(40)`, not integers) |
| `llp_partners` | `LlpPartner` | partner | see [partners.md](partners.md) |
| `llp_contribution_profiles` | `LlpContributionProfile` | entity | see [contribution.md](contribution.md) |
| `llp_agreements` | `LlpAgreement` | entity (`uq_llp_agreements_tenant_entity`) | `agreement_date`, `effective_date`, `last_amended_date`, `form_3_status`, `form_3_srn`, `document_reference`, `summary` |
| `llp_mca_sync_states` | `LlpMcaSyncState` | entity (`uq_llp_mca_sync_states_tenant_entity`) | `sync_status` default `"NOT_SYNCED"`, `last_synced_at`, `last_source`, `last_error`, `external_reference`, `raw_snapshot_json` |

Router `backend/app/api/v1/llp_master.py` (tag `llp-master`, registered in `backend/app/api/router.py` under `/api/v1`):

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/llp-master/overview` | All LLP entities of the tenant with `partner_count`, `designated_partner_count`, `total_contribution`, optional `partner_changes` since `?changes_since=`, and sync status (`LlpOverviewRead`). Five queries; returns `[]` without further lookups when the tenant has no LLPs. |
| GET / PUT | `/api/v1/entities/{entity_id}/llp-profile` | Upsert of the single profile row |
| GET / POST | `/api/v1/entities/{entity_id}/llp-partners` | List (designated partners first, then by name) and create |
| GET / PUT | `/api/v1/entities/{entity_id}/llp-contribution-profile` | Upsert |
| GET / PUT | `/api/v1/entities/{entity_id}/llp-agreement` | Upsert |
| GET / PUT | `/api/v1/entities/{entity_id}/llp-mca-sync-state` | Upsert; nothing calls MCA |

Reads need tenant membership (`get_tenant_context`); mutations call `require_llp_admin`, which allows `membership_role` in `{owner, admin, superuser}`. The `GET` detail routes return 404 when the row has not been created yet. Schemas are in `backend/app/schemas/llp_master.py`.

Frontend: `#entities/<uuid>/llp-master` renders `frontend/src/pages/entities/LlpMasterPage.tsx`, which is wired to the five `GET` functions in `frontend/src/api/llpMaster.ts` (`getLlpProfile`, `listLlpPartners`, `getLlpContributionProfile`, `getLlpAgreement`, `getLlpMcaSyncState`) and shows read-only cards for identity, partners, contribution, agreement and MCA sync. `#llp-master` (sidebar "LLP → LLP Master", and the "LLPs" stat card on the dashboard) renders `LlpMasterIndexPage.tsx`, which is wired to `listLlpOverview` (the overview endpoint): four stat cards (LLPs, Partners, Total Contribution, MCA Synced), a search box and a table linking each LLP to its master page; its "Add LLP" button navigates to `#entities/new`. The overview endpoint is also consumed by the PR-029 dashboard and annual filing pages. Mock screen: `specs/mockscreens/10-llp/10.3 llp-master.png` (prompt `specs/mockscreens/prompts/10-llp/llp-master.md`).

### 5.3 LLP compliance (PR-029)

Migration `0029_llp_compliance.py` (revises `0028_share_certificates`) creates `llp_compliance_workspaces` (one per tenant + entity + financial year, `uq_llp_compliance_tenant_entity_fy`), `llp_compliance_checklist_items` and `llp_compliance_history`. Router `backend/app/api/v1/llp_compliance.py` exposes `/api/v1/llp-compliance` (list, summary, create, get, patch) plus `/checklist` and `/history` sub-resources. The annual cycle, status values and default checklist are described in [annual-filing.md](annual-filing.md). Frontend: `#llp-compliance` (`LlpComplianceDashboardPage.tsx`, wired, read-only), `#llp-compliance/<uuid>` (`LlpComplianceDetailsPage.tsx`, wired, read-only), `#llp-compliance/annual-filing` (`LlpAnnualFilingPage.tsx`, wired: opens a workspace and toggles checklist items).

### 5.4 Sidebar and routes

`frontend/src/app/navigation.ts` defines the group `LLP` (key `llp`) with entries "LLP Dashboard" `#llp-compliance`, "LLP Annual Filing" `#llp-compliance/annual-filing` and "LLP Master" `#llp-master`. Route resolution is the hash map in `frontend/src/App.tsx` (see [../architecture/frontend-architecture.md](../architecture/frontend-architecture.md)).

### 5.5 Tests (not executed in this review)

`backend/tests/test_llp_master_models.py` (five `*_links_to_entity` model tests), `backend/tests/test_llp_compliance_models.py` (tenant scoping and FK linkage), and the handler-level tests in `backend/tests/test_meetings_registers_llp.py` (`test_llp_overview_counts_active_partners_and_contribution`, `test_llp_overview_skips_lookups_when_there_are_no_llps`, `test_llp_compliance_summaries_include_fy_label_and_checklist_progress`, `test_form_status_changes_are_written_to_llp_compliance_history`), which also assert that every statement is tenant-scoped.

## 6. Gaps

1. **Master-plan scope is only partly built.** The plan lists registered office, partner events, contribution changes, LLP agreement changes and Forms 3 / 4 / 8 / 11 for PR-008 and PR-029. The code holds a profile, a flat partner list, one contribution row, one agreement row and per-year Form 8 / Form 11 status columns. No event, change record or filing exists for Forms 3, 4, 5, 15 or 24.
2. **No LLP-specific rules.** `compliance-rules/llp/` contains only `.gitkeep`; `compliance_rules` and `compliance_rule_applicability` (which has an `entity_type` column) hold no LLP rows and no evaluator reads them. Form 8 / Form 11 due dates, audit applicability and the small-LLP thresholds are not represented anywhere.
3. **No LLP form definitions.** `form-definitions/llp/{FORM-3,FORM-4,FORM-8,FORM-11}/definition.json` are empty `{}`; `mca_form_definitions` has no LLP seed; `backend/scripts/import_forms.py` is a placeholder.
4. **Weak typing.** `entities.entity_type`, `llp_partners.status`, `llp_agreements.form_3_status`, `llp_mca_sync_states.sync_status` and every PR-029 status column are free text validated only by length; `llp_profiles.total_partners` and `designated_partners` are strings that can disagree with the partner rows.
5. **No history, actor or audit trail in PR-008.** The four `PUT` upserts overwrite the single row; no `*_history` table and no `created_by` / `updated_by` columns exist. PR-029 writes history for creation and three status fields only, without an actor.
6. **Mostly read-only UI.** `LlpMasterIndexPage`, `LlpMasterPage` and the PR-029 dashboard and details pages are read-only; the only LLP mutations in the UI are "Open FY Workspace" and the checklist Done / Reopen toggle on `LlpAnnualFilingPage` (`createLlpCompliance`, `updateLlpChecklistItem` in `frontend/src/api/llpCompliance.ts`). `frontend/src/api/llpMaster.ts` has no mutation function, so the mock-screen actions "Add Partner", "Edit LLP" and "Sync MCA Data" have no UI, and "Mark Filed" / Form 8 status changes cannot be made from the UI (the "Prepare Form 8 / Form 11" button only navigates to `#mca/forms`).
7. **KYC and DSC are not linked to partners.** `dir3_kyc_status` lives on `director_kmp_compliance_status` (PR-009) and DSCs on `dsc_certificates` (PR-023, free-text `holder_type` and `holder_reference_*`); nothing ties either to an `llp_partners` row.

## Related

- Sibling documents: [partners.md](partners.md), [contribution.md](contribution.md), [annual-filing.md](annual-filing.md), [forms.md](forms.md)
- Domain context: [../mca/mca-overview.md](../mca/mca-overview.md), [../mca/mca-v3.md](../mca/mca-v3.md), [../mca/forms.md](../mca/forms.md), [../mca/srn.md](../mca/srn.md), [../mca/director-master.md](../mca/director-master.md), [../roc/annual-filing.md](../roc/annual-filing.md)
- Architecture: [../architecture/compliance-engine.md](../architecture/compliance-engine.md), [../architecture/form-engine.md](../architecture/form-engine.md), [../database/entity-model.md](../database/entity-model.md)
- Specs: [PR-006-entity-master](../../specs/PR-006-entity-master/README.md), [PR-008-llp-master](../../specs/PR-008-llp-master/README.md), [PR-012-financial-year](../../specs/PR-012-financial-year/README.md), [PR-014-compliance-engine](../../specs/PR-014-compliance-engine/README.md), [PR-017-mca-form-engine](../../specs/PR-017-mca-form-engine/README.md), [PR-029-llp-compliance](../../specs/PR-029-llp-compliance/README.md), [PR-033-mca-integration](../../specs/PR-033-mca-integration/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
