# PR-022-srn-challan-ack — CHECKLIST.md

## 1. Purpose

This checklist tracks implementation and verification of **PR-022 — SRN / Challan / Acknowledgement** for **PracROC**.

A ticked box means the item was confirmed by opening the source file on 2026-10-03. It does not mean the code was run. Runtime items and everything the target spec requires but the code does not do are left open.

---

## 2. Models

- [x] `FilingReference` model exists. (`backend/app/models/filing_reference.py`, table `filing_references`)
- [x] `FilingReferenceHistory` model exists. (`backend/app/models/filing_reference_history.py`, table `filing_reference_history`)
- [x] Both models carry `tenant_id` with a foreign key to `tenants.id` and an index.
- [x] `filing_id` references `filing_register.id`; `filing_reference_id` references `filing_references.id`.
- [x] Monetary columns are `Numeric(14, 2)`.
- [x] Timestamps are timezone-aware columns via `TimestampMixin`.
- [x] Both models are imported in `backend/app/models/__init__.py`.
- [ ] Foreign keys protect evidence (`RESTRICT`). (All four are `CASCADE`.)
- [ ] Unique SRN per tenant.
- [ ] Actor columns (`created_by`, `changed_by`).
- [ ] Evidence-document and supersession links.
- [ ] Provenance column.
- [ ] Controlled status values (enum or check constraint).

---

## 3. Migration

- [x] Migration exists. (`backend/migrations/versions/0022_srn_challan_ack.py`)
- [x] `revision = "0022_srn_challan_ack"`, `down_revision = "0021_filing_register"`.
- [x] `0023_dsc` revises `0022_srn_challan_ack`.
- [x] Creates both tables with the same columns and types as the models.
- [x] Server defaults `PRIMARY`, `NOT_APPLICABLE`, `SUBMITTED`, `PENDING` on `filing_references`.
- [x] Creates five indexes (`ix_filing_references_tenant_id`, `_filing_id`, `_srn`; `ix_filing_reference_history_tenant_id`, `_reference_id`).
- [x] `downgrade()` drops history then references.
- [ ] Index name for `filing_reference_id` matches the model naming convention. (`ix_filing_reference_history_reference_id` vs expected `ix_filing_reference_history_filing_reference_id`.)
- [ ] `alembic upgrade head` applied. (Runtime. Note: nine `0052_*` revisions share `down_revision = 0051_release_acceptance` and are merged by `0053_mockscreen_merge` — confirm with `alembic heads`.)
- [ ] `alembic downgrade -1` verified. (Runtime.)

---

## 4. Schemas

- [x] `FilingReferenceCreate`, `FilingReferenceUpdate`, `FilingReferenceRead` exist. (`backend/app/schemas/filing_references.py`)
- [x] `FilingReferenceRegisterRead` adds `entity_id`, `form_code`, `form_name`, `filing_category`.
- [x] `FilingReferenceHistoryCreate`, `FilingReferenceHistoryRead` exist.
- [x] `max_length` limits match column lengths.
- [x] `FilingReferenceUpdate` omits `reference_type`, `submitted_at`, `filing_id`.
- [ ] Status fields validated against a vocabulary.
- [ ] `null` rejected for non-nullable statuses on update.
- [ ] Read models expose `created_at`, `updated_at`, actor.

---

## 5. Router

- [x] Router exists with tag `filing-references`. (`backend/app/api/v1/filing_references.py`)
- [x] Registered in `backend/app/api/router.py` with `settings.api_prefix`.
- [x] `GET /filings/{filing_id}/references` — `list_filing_references`.
- [x] `POST /filings/{filing_id}/references` — `create_filing_reference`, 201, `REFERENCE_CREATED` history row, `mirror_evidence_to_filing` (fills empty filing fields only).
- [x] `GET /filing-references` — `list_all_filing_references` with `q`, `entity_id`, `payment_status`, `approval_status`.
- [x] `GET /filing-references/{reference_id}` — `get_filing_reference`.
- [x] `PATCH /filing-references/{reference_id}` — `update_filing_reference`, 409 on a change to a recorded identifier, `STATUS_CHANGED` / `EVIDENCE_RECORDED` history rows, `mirror_evidence_to_filing`.
- [x] `GET /filing-references/{reference_id}/history` — `list_reference_history`.
- [x] `POST /filing-references/{reference_id}/history` — `create_reference_history`, 201.
- [x] No DELETE route on references or history.
- [x] Every handler depends on `get_tenant_context`; every query filters on `context.tenant.id`.
- [x] `require_admin` on the three mutating routes.
- [x] Write-once `srn`, `challan_number`, `acknowledgement_number` on `PATCH` (`EVIDENCE_FIELDS`, 409).
- [ ] Correction flow (new linked reference with a reason).
- [ ] History row for every mutation with actor and old / new values.
- [ ] Status vocabulary and transition validation.
- [ ] Cross-field validation (paid amounts, reasons).
- [ ] Pagination on the three list routes.
- [ ] Permission-code authorization (`require_permission_code`).
- [ ] Service layer; handlers thin.
- [x] Mirror never replaces a value already on the filing (`mirror_evidence_to_filing`).
- [ ] `filing_status_history` written when the mirror fills a filing field; provenance of the filing's value recorded.
- [ ] Duplicate SRN returns 409.

---

## 6. Related code read for this batch

- [x] `backend/app/api/v1/filings.py` `resubmit_filing` creates a `RESUBMISSION` reference without touching the filing's identifiers. (In-flight PR-021 work, read 2026-10-03.)
- [x] `backend/app/api/v1/filings.py` `list_filing_register` reads the latest reference per filing.
- [x] `filing_resubmission_issues` table and endpoints exist in the PR-021 router and migration `0052_mca_filing_dsc_ext`.
- [x] `backend/app/models/srn.py` is a comment-only scaffold.
- [x] `PATCH` on a `RESUBMISSION` reference cannot overwrite the filing's original identifiers (mirror fills empty fields only).
- [x] PR-021 `update_filing` applies the same write-once rule to the filing's identifiers.

---

## 7. Frontend

- [x] `SrnDetailsPage` exists and calls `getFilingReference` and `listFilingReferenceHistory` through `useTenantQuery`. (`frontend/src/pages/filing-references/SrnDetailsPage.tsx`)
- [x] Route `#filing-references/<id>` declared in `patternRoutes` of `frontend/src/App.tsx`.
- [x] `#filing-references` listed in the `mca` group `prefixes` in `frontend/src/app/navigation.ts`.
- [x] API client `frontend/src/api/filingReferences.ts` has `listAllFilingReferences`, `listFilingReferences`, `getFilingReference`, `listFilingReferenceHistory`.
- [x] `QueryState` loading and retryable error state on `SrnDetailsPage`.
- [x] Shared `ui` primitives and `utils/format.ts` used; four summary cards and a history timeline rendered.
- [x] Filed Forms Register (`FilingRegisterPage`), MCA / ROC dashboard and notifications link to `#filing-references/<id>`.
- [x] `ResubmissionWorkspacePage` (PR-021) calls `listFilingRegister`, the resubmission-issue functions and `resubmitFiling`.
- [ ] Link from Filing Details to the SRN page.
- [ ] SRN / Challan register page and sidebar child.
- [ ] Create / update forms with role-aware controls.
- [ ] Refresh MCA Status, Download Challan, Download Acknowledgement, Create Resubmission Task; signatory and professional fields per mock 6.8.
- [ ] Rail width no longer fixed inline (responsive collapse).
- [ ] `npx tsc --noEmit`, `npm run build`, `npm run test` pass. (Runtime.)

---

## 8. Security and audit

- [x] 404 (not 403) for foreign-tenant filing and reference ids.
- [x] `tenant_id` never taken from the request body.
- [x] Error bodies shaped by `backend/app/core/exceptions.py`.
- [x] Evidence identifiers write-once through the API (both routers).
- [ ] Evidence protected below the API (no cascade delete, trigger or privilege restriction).
- [ ] Actor recorded on history.
- [ ] Central audit event on evidence mutation.
- [ ] Maker-checker for corrections of recorded evidence.
- [ ] Reads behind a permission code.

---

## 9. Tests

- [x] `backend/tests/test_filing_reference_models.py` with three model tests.
- [x] `backend/tests/test_filing_reference_evidence_immutability.py` with six write-once / mirror tests against a fake session.
- [x] `backend/tests/test_mca_slice_endpoints.py` covers `resubmit_filing` and `list_filing_register` against a fake session.
- [x] `frontend/src/app/navigation.test.ts` asserts the `#filing-references/` prefix.
- [ ] API tests for the seven routes.
- [ ] Tenant-isolation tests.
- [ ] Authorization tests.
- [ ] HTTP-level immutability test (409 body) and correction-flow test.
- [ ] `SrnDetailsPage` component test.
- [ ] End-to-end test through `#filing-references/<id>`.
- [ ] `python -m pytest` passes. (Runtime.)

---

## 10. Audit findings and documentation

- [x] `scripts/audit/integration_e2e_audit.py` lists `filing_references.py` in `BACKEND_MODULES` and in the `Filing -> SRN -> DSC` flow; committed PR-053 report shows that flow as `PASS`.
- [x] PR-056 INFO, PR-057 MEDIUM (unbounded query, pagination), PR-058 LOW (raw identifier) findings for this module recorded.
- [x] Twelve spec documents present in `specs/PR-022-srn-challan-ack/`.
- [ ] PR-057 pagination findings resolved.
- [ ] PR-058 finding on `SrnDetailsPage` reviewed.
- [ ] Mock 6.8 and 6.7 reviewed against the built screens by a designer.

---

## 11. Acceptance

- [ ] Manual smoke script in [TESTING.md](TESTING.md) executed and evidence captured.
- [ ] [ACCEPTANCE.md](ACCEPTANCE.md) criteria reviewed.
- [ ] Sign-off table completed.

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
