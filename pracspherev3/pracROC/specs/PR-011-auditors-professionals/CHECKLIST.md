# PR-011-auditors-professionals — CHECKLIST.md

## 1. Purpose

This checklist tracks implementation and verification of **PR-011 — Auditors and Professionals**.

A ticked box means the item was confirmed by opening the source file named beside it. It does not mean the
code was run. Runtime items (migration, tests, type check, build, smoke, sign-off) are left open. An unticked
item with a note in brackets is a target item that is not built.

---

## 2. Original batch items

- [x] Models (`backend/app/models/professional.py`, `professional_entity_appointment.py`, `professional_certification.py`)
- [x] Schemas (`backend/app/schemas/professionals.py`)
- [x] APIs (`backend/app/api/v1/professionals.py`, eight routes)
- [x] Migration (`backend/migrations/versions/0011_auditors_professionals.py`)
- [x] Auditor / professional list (`frontend/src/pages/professionals/ProfessionalsPage.tsx`, wired; list, filters and "Add Professional" modal)
- [x] Professional details (`frontend/src/pages/professionals/ProfessionalDetailsPage.tsx`, read-only)
- [x] Appointments (model, schema, list and create routes, table on the details page)
- [x] Certifications (model, schema, list and create routes, table on the details page)
- [x] Tests (`backend/tests/test_professional_models.py`, three model tests; existence only)

---

## 3. Models

- [x] `Professional` maps to `professionals` with a UUID primary key and `TimestampMixin`.
- [x] `ProfessionalEntityAppointment` maps to `professional_entity_appointments`.
- [x] `ProfessionalCertification` maps to `professional_certifications`.
- [x] Each model has a non-null, indexed `tenant_id` with `ForeignKey("tenants.id", ondelete="CASCADE")`.
- [x] FRN, membership number and COP number columns exist (`firm_registration_number`, `membership_number`, `cop_number`).
- [x] Engagement-period columns exist (`appointment_date`, `term_start`, `term_end`).
- [x] Resignation / vacancy columns exist (`status`, `resignation_date`, `vacancy_reason`).
- [x] ADT-1 columns exist (`adt1_status`, `adt1_srn`).
- [x] The three classes are imported in `backend/app/models/__init__.py`.
- [ ] Audit firm model. (Not built; firm is two text columns.)
- [ ] Actor columns `created_by` / `updated_by`. (Not built.)
- [ ] Appointment history model. (Not built.)

---

## 4. Migration

- [x] Revision ID is `0011_auditors_professionals`; `down_revision` is `0010_shareholders`.
- [x] `0012_financial_year` revises `0011_auditors_professionals`.
- [x] `upgrade()` creates the three tables with the same columns as the models.
- [x] Six foreign keys are declared, all `ondelete="CASCADE"`.
- [x] Seven indexes are created with explicit `ix_*` names.
- [x] `downgrade()` drops the three tables in reverse dependency order.
- [ ] Unique constraints on identifiers. (Not built.)
- [ ] Check constraint on the engagement period. (Not built.)
- [ ] Delete rule that preserves appointment history. (Not built; `CASCADE`.)
- [ ] `alembic upgrade head` applies on a clean database.
- [ ] `alembic heads` reports a single head.
- [ ] `alembic downgrade -1` reverses the revision on a disposable database.

---

## 5. Schemas

- [x] `ProfessionalCreate`, `ProfessionalUpdate`, `ProfessionalRead` exist.
- [x] `ProfessionalAppointmentCreate`, `ProfessionalAppointmentRead` exist.
- [x] `ProfessionalCertificationCreate`, `ProfessionalCertificationRead` exist.
- [x] `name` is limited to 2–220 characters; every text field has a maximum length.
- [x] No request schema declares `tenant_id`.
- [x] Read schemas set `from_attributes=True`.
- [ ] Controlled vocabularies for type, status, appointment type, ADT-1 status and certification code. (Not built; free text.)
- [ ] Date-order and format validators. (Not built.)

---

## 6. Router

- [x] Router is registered in `backend/app/api/router.py` under `settings.api_prefix`.
- [x] `GET /professionals` with `q`, `professional_type` and `status`.
- [x] `POST /professionals`.
- [x] `GET /professionals/{professional_id}`.
- [x] `PATCH /professionals/{professional_id}`.
- [x] `GET` and `POST /professionals/{professional_id}/appointments`.
- [x] `GET` and `POST /professionals/{professional_id}/certifications`.
- [x] Every handler depends on `get_tenant_context`.
- [x] Every `select` filters on the tenant from the context.
- [x] `get_professional_or_404` returns `404` for a professional outside the tenant.
- [x] `validate_entity` returns `400` for an entity outside the tenant.
- [x] The four mutating handlers call `require_admin`.
- [x] Type, status, appointment type, certification code and PAN are upper-cased; email is lower-cased.
- [ ] Update / end routes for appointments and certifications. (Not built.)
- [ ] Entity-side appointment listing. (Not built.)
- [ ] Pagination and bounded lists. (Not built; PR-057 medium findings.)
- [ ] `PATCH` cannot null a mandatory column. (Not built.)
- [ ] Duplicate, overlap and date-order rules. (Not built.)
- [ ] Permission codes through the RBAC module. (Not built; role check only.)
- [ ] Audit record on every mutation. (Not built.)
- [ ] Service layer separating rules from handlers. (Not built.)

---

## 7. Frontend

- [x] `#professionals` resolves to `ProfessionalsPage` (`staticRoutes` in `frontend/src/App.tsx`).
- [x] `#professionals/<id>` resolves to `ProfessionalDetailsPage` (`patternRoutes`).
- [x] Sidebar child "Auditors & Professionals" exists under "Directors & KMP" (`frontend/src/app/navigation.ts`).
- [x] API client has `listProfessionals`, `getProfessional`, `listProfessionalAppointments`, `listProfessionalCertifications`, `createProfessional`, `updateProfessional`.
- [x] List page is wired to the API through `useTenantQuery` and shows name / firm, type, institute, membership number, FRN, contact, city and status.
- [x] List page has search, a type filter and a status filter (client-side over the loaded rows).
- [x] "Add Professional" opens a modal form that calls `createProfessional` and navigates to the new record.
- [x] List page uses the shared `ui` primitives (`Page`, `StatGrid` / `StatCard`, `FilterBar`, `SectionCard`, `QueryState`, `NameCell`, `StatusTag`).
- [x] Details page is wired to the API and shows master fields, appointments (with ADT-1 status and SRN) and certification capabilities.
- [x] Details page has empty states for appointments and certifications.
- [ ] Edit professional from the UI. (Not built; `updateProfessional` has no caller.)
- [ ] COP number column on the list. (Not built; shown on the details page only.)
- [ ] Client functions and forms for appointments and certifications. (Not built.)
- [ ] Entity name instead of `entity_id` in the appointments table. (Not built.)
- [ ] Error and not-found states on the details page. (Not built; PR-058 `ERROR_STATE` finding.)
- [ ] Tenant-keyed loading through `useTenantQuery` on the details page. (Not built; `useEffect`.)
- [ ] Shared `ui` primitives and `DESIGN.md` archetype on the details page. (Not built; only `Page` is used.)
- [ ] Permission-aware controls. (Not built; `frontend/src/app/permissions.ts` is a placeholder.)
- [ ] Agreed mock screen and prompt for both screens. (None exists under `specs/mockscreens/`.)
- [ ] `npx tsc --noEmit` is clean.
- [ ] `npm run build` succeeds.

---

## 8. Security

- [x] No route is reachable without `get_current_user`.
- [x] `tenant_id` is taken from the tenant context on every insert.
- [x] Cross-tenant professional and entity references are rejected in the router.
- [ ] Tenant consistency of child rows enforced by the database. (Not built.)
- [ ] PAN masking. (Not built.)
- [ ] Maker-checker for appointments and certification capabilities. (Not built.)
- [ ] Tenant-isolation and authorization tests. (Not built.)

---

## 9. Tests

- [x] `test_professional_is_tenant_scoped` exists.
- [x] `test_appointment_links_professional_and_entity` exists.
- [x] `test_certification_links_professional` exists.
- [ ] Test that ADT-1 metadata is storable. (Named in the original test note; not written.)
- [ ] API tests for the eight routes. (Not built.)
- [ ] Tenant-isolation tests. (Not built.)
- [ ] Authorization tests. (Not built.)
- [ ] Frontend component tests. (Not built.)
- [ ] `python -m pytest tests/test_professional_models.py -q` passes.
- [ ] Full backend suite passes.
- [ ] `npm run test` passes.

---

## 10. Documentation

- [x] The twelve standard documents exist in this folder, plus `BATCH_STATUS.md`.
- [x] README lists status, implementation map, known gaps and mock-screen references.
- [x] API.md lists the eight routes in router order.
- [x] DATABASE.md lists every column of the three tables.
- [ ] Domain document `docs/roc/auditor-events.md` reviewed against this module by its owner.

---

## 11. Acceptance

- [ ] Manual smoke script in [TESTING.md](TESTING.md) section 6 completed.
- [ ] Every criterion in [ACCEPTANCE.md](ACCEPTANCE.md) passed or formally deferred.
- [ ] Sign-off table in [ACCEPTANCE.md](ACCEPTANCE.md) completed.

---

## 12. Remediation backlog

In suggested order. Each item maps to a known gap in [README.md](README.md).

1. Stop `PATCH` from writing `null` to mandatory columns; add API tests for the eight routes.
2. Add tenant-isolation and authorization tests.
3. Add update / end routes for appointments and certifications, with history and audit.
4. Introduce controlled, configurable vocabularies and date, duplicate and overlap rules.
5. Replace `require_admin` with permission codes; mask PAN.
6. Add pagination to the three list routes.
7. Add the entity-side appointment endpoint and connect the entity overview.
8. Build the edit, appointment and certification forms; give the details page error / not-found states and move it to `useTenantQuery` and the shared primitives.
9. Decide the firm model (see [SPEC.md](SPEC.md) section 12) and migrate.
10. Link `adt1_srn` and the resolution reference to PR-022 and PR-025 records.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
