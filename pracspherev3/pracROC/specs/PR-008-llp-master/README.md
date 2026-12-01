# PR-008-llp-master — README.md

## Overview

PR-008 adds LLP-specific master data on top of the generic entity layer created by PR-006.
An entity whose `entity_type` is `LLP` gains five tenant-scoped records: an LLP profile (LLPIN, ROC,
business activity, summary figures), a list of partners with a designated-partner flag, a contribution
profile, LLP agreement metadata (including the Form 3 status and SRN) and an MCA synchronisation state.

The batch delivered the tables, a CRUD-style router (ten entity-scoped routes; a later change added an eleventh,
tenant-wide `GET /api/v1/llp-master/overview`, now shown by the `#llp-master` index screen), a read-only LLP Master screen for one entity and five model-level
tests (two handler-level tests of the overview route live in `backend/tests/test_meetings_registers_llp.py`). It prepares the data that later LLP annual filing (Form 8 / Form 11)
and partner-event filing (Form 3 / Form 4) batches need. It does not yet provide partner editing or
cessation, change history, audit recording, any real MCA synchronisation, or a UI for entering data.

> Statutory references in this folder are for orientation. Due dates, fees, thresholds and form versions
> change; the authoritative values must be held in versioned compliance rules and form definitions and
> verified against current MCA notifications.

---

## Specification ID

`PR-008` — LLP Master (module code used in requirement IDs: `LLPM`).

---

## Status

| Area | Status | Evidence path |
|---|---|---|
| Database tables (5) | Built | `backend/migrations/versions/0008_llp_master.py` |
| SQLAlchemy models | Built | `backend/app/models/llp_profile.py`, `llp_partner.py`, `llp_contribution_profile.py`, `llp_agreement.py`, `llp_mca_sync_state.py` |
| Pydantic schemas | Built | `backend/app/schemas/llp_master.py` |
| API router (11 routes: 10 entity-scoped + `GET /llp-master/overview`) | Built | `backend/app/api/v1/llp_master.py`, registered in `backend/app/api/router.py` |
| Tenant-wide LLP overview (counts, contribution, sync status) | Built | `list_llp_overview()` in `backend/app/api/v1/llp_master.py`; called through `listLlpOverview()` by `LlpMasterIndexPage` and the PR-029 LLP pages |
| LLP entity-type guard | Built | `get_llp_entity()` in `backend/app/api/v1/llp_master.py` |
| Partner update / cessation / delete | Planned | No `PATCH` or `DELETE` route exists |
| Change history and audit trail | Planned | No `*_history` table, no actor columns; `backend/app/audit/*` are placeholders |
| MCA synchronisation | Planned | `llp_mca_sync_states` is a manually writable record; `backend/app/integrations/**` are placeholders |
| Entity-scoped LLP Master screen | Partial | `frontend/src/pages/entities/LlpMasterPage.tsx` (legacy: `Page` frame only, `useEffect` fetching, read-only, errors shown as empty) |
| LLP Master index screen (`#llp-master`) | Built | `frontend/src/pages/entities/LlpMasterIndexPage.tsx` (`useTenantQuery` + shared primitives; stat cards and searchable LLP table from `listLlpOverview()`; read-only) |
| Frontend API client | Partial | `frontend/src/api/llpMaster.ts` (six `GET` functions incl. `listLlpOverview`, no writes) |
| Tests | Partial | `backend/tests/test_llp_master_models.py` (5 model tests); `backend/tests/test_meetings_registers_llp.py` (2 overview handler tests with a fake session); no HTTP, entity-route, tenancy-isolation or frontend tests |

---

## Scope

- LLP profile: `llp_name`, `llpin`, `roc_jurisdiction`, `business_activity`, partner counts, contribution text, `status_detail`.
- LLP partners, with `is_designated_partner`, DIN / DPIN, PAN, contact details, appointment and cessation dates,
  contribution amount, profit-share percentage and status.
- Contribution profile: total obligation, contribution received, monetary and non-monetary split.
- LLP agreement metadata: agreement / effective / last-amended dates, Form 3 status and SRN, document reference, summary.
- LLP MCA sync state: status, last synced time, source, error, external reference, raw snapshot.
- Tenant-scoped APIs under `/api/v1/entities/{entity_id}/llp-*`.
- LLP Master UI for one entity.
- Migration `0008_llp_master` and tests.

The master plan (`PracROC Project Structure and Implementation Batches.md`, section "PR-008 — LLP Master") lists:
LLPIN, LLP details, registered office, partners, contribution, business details. Registered office is held by the
generic entity address table from PR-006 (`entity_addresses`), not by a PR-008 table.

---

## Out of Scope

- Generic entity fields (legal name, PAN, GSTIN, addresses, registrations) — owned by [PR-006-entity-master](../PR-006-entity-master/README.md).
- Company-specific master data — [PR-007-company-master](../PR-007-company-master/README.md).
- Director / KMP person master and DIN KYC — [PR-009-directors-kmp](../PR-009-directors-kmp/README.md).
- LLP compliance workspaces, Form 8 / Form 11 preparation — [PR-029-llp-compliance](../PR-029-llp-compliance/README.md).
- Form definitions and form filling for Form 3 / Form 4 / FiLLiP — [PR-017-mca-form-engine](../PR-017-mca-form-engine/README.md), [PR-020-event-filing](../PR-020-event-filing/README.md).
- MCA portal connectivity — [PR-033-mca-integration](../PR-033-mca-integration/README.md).
- Storage of the LLP agreement document itself — [PR-013-documents](../PR-013-documents/README.md).

---

## Dependencies

**Upstream (PR-008 builds on):**

| PR | What PR-008 uses |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | FastAPI app, error body, `Base` / `TimestampMixin`, frontend shell |
| [PR-002-authentication](../PR-002-authentication/README.md) | Bearer JWT via `get_current_user` |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `X-Tenant-ID`, `TenantContext`, `tenants` table |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities` table, `Entity.entity_type`, `getEntity()` client call |
| [PR-007-company-master](../PR-007-company-master/README.md) | Migration chain only: `0008_llp_master` revises `0007_company_master` |

**Downstream (rely on PR-008):**

| PR | Relationship as built |
|---|---|
| [PR-009-directors-kmp](../PR-009-directors-kmp/README.md) | Migration `0009_directors_kmp` revises `0008_llp_master`. No foreign key links partners to the director / person master. |
| [PR-029-llp-compliance](../PR-029-llp-compliance/README.md) | Intended consumer of partner and contribution data. As built, `backend/app/api/v1/llp_compliance.py` does not read any PR-008 table. |
| [PR-033-mca-integration](../PR-033-mca-integration/README.md) | Intended writer of `llp_mca_sync_states`. As built, `backend/app/api/v1/mca_integration.py` does not reference it. |
| [PR-020-event-filing](../PR-020-event-filing/README.md), [PR-026-statutory-registers](../PR-026-statutory-registers/README.md) | Partner changes and the partner register are expected to draw on `llp_partners`; no code link exists yet. |

---

## As-Built Implementation Map

| Layer | Path | Notes |
|---|---|---|
| Models | `backend/app/models/llp_profile.py` | `LlpProfile` → `llp_profiles` |
| | `backend/app/models/llp_partner.py` | `LlpPartner` → `llp_partners` |
| | `backend/app/models/llp_contribution_profile.py` | `LlpContributionProfile` → `llp_contribution_profiles` |
| | `backend/app/models/llp_agreement.py` | `LlpAgreement` → `llp_agreements` |
| | `backend/app/models/llp_mca_sync_state.py` | `LlpMcaSyncState` → `llp_mca_sync_states` |
| | `backend/app/models/__init__.py` | Exports the five classes |
| | `backend/app/models/llp.py` | Legacy scaffold placeholder (comment only); not used |
| Migration | `backend/migrations/versions/0008_llp_master.py` | Revision `0008_llp_master`, revises `0007_company_master` |
| Schemas | `backend/app/schemas/llp_master.py` | Five `*Upsert` / `*Create` and five `*Read` classes, plus `LlpOverviewRead` |
| Router | `backend/app/api/v1/llp_master.py` | `router = APIRouter(tags=["llp-master"])`, 11 routes (overview first) |
| Router registration | `backend/app/api/router.py` | `include_router(llp_master_router, prefix=settings.api_prefix)` |
| Unregistered scaffold | `backend/app/api/v1/llps.py` | Placeholder (comment only); not registered |
| Frontend page (entity) | `frontend/src/pages/entities/LlpMasterPage.tsx` | Legacy page on the `Page` frame; `useEffect` fetching, read-only |
| Frontend page (index) | `frontend/src/pages/entities/LlpMasterIndexPage.tsx` | Rebuilt on `useTenantQuery` and the `ui` primitives; lists the tenant's LLPs from `listLlpOverview()` |
| Frontend API client | `frontend/src/api/llpMaster.ts` | Types plus six `GET` functions (`listLlpOverview` is used by the index and by PR-029 pages) |
| Routes | `frontend/src/App.tsx` | `#llp-master` (static), `#entities/<id>/llp-master` (pattern) |
| Sidebar | `frontend/src/app/navigation.ts` | Group `LLP` → child `LLP Master` → `#llp-master` |
| Entry points | `frontend/src/pages/entities/EntityDetailsPage.tsx`, `EntitiesPage.tsx`, `LlpMasterIndexPage.tsx`, `frontend/src/pages/dashboard/DashboardPage.tsx` | "Master Data" section link and the "Edit" link on the "LLP Information" card point to `#entities/<id>/llp-master` when `entity_type === 'LLP'` (otherwise `…/company-master`); the entity list row menu and each index row open the same route; dashboard "LLPs" card navigates to `#llp-master` |
| Tests | `backend/tests/test_llp_master_models.py` | Five model-construction tests |
| | `backend/tests/test_meetings_registers_llp.py` | `test_llp_overview_counts_active_partners_and_contribution`, `test_llp_overview_skips_lookups_when_there_are_no_llps` |
| Generator | `scripts/P008.ps1` | Record of the files the batch originally wrote; do not run |

`LlpMasterIndexPage.tsx`, the `#llp-master` static route and the sidebar child are not written by
`scripts/P008.ps1`; the generator wrote only the entity-scoped page and its pattern route. Likewise the
`GET /llp-master/overview` route, `LlpOverviewRead`, `listLlpOverview()` and the two overview tests were added after
the generator ran. The working tree is authoritative.

---

## Known Gaps

1. **No partner maintenance.** Partners can only be created (`POST`). There is no route to edit a partner,
   record cessation, change designated-partner status or remove a row entered in error.
2. **No history or audit.** None of the five tables has a history table or actor columns (`created_by`,
   `updated_by`). `PUT` handlers overwrite the single row in place, so earlier values of the LLP profile,
   contribution and agreement are lost. No audit record is written for any mutation.
3. **MCA sync is a data field, not an integration.** `llp_mca_sync_states` can be written by any tenant
   owner / admin through `PUT`; nothing calls MCA, and `raw_snapshot_json`, `last_source` and
   `external_reference` are client-supplied free text with no provenance or human-review step.
4. **No statutory validation.** LLPIN format, DIN / PAN format, the minimum number of partners and designated
   partners, cessation-after-appointment and the sum of `profit_share_percent` are not checked. Status columns
   (`status`, `sync_status`, `form_3_status`) are free text.
5. **Summary figures are free text.** `llp_profiles.total_partners`, `designated_partners` and
   `total_contribution_text` are `String` columns typed by the user, independent of `llp_partners` and
   `llp_contribution_profiles`; `llp_profiles.llpin` duplicates `entities.llpin` with no consistency check.
6. **Frontend is read-only and the entity page is legacy.** `LlpMasterPage` has no Edit LLP,
   Add Partner, Sync MCA Data or Prepare Annual Filing action; `frontend/src/api/llpMaster.ts` has no write
   functions. The page still fetches in `useEffect`, prints raw API strings and shows every LLP request failure as
   "not populated yet". The `#llp-master` index is built (read-only list).
7. **Authorization is role-coarse.** Mutations use the local `require_llp_admin` check
   (`owner` / `admin` / `superuser`); neither `require_permission` (PR-004) nor `require_permission_code` (PR-047) is used,
   and there is no permission-aware UI.
8. **Test coverage is thin.** Apart from two direct calls of `list_llp_overview` with a fake session (which also
   assert each of its five queries is tenant-scoped), no test exercises a route over HTTP, the ten entity-scoped
   handlers, the LLP entity-type guard, cross-tenant access or the page.
9. **`PUT` is full-replace.** Handlers apply `payload.model_dump()` without `exclude_unset`, so a field omitted
   from the request body is reset to `null` (or to `NOT_SYNCED` for `sync_status`).
10. **Unbounded lists.** `GET …/llp-partners` and `GET /llp-master/overview` have no pagination or filter
    (the PR-057 performance audit report lists this module under `UNBOUNDED_QUERY` and `PAGINATION`).
11. **Index is list-only.** The `#llp-master` index shows `GET /llp-master/overview` but has only a search box,
    no row actions, and its "Add LLP" button opens `#entities/new` with entity type `COMPANY` preselected.

---

## Mock Screens

| Screen | Image | Prompt |
|---|---|---|
| LLP Master | [`10.3 llp-master.png`](../mockscreens/10-llp/10.3%20llp-master.png) | [`llp-master.md`](../mockscreens/prompts/10-llp/llp-master.md) |
| LLP Dashboard (context, PR-029) | [`10.2 llp-dashboard.png`](../mockscreens/10-llp/10.2%20llp-dashboard.png) | [`llp-dashboard.md`](../mockscreens/prompts/10-llp/llp-dashboard.md) |
| LLP Annual Filing (context, PR-029) | [`10.1 llp-annual-filing.png`](../mockscreens/10-llp/10.1%20llp-annual-filing.png) | [`llp-annual-filing.md`](../mockscreens/prompts/10-llp/llp-annual-filing.md) |
| Entity Overview (entry point, PR-006) | [`3.3 entity-overview.png`](../mockscreens/03-entities/3.3%20entity-overview.png) | [`entity-overview.md`](../mockscreens/prompts/03-entities/entity-overview.md) |

The mapping between mock 10.3 and the page as built is in [FRONTEND.md](FRONTEND.md).

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Specification: domain model, flow, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | `REQ-LLPM-*` requirements with Built / Partial / Planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands, sign-off table |
| [API.md](API.md) | The eleven routes, schemas, status codes, examples, planned endpoints |
| [DATABASE.md](DATABASE.md) | Five tables: columns, keys, indexes, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, screens, API calls, mock-screen mapping |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, target service layer |
| [SECURITY.md](SECURITY.md) | Authentication, tenant isolation, authorization matrix, PII, threats |
| [TESTING.md](TESTING.md) | Test inventory, gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | Revision `0008_llp_master`: objects created, downgrade, safety |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist from static review |
| [BATCH_STATUS.md](BATCH_STATUS.md) | Original generator note with manual validation steps (kept as written) |

---

## Related Documentation

- LLP domain: [docs/llp/overview.md](../../docs/llp/overview.md), [docs/llp/partners.md](../../docs/llp/partners.md),
  [docs/llp/contribution.md](../../docs/llp/contribution.md), [docs/llp/forms.md](../../docs/llp/forms.md)
- Data model: [docs/database/entity-model.md](../../docs/database/entity-model.md), [docs/database/tenancy.md](../../docs/database/tenancy.md)
- Architecture: [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md),
  [docs/architecture/integration-layer.md](../../docs/architecture/integration-layer.md)
- API conventions: [docs/api/errors.md](../../docs/api/errors.md), [docs/api/pagination.md](../../docs/api/pagination.md)
- Security: [docs/security/authorization.md](../../docs/security/authorization.md),
  [docs/security/audit-logging.md](../../docs/security/audit-logging.md), root [SECURITY.md](../../SECURITY.md)
- Design system: root [DESIGN.md](../../DESIGN.md)
- Audit reports that mention this module (regenerated by the team; read the current copy before quoting):
  `docs/audits/pr056-security-auth-hardening.md`, `docs/audits/pr057-performance-query-hardening.md`,
  `docs/audits/pr058-frontend-ux-accessibility.md`
