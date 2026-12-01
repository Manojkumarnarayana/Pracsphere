# PR-023-dsc — CHECKLIST.md

## 1. Purpose

Implementation checklist for PR-023 (DSC management). A box is ticked only where the item was verified by opening
the source file in the working tree (existence or static content). Runtime items — migrations, tests, type checks,
builds, manual smoke, acceptance — are left open because nothing was executed.

---

## 2. Specification and Documentation

- [x] Twelve spec documents present in `specs/PR-023-dsc/` with the standard title line.
- [x] Module code `DSC` used for all requirement IDs.
- [x] Mock screens 7.1–7.3 and their prompts mapped in `FRONTEND.md` and `README.md`.
- [x] Secrets rule (no private key, PIN, password) stated in `SPEC.md`, `SECURITY.md`, `DATABASE.md` and `API.md`.
- [ ] User-facing help text on the secrets rule (the Add DSC form carries none).
- [ ] `docs/` references to DSC updated by the documentation owners of those files.

---

## 3. Database and Migrations

- [x] `backend/app/models/dsc_certificate.py` — `DscCertificate`, table `dsc_certificates`, indexed `tenant_id`, `custodian_name`, `storage_location`.
- [x] `backend/app/models/dsc_entity_link.py` — `DscEntityLink`, table `dsc_entity_links`, FKs to tenants, certificates, entities (`CASCADE`).
- [x] `backend/app/models/dsc_history.py` — `DscHistory`, table `dsc_history`.
- [x] `backend/app/models/dsc_usage_log.py` — `DscUsageLog`, table `dsc_usage_logs`, FKs to entities, `filing_register`, users (`SET NULL`).
- [x] All four models imported in `backend/app/models/__init__.py`.
- [x] `backend/migrations/versions/0023_dsc.py` — revision `0023_dsc`, `down_revision = "0022_srn_challan_ack"`, three tables, seven indexes, downgrade drops the tables.
- [x] `backend/migrations/versions/0052_mca_filing_dsc_ext.py` — revision `0052_mca_filing_dsc_ext`, `down_revision = "0051_release_acceptance"`, `dsc_usage_logs` with five indexes, two added columns, matching downgrade.
- [x] `backend/migrations/versions/0053_mockscreen_merge.py` — empty merge revision over the nine `0052_*` revisions, including `0052_mca_filing_dsc_ext`.
- [x] No column in any DSC table holds a private key, certificate file, PIN or password.
- [ ] Unique constraint on (`tenant_id`, `certificate_serial_number`).
- [ ] Unique constraint on active (`dsc_id`, `entity_id`, `signatory_role`).
- [ ] Actor column on `dsc_history`.
- [ ] Check constraint `valid_from <= valid_to`.
- [ ] Composite index (`tenant_id`, `valid_to`).
- [ ] Model / migration index name aligned for `certificate_serial_number`.
- [ ] Single Alembic head confirmed (`alembic heads`).
- [ ] `alembic upgrade head` applied on an empty database.
- [ ] `alembic downgrade -1` and re-upgrade verified in a test environment.

---

## 4. Backend

- [x] `backend/app/schemas/dsc.py` — nine schemas; no secret field; length limits present.
- [x] `backend/app/api/v1/dsc.py` — eleven routes; `require_admin`; `get_dsc_or_404`; tenant filter on every query.
- [x] Router registered in `backend/app/api/router.py` under `settings.api_prefix`.
- [x] Code fields upper-cased on write (`holder_type`, `certificate_type`, `certificate_class`, `status`, `renewal_status`, `event_type`, `form_code`, `result`).
- [x] Cross-tenant `entity_id` and `filing_id` rejected with `400`.
- [x] History rows written for creation, status change, renewal change and usage.
- [x] `used_by_user_id` taken from the authenticated session.
- [x] `/dsc/entity-links` and `/dsc/usage` declared before `/dsc/{dsc_id}`.
- [ ] Vocabulary validation for status-like fields.
- [ ] `422` for explicit `null` on `status` / `renewal_status` in `PATCH`.
- [ ] `409` for duplicate serial number and duplicate link.
- [ ] Link end-dating route; certificate retire route.
- [ ] Usage refused for inactive or unassigned certificates.
- [ ] Usage written by the filing flow.
- [ ] Expiry evaluator with configurable window; reminder emission (PR-015).
- [ ] Custody change history.
- [ ] Pagination on all list routes.
- [ ] `extra="forbid"` on request schemas; free-text secret guard.
- [ ] Service layer in `backend/app/services/dsc/`.
- [ ] Permission codes via PR-047; central audit events via PR-048.
- [ ] `python -c "import app.main"` run.

---

## 5. Frontend

- [x] `frontend/src/api/dsc.ts` — ten functions over `apiClient`; types without any secret field.
- [x] `frontend/src/App.tsx` — `#dsc`, `#dsc/register`, `#dsc/usage-history` in `staticRoutes`; `#dsc/<id>` in `patternRoutes`.
- [x] `frontend/src/app/navigation.ts` — `DSC` group with Dashboard, Register, Usage History.
- [x] `frontend/src/pages/dsc/components/dscShared.tsx` — `EXPIRING_DAYS`, `validity()`, `validityMeta`, `AddDscModal` (`createDsc`), `AssignDscModal` (`assignDscEntity`).
- [x] `frontend/src/pages/dsc/DscDashboardPage.tsx` — wired through `useTenantQuery` to `listDsc`, `listAllDscEntityLinks`, `listDscUsage`; five cards, donut, expiry timeline, holders, upcoming expiries, recent usage, list; Add DSC.
- [x] `frontend/src/pages/dsc/DscRegisterPage.tsx` — wired; table with custodian, location and last used; filters; detail panel with linked entities by name; Add DSC, Assign Entity, CSV export.
- [x] `frontend/src/pages/dsc/DscUsageHistoryPage.tsx` — wired to `listDscUsage`; cards, filters, table, detail panel, Open Filing, CSV export.
- [x] `frontend/src/pages/dsc/DscDetailsPage.tsx` — wired to `getDsc`, `listDscEntities`, `listDscHistory`; read-only.
- [ ] Dashboard filters (Holder, Entity, Expiry Window, Status), Assign DSC and Send Renewal Reminder per mock 7.1.
- [ ] Register Expiry Date filter, Renew action, detail tabs and validity timeline per mock 7.2.
- [ ] Usage History Open Audit Trail action per mock 7.3; server-side filters.
- [ ] Edit, Renew, Send Renewal Reminder and Record Usage actions; role / permission gating of all actions.
- [ ] Details page: custodian, storage location and usage shown; entity links by name; `useTenantQuery` with error state.
- [ ] Expiring window taken from configuration instead of `EXPIRING_DAYS = 30`.
- [ ] Details page moved to shared `ui` primitives, `StatusTag` tones, `formatDate`, humanised codes.
- [ ] PAN masking in lists and exports.
- [ ] Standing notice: never record a PIN or password.
- [ ] `npx tsc --noEmit` run.
- [ ] `npm run build` run.

---

## 6. Security and Tenancy

- [x] Every route requires a bearer token and `X-Tenant-ID` through `get_tenant_context`.
- [x] Mutations limited to owner / admin / superuser.
- [x] `tenant_id` never accepted from a request body.
- [x] Validation errors do not echo input (global handler).
- [ ] DSC permission codes defined and enforced.
- [ ] PAN protection decided and implemented.
- [ ] Maker-checker for revoke / suspend / assignment.
- [ ] Database-level immutability for history and usage rows.

---

## 7. Tests

- [x] `backend/tests/test_dsc_models.py` — three model tests present.
- [x] `backend/tests/test_mca_slice_endpoints.py` — three DSC usage handler tests present.
- [ ] API tests for every route (`tests/test_dsc_api.py`, proposed).
- [ ] Tenant-isolation tests at HTTP level.
- [ ] Authorization tests for all mutations.
- [ ] Validation and secrets-rejection tests.
- [ ] Frontend tests for the four screens.
- [ ] End-to-end flow test.
- [ ] `python -m pytest tests/test_dsc_models.py tests/test_mca_slice_endpoints.py -q` run.
- [ ] `npm run test` run.

---

## 8. Acceptance

- [ ] Manual smoke script in `TESTING.md` section 6 executed with evidence captured.
- [ ] All criteria in `ACCEPTANCE.md` demonstrated.
- [ ] Sign-off table completed.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
