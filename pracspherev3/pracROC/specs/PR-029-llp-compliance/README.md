# PR-029-llp-compliance — README.md

## Overview

PR-029 adds an LLP compliance workspace to PracROC: one tenant-scoped record per LLP entity and financial year
that tracks the state of the two annual LLP filings (Form 8 — Statement of Account and Solvency; Form 11 — Annual
Return), the state of partner, contribution and LLP-agreement compliance, a readiness indicator, a checklist and an
activity history.

The batch delivered three tables, a router with ten routes (nine from the generator plus a later summary route),
three wired screens (an LLP dashboard, an LLP annual-filing tracker that can open a workspace and tick checklist
items, and a read-only workspace details screen), and model-level plus handler-level tests. It does not implement
the master plan's partner events, contribution changes, LLP agreement changes, Form 3 or Form 4; it does not
compute due dates or readiness; and it does not prepare, validate, review or file any form (the "Prepare Form 8 /
Form 11" button only navigates to the generic form library).

> Statutory references in this folder are for orientation. Due dates, fees, thresholds and form versions change;
> the authoritative values must be held in versioned compliance rules and form definitions and verified against
> current MCA notifications.

---

## Specification ID

`PR-029` — LLP Compliance (module code used in requirement IDs: `LLPC`).

---

## Status

| Area | Status | Evidence path |
|---|---|---|
| Database tables (3) | Built | `backend/migrations/versions/0029_llp_compliance.py` |
| SQLAlchemy models | Built | `backend/app/models/llp_compliance_workspace.py`, `llp_compliance_checklist_item.py`, `llp_compliance_history.py` |
| Pydantic schemas | Built | `backend/app/schemas/llp_compliance.py` |
| API router (10 routes) | Built | `backend/app/api/v1/llp_compliance.py`, registered in `backend/app/api/router.py` |
| LLP entity / financial-year validation | Built | `validate_entity_and_fy()` |
| Default checklist and history events | Built | `create_llp_compliance()`, `update_llp_compliance()` |
| Rule-derived due dates, checklist template and readiness | Planned | No rule engine (`backend/app/compliance/*` are placeholders); values are caller-supplied |
| Partner / contribution / agreement events, Form 3, Form 4 | Planned | Only three status strings exist; no table, route or screen |
| Form 8 / Form 11 preparation, validation, review, filing | Planned | `form-definitions/llp/FORM-*/definition.json` are empty `{}`; no link to PR-017 / PR-018 / PR-016 / PR-021 / PR-022 |
| Actor-attributed audit | Planned | History has no actor column; `backend/app/audit/*` are placeholders |
| LLP Compliance Dashboard (`#llp-compliance`) | Partial | `frontend/src/pages/llp-compliance/LlpComplianceDashboardPage.tsx` (wired via `useTenantQuery`; filters, stat cards, donut chart, deadlines; read-only) |
| LLP Annual Filing (`#llp-compliance/annual-filing`) | Partial | `frontend/src/pages/llp-compliance/LlpAnnualFilingPage.tsx` (wired; opens a workspace, toggles checklist items; no status changes, validation or filing) |
| LLP Compliance Details (`#llp-compliance/<id>`) | Partial | `frontend/src/pages/llp-compliance/LlpComplianceDetailsPage.tsx` (wired, read-only, `useEffect` fetch, raw UUIDs) |
| Frontend API client | Partial | `frontend/src/api/llpCompliance.ts` (four `GET` functions, `listLlpComplianceSummaries`, `createLlpCompliance`, `updateLlpChecklistItem`; no workspace `PATCH`, checklist `POST` or history `POST`) |
| Tests | Partial | `backend/tests/test_llp_compliance_models.py` (3 model tests), `backend/tests/test_meetings_registers_llp.py` (2 handler tests for this module); no API, isolation or frontend tests |

---

## Scope

- LLP compliance workspace with entity / financial-year linkage (unique per tenant, entity and financial year).
- Form 8 tracking: `form8_status`, `form8_due_date`.
- Form 11 tracking: `form11_status`, `form11_due_date`.
- Partner, contribution and agreement compliance status fields (the "foundation" for Form 4 / Form 3 work).
- Overall `workspace_status` and `readiness_status`.
- Checklist with eight default items; manual items.
- Activity history: creation, workspace-status and Form 8 / Form 11 status changes; manual events.
- Tenant-scoped APIs under `/api/v1/llp-compliance`.
- LLP Compliance Dashboard and Details screens; LLP Annual Filing route.
- Migration `0029_llp_compliance` and tests.

The master plan (`PracROC Project Structure and Implementation Batches.md`, section "PR-029 — LLP Compliance")
lists: partner events, contribution, LLP agreement, Form 3, Form 4, Form 8, Form 11, LLP annual compliance. Only
the Form 8 / Form 11 status-tracking part is built; see Known Gaps.

---

## Out of Scope

- LLP master data (profile, partners, contribution profile, agreement metadata, MCA sync state) —
  [PR-008-llp-master](../PR-008-llp-master/README.md).
- Financial years — [PR-012-financial-year](../PR-012-financial-year/README.md).
- Compliance rules and calendar — [PR-014-compliance-engine](../PR-014-compliance-engine/README.md),
  [PR-015-compliance-calendar-reminders](../PR-015-compliance-calendar-reminders/README.md).
- Form definitions, validation, workflow — [PR-017-mca-form-engine](../PR-017-mca-form-engine/README.md),
  [PR-018-validation-engine](../PR-018-validation-engine/README.md), [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md).
- Company annual filing (AOC-4 / MGT-7) — [PR-019-annual-filing](../PR-019-annual-filing/README.md).
- Filing register, SRN / challan / acknowledgement — [PR-021-filing-register](../PR-021-filing-register/README.md),
  [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md).
- Designated-partner DSCs — [PR-023-dsc](../PR-023-dsc/README.md).
- MCA connectivity — [PR-033-mca-integration](../PR-033-mca-integration/README.md).

---

## Dependencies

**Upstream (PR-029 builds on):**

| PR | What PR-029 uses |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | FastAPI app, error body, `Base` / `TimestampMixin`, hash router and shell |
| [PR-002-authentication](../PR-002-authentication/README.md) | Bearer JWT via `get_current_user` |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `X-Tenant-ID`, `TenantContext`, `tenants` table |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities` table and `Entity.entity_type == "LLP"` check |
| [PR-008-llp-master](../PR-008-llp-master/README.md) | Backend: no code link. Frontend: dashboard and annual-filing pages call `listLlpOverview` (`GET /api/v1/llp-master/overview`) for LLP names, LLPIN and partner-change counts |
| [PR-012-financial-year](../PR-012-financial-year/README.md) | `entity_financial_years` table; `fy_label` in the summary route; `listAllFinancialYears` in the create-workspace form |
| [PR-021-filing-register](../PR-021-filing-register/README.md) | Frontend only: the dashboard's "Recent Filings" card calls `listFilingRegister` |
| [PR-028-share-certificates](../PR-028-share-certificates/README.md) | Migration chain only: `0029_llp_compliance` revises `0028_share_certificates` |

**Downstream (rely on PR-029):**

| PR | Relationship as built |
|---|---|
| [PR-030-xbrl](../PR-030-xbrl/README.md) | Migration `0030_xbrl` revises `0029_llp_compliance`; no code link |
| [PR-039-mis-reports](../PR-039-mis-reports/README.md) | Intended consumer of LLP compliance status for MIS; no code link found |
| [PR-057-performance-query-hardening](../PR-057-performance-query-hardening/README.md), [PR-058-frontend-ux-accessibility](../PR-058-frontend-ux-accessibility/README.md) | Audit findings against this module (unbounded lists; raw identifiers, missing error state on the details page) |

---

## As-Built Implementation Map

| Layer | Path | Notes |
|---|---|---|
| Models | `backend/app/models/llp_compliance_workspace.py` | `LlpComplianceWorkspace` → `llp_compliance_workspaces` |
| | `backend/app/models/llp_compliance_checklist_item.py` | `LlpComplianceChecklistItem` → `llp_compliance_checklist_items` |
| | `backend/app/models/llp_compliance_history.py` | `LlpComplianceHistory` → `llp_compliance_history` |
| | `backend/app/models/__init__.py` | Imports the three classes (not listed in `__all__`) |
| | `backend/app/models/llp.py` | Legacy scaffold placeholder; not used |
| Migration | `backend/migrations/versions/0029_llp_compliance.py` | Revision `0029_llp_compliance`, revises `0028_share_certificates` |
| Schemas | `backend/app/schemas/llp_compliance.py` | Nine classes incl. `LlpComplianceWorkspaceSummaryRead` |
| Router | `backend/app/api/v1/llp_compliance.py` | `router = APIRouter(tags=["llp-compliance"])`, 10 routes, 3 helpers |
| Router registration | `backend/app/api/router.py` | `include_router(llp_compliance_router, prefix=settings.api_prefix)` |
| Unregistered scaffold | `backend/app/api/v1/llps.py` | Placeholder; not registered |
| Service package | `backend/app/services/llps/` | Placeholder (`__init__.py`, `.gitkeep`) |
| Frontend pages | `frontend/src/pages/llp-compliance/LlpComplianceDashboardPage.tsx` | Wired, read-only; exports `llpProgress`, `llpDeadlines` |
| | `frontend/src/pages/llp-compliance/LlpAnnualFilingPage.tsx` | Wired; create workspace, toggle checklist items |
| | `frontend/src/pages/llp-compliance/LlpComplianceDetailsPage.tsx` | Wired, read-only |
| Frontend API client | `frontend/src/api/llpCompliance.ts` | Types, four `GET` functions, `listLlpComplianceSummaries`, `createLlpCompliance`, `updateLlpChecklistItem` |
| Routes | `frontend/src/App.tsx` | `#llp-compliance`, `#llp-compliance/annual-filing` (static); `#llp-compliance/<id>` (pattern) |
| Sidebar | `frontend/src/app/navigation.ts` | Group `LLP` → LLP Dashboard, LLP Annual Filing, LLP Master |
| Entry point | `frontend/src/pages/dashboard/DashboardPage.tsx` | "New Filing" dropdown item "LLP Filing" → `#llp-compliance` |
| Form definitions | `form-definitions/llp/FORM-3`, `FORM-4`, `FORM-8`, `FORM-11` | `definition.json` files are empty `{}` placeholders |
| Tests | `backend/tests/test_llp_compliance_models.py` | Three model-construction tests |
| | `backend/tests/test_meetings_registers_llp.py` | `test_llp_compliance_summaries_include_fy_label_and_checklist_progress`, `test_form_status_changes_are_written_to_llp_compliance_history` |
| Generator | `scripts/P029.ps1` | Record of the files the batch originally wrote; do not run |

Not written by `scripts/P029.ps1` and added later: the `summary` route and `LlpComplianceWorkspaceSummaryRead`,
the `FORM8_STATUS_CHANGED` / `FORM11_STATUS_CHANGED` events, `LlpAnnualFilingPage.tsx`, the rewrite of
`LlpComplianceDashboardPage.tsx`, the summary / create / checklist-update functions in `llpCompliance.ts`, the
route-table entries in `App.tsx`, the sidebar group and `test_meetings_registers_llp.py`. The working tree is authoritative; this module was being edited on the review
date, so re-read the source before relying on counts.

---

## Known Gaps

1. **Master-plan scope not built.** Partner events, contribution changes, LLP agreement changes, Form 3 and Form 4
   exist only as three free-text status columns. No table, route or screen records an event or its filing.
2. **Nothing is computed.** Form 8 / Form 11 due dates, readiness and the checklist template are typed in by an
   admin or hard-coded in the router; no compliance rule (PR-014) supplies them and no rule reference is stored.
3. **No filing chain.** The workspace is not linked to form submissions, validation results, review tasks,
   filings, SRN / challan / acknowledgement records or documents; `related_reference_*` fields are free text.
4. **Statuses are uncontrolled.** Any string up to 40 characters is accepted and upper-cased; there is no
   lifecycle, so `FILED` can be set directly, and an explicit `null` on `PATCH` reaches a `NOT NULL` column
   unhandled.
5. **Audit is partial and anonymous.** History records creation and three status changes without an actor;
   readiness, partner / contribution / agreement status, due-date, note and checklist changes are not recorded;
   admins can post arbitrary history events; there is no central audit record.
6. **Authorization is role-coarse, no maker-checker.** Mutations use the local `require_admin`
   (`owner` / `admin` / `superuser`); no permission code is seeded or checked; one user can do everything.
7. **Frontend is partial.** The annual-filing page can open a workspace and toggle checklist items, but no screen
   changes workspace, Form 8 / Form 11 or partner / contribution / agreement statuses, edits due dates, validates,
   sends for review or marks a form filed. The details page is read-only, fetches with `useEffect` without error
   handling and prints raw `entity_id` / `financial_year_id`. Mock 10.2 items still missing: Owner filter,
   designated-partner KYC/DSC issues, and the "Prepare Form 8", "Prepare Form 11" and "Add Partner Event" actions.
   No action is permission-aware.
8. **Unbounded lists.** No pagination on the four list routes (PR-057 `UNBOUNDED_QUERY` / `PAGINATION`).
9. **Cascade deletes.** Deleting an entity or financial year deletes the compliance workspace and its history.
10. **Schema drift.** Checklist index names in the migration differ from those the model naming convention would
    generate; checklist `code` is not unique per workspace; no actor columns; no status constraints.
11. **Tests are thin.** Three in-memory model tests and two handler tests with a fake session; no HTTP, tenant
    isolation (beyond the summary route), authorization, migration or frontend tests.

---

## Mock Screens

| Screen | Image | Prompt |
|---|---|---|
| LLP Dashboard | [`10.2 llp-dashboard.png`](../mockscreens/10-llp/10.2%20llp-dashboard.png) | [`llp-dashboard.md`](../mockscreens/prompts/10-llp/llp-dashboard.md) |
| LLP Annual Filing | [`10.1 llp-annual-filing.png`](../mockscreens/10-llp/10.1%20llp-annual-filing.png) | [`llp-annual-filing.md`](../mockscreens/prompts/10-llp/llp-annual-filing.md) |
| LLP Master (context, PR-008) | [`10.3 llp-master.png`](../mockscreens/10-llp/10.3%20llp-master.png) | [`llp-master.md`](../mockscreens/prompts/10-llp/llp-master.md) |

The mapping between the mocks and the pages as built is in [FRONTEND.md](FRONTEND.md) section 8.

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Specification: statutory orientation, domain model, flow, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | `REQ-LLPC-*` requirements with Built / Partial / Planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands, evidence, sign-off table |
| [API.md](API.md) | The ten routes, schemas, status codes, error body, examples, planned endpoints |
| [DATABASE.md](DATABASE.md) | Three tables: columns, keys, indexes, status values, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, sidebar, screens, API calls, mock mapping, design-system usage |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, history, target service layer |
| [SECURITY.md](SECURITY.md) | Authentication, tenant isolation, authorization matrix, audit, threats |
| [TESTING.md](TESTING.md) | Test inventory, gaps, required tests, commands, smoke script |
| [MIGRATION.md](MIGRATION.md) | Revision `0029_llp_compliance`: objects created, downgrade, safety |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist from static review |

---

## Related Documentation

- LLP domain: [docs/llp/overview.md](../../docs/llp/overview.md), [docs/llp/annual-filing.md](../../docs/llp/annual-filing.md),
  [docs/llp/forms.md](../../docs/llp/forms.md), [docs/llp/partners.md](../../docs/llp/partners.md),
  [docs/llp/contribution.md](../../docs/llp/contribution.md)
- Architecture: [docs/architecture/compliance-engine.md](../../docs/architecture/compliance-engine.md),
  [docs/architecture/form-engine.md](../../docs/architecture/form-engine.md),
  [docs/architecture/workflow-engine.md](../../docs/architecture/workflow-engine.md),
  [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md),
  [docs/architecture/frontend-architecture.md](../../docs/architecture/frontend-architecture.md)
- Data: [docs/database/compliance-model.md](../../docs/database/compliance-model.md),
  [docs/database/tenancy.md](../../docs/database/tenancy.md), [docs/database/migrations.md](../../docs/database/migrations.md)
- API conventions: [docs/api/errors.md](../../docs/api/errors.md), [docs/api/pagination.md](../../docs/api/pagination.md)
- Security: [docs/security/authorization.md](../../docs/security/authorization.md),
  [docs/security/audit-logging.md](../../docs/security/audit-logging.md), root [SECURITY.md](../../SECURITY.md)
- Design system: root [DESIGN.md](../../DESIGN.md)
- Audit reports that mention this module (regenerated by the team; read the current copy before quoting):
  `docs/audits/pr056-security-auth-hardening.md`, `docs/audits/pr057-performance-query-hardening.md`,
  `docs/audits/pr058-frontend-ux-accessibility.md`
