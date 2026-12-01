# PR-021-filing-register — CHECKLIST.md

## 1. Purpose

Implementation checklist for **PR-021 — Filing Register** of **PracROC**. Items are ticked only when the
source file was opened and the item verified by reading on 2026-10-03. Runtime items (migrations, tests,
builds, smoke, sign-off) stay open until an acceptance run records them. The repository was being changed by
other people during this review; re-verify ticked items against the working tree.

---

## 2. Database and Migration

- [x] `backend/app/models/filing_record.py` defines `FilingRecord` on `filing_register` with tenant, entity, FY, workspace and form-instance foreign keys
- [x] `backend/app/models/filing_status_history.py` defines `FilingStatusHistory` on `filing_status_history`
- [x] `backend/app/models/filing_resubmission_issue.py` defines `FilingResubmissionIssue` on `filing_resubmission_issues`
- [x] All three models imported in `backend/app/models/__init__.py`
- [x] `backend/migrations/versions/0021_filing_register.py`: `revision = "0021_filing_register"`, `down_revision = "0020_event_filing"`, creates both tables and nine indexes, downgrade drops both tables
- [x] `backend/migrations/versions/0052_mca_filing_dsc_ext.py` creates `filing_resubmission_issues` with its two indexes and three foreign keys
- [x] `0022_srn_challan_ack` declares `down_revision = "0021_filing_register"`
- [x] `backend/migrations/versions/0053_mockscreen_merge.py` lists all nine `0052_*` revisions (including `0052_mca_filing_dsc_ext`) as its `down_revision`
- [ ] Single Alembic head confirmed with `alembic heads`
- [ ] `alembic upgrade head` executed on an empty database and on a copy of real data
- [ ] `alembic downgrade -1` / re-upgrade executed on an empty database
- [ ] Unique `(tenant_id, srn)` where not null — `Planned`
- [ ] Check constraints on status / category / severity — `Planned`
- [ ] Actor columns on register and history — `Planned`
- [ ] `entity_id` foreign key changed to `RESTRICT` or soft-delete policy adopted — `Planned`
- [ ] Index on `filing_resubmission_issues.resolved_by_user_id` — `Planned`

---

## 3. Backend

- [x] `backend/app/api/v1/filings.py` declares the fourteen routes listed in [API.md](API.md) (record and archive added 2026-10-03)
- [x] Router registered in `backend/app/api/router.py` with `settings.api_prefix`
- [x] `backend/app/schemas/filings.py` defines `FilingCreate`, `FilingUpdate`, `FilingRead`, `FilingRegisterRead`, `ResubmissionIssueCreate`, `ResubmissionIssueUpdate`, `ResubmissionIssueRead`, `FilingResubmitRequest`, `FilingHistoryCreate`, `FilingHistoryRead`
- [x] `get_tenant_context` on every handler; every `select()` filters on `context.tenant.id`
- [x] `validate_links` checks entity, FY, annual workspace, event workspace and form instance inside the tenant and entity on create
- [x] `require_admin` guards every `POST` / `PATCH`
- [x] `FILING_CREATED`, `STATUS_CHANGED` and `EVIDENCE_RECORDED` history rows written by `create_filing` / `update_filing`
- [x] `update_filing` raises 409 when a recorded `srn`, `challan_number` or `acknowledgement_number` would be changed or cleared (`EVIDENCE_FIELDS`)
- [x] `mirror_evidence_to_filing` in `backend/app/api/v1/filing_references.py` fills only empty register fields
- [x] `resubmit_filing` leaves `srn`, `challan_number`, `acknowledgement_number`, `submitted_at` untouched and appends a `RESUBMISSION` reference plus history rows; 409 guards for state and open issues
- [x] Issue close / reopen sets or clears `resolved_at` and `resolved_by_user_id` from the session
- [x] No `DELETE` route and no row deletion in `filings.py`
- [ ] Write-once rule extended to `submitted_at`, fees and remarks, and enforced at the database — `Planned`
- [ ] History row for every change with actor and server time — `Planned`
- [ ] Status vocabulary and transition validation — `Planned`
- [ ] Fee consistency and non-negative validation — `Planned`
- [ ] Pagination on `list_filings`, `list_filing_register`, `list_all_resubmission_issues`, `list_filing_history` — `Planned`
- [ ] Service layer / repository — `Planned`
- [ ] Automatic record creation from workspace / form instance; MCA status refresh — `Planned`
- [ ] Signatory, professional and evidence-document links — `Planned`
- [ ] Permission codes via `core/rbac.py`; maker-checker — `Planned`
- [ ] Central audit emission — `Planned` (`backend/app/audit/*` placeholders)

---

## 4. Frontend

- [x] `frontend/src/api/filings.ts` exports `listFilings`, `listFilingRegister`, `getFiling`, `listFilingHistory`, `listAllResubmissionIssues`, `listResubmissionIssues`, `createResubmissionIssue`, `updateResubmissionIssue`, `resubmitFiling`
- [x] `frontend/src/App.tsx`: `#filings`, `#filings/resubmissions` in `staticRoutes`; `#filings/<id>` in `patternRoutes`
- [x] `frontend/src/app/navigation.ts`: "Filed Forms Register" (`#filings`) and "Resubmissions" (`#filings/resubmissions`) under MCA / ROC
- [x] `FilingRegisterPage.tsx` wired to `listFilingRegister` and `listEntities` through `useTenantQuery` (five cards, filters, `?entity=` preset, search, `QueryState` table, CSV export, Record Filed Form)
- [x] `FilingDetailsPage.tsx` on `useTenantQuery` (details, attachments, change history, Edit, Archive Filing)
- [x] `ResubmissionWorkspacePage.tsx` wired to `listFilingRegister({ resubmission_only: true })`, `listResubmissionIssues`, `createResubmissionIssue`, `updateResubmissionIssue`, `listFilingHistory` and `resubmitFiling`
- [ ] Details page on `useTenantQuery`, `QueryState`, design-system primitives and `format.ts`; PR-058 `ERROR_STATE` closed — `Planned`
- [ ] Status vocabulary aligned across register, workspace, dashboards and API — `Planned`
- [ ] Workspace write controls role-gated; remaining mock 6.7 filters and review steps — `Planned`
- [ ] Create / edit filing and history-note forms (admin only) — `Planned`
- [ ] Per-row download / attachment / audit-trail actions per mock 6.4 — `Planned`
- [ ] `npx tsc --noEmit` executed
- [ ] `npm run build` executed

---

## 5. Security and Tenancy

- [x] Bearer token and `X-Tenant-ID` required on every route (through `get_tenant_context`)
- [x] Foreign filing / issue ids answer 404; cross-tenant links rejected with 400 on create
- [x] Actor for issue resolution taken from the session, not the body
- [ ] Tenant-isolation tests for every handler — `Planned`
- [ ] Authorization tests for every mutation (403 for `member`) — `Planned`
- [ ] Evidence-immutability tests through HTTP and at the database — `Planned` (function-level tests exist, see section 6)
- [ ] PR-056 INFO `AUTHORIZATION` on `filings.py` reviewed and either accepted or replaced by permission codes

---

## 6. Tests

- [x] `backend/tests/test_filing_register_models.py` — three model-construction tests present
- [x] `backend/tests/test_mca_slice_endpoints.py` — six filing tests present (`list_filing_register` ×2, `resubmit_filing` ×4)
- [x] `backend/tests/test_filing_evidence_immutability.py` — five `update_filing` evidence-guard tests present
- [x] `backend/tests/test_integration_hardening.py` requires `filings.py`; `backend/tests/test_audit_rules.py` requires tenant context in `filings.py`
- [ ] `python -m pytest tests/test_filing_register_models.py -q` executed
- [ ] `python -m pytest tests/test_mca_slice_endpoints.py -q` executed
- [ ] `python -m pytest tests/test_filing_evidence_immutability.py -q` executed
- [x] `python -m pytest tests/test_recorded_filings.py -q` executed 2026-10-03 (25 passed; full suite 766 passed)
- [x] Live browser check of recording, duplicate SRN, typed dates, archive (15 steps, 2026-10-03)
- [ ] HTTP tests for all fourteen routes (`test_filings_api.py`) — `Planned`
- [ ] `test_filings_tenant_isolation.py` — `Planned`
- [ ] Frontend unit tests for the three pages; Playwright path `#filings → #filings/<id>` — `Planned`
- [ ] `npm run test` executed
- [ ] Manual smoke script in [TESTING.md](TESTING.md) performed and recorded

---

## 7. Audits and Reports

- [x] `scripts/audit/integration_e2e_audit.py` lists `filings.py` (not `filing_register.py`) in `BACKEND_MODULES` and in the flow `Compliance -> Filing -> Filing Register` (see [SPEC.md](SPEC.md) §12.1)
- [x] `docs/audits/pr053-integration-e2e.md` reads PASS_WITH_REVIEW with 0 findings (2026-10-03T08:47Z) and `docs/audits/pr060-final-release-gate.md` lists no blocking finding for this batch (it reads BLOCKED as of 2026-10-03T11:31:30Z, on the single PR-056 HIGH for `notifications.py`; the 08:47Z run read READY_FOR_SIGNOFF)
- [ ] Audit scripts re-run at the acceptance commit and results recorded
- [ ] PR-057 medium `UNBOUNDED_QUERY` / `PAGINATION` on `filings.py` closed by pagination
- [ ] PR-058 low findings on the three pages closed

---

## 8. Documentation and Acceptance

- [x] Twelve spec documents present in `specs/PR-021-filing-register/`
- [x] Statutory references carry the rule / form-definition caveat
- [ ] `docs/mca/filing-status.md` and `docs/mca/srn.md` written and cross-checked against this spec
- [ ] Acceptance criteria in [ACCEPTANCE.md](ACCEPTANCE.md) observed
- [ ] Sign-off table completed

---

## 8a. Recorded Filings (2026-10-03)

- [x] Migration `0056_recorded_filings` applied locally; audit head pin moved to `0056`
- [x] `POST /filings/record`, `POST /filings/{id}/archive`, `POST /mca/form-instances/{id}/archive`
- [x] SRN unique per company among live filings (index + 409); same-SRN draft converted
- [x] Edits logged field by field; audit events for record / edit / archive
- [x] Sensitive-identifier rejection; Approved only user-set
- [x] Record Filed Form modal (register, Form Library), filing page edit / archive / attachments
- [x] Willfine (ENT-00002) historical filings seeded through the API (13 filings; local data only)
- [ ] Professional review of the seeded "to confirm" filing dates, fees and statuses

## 9. Remediation Backlog (ordered)

1. Extend the write-once rule to `submitted_at`, fees and remarks and enforce it at the database; add an actor column to history rows (every change is now logged, actor only in audit events).
2. Define the filing and issue status vocabularies once (versioned definition); enforce in schema, database and UI; align the register, dashboard and mock labels.
3. Confirm a single head after `0053_mockscreen_merge`; add the unique / check / actor / index revisions.
4. Add HTTP, tenant-isolation and authorization tests; then evidence-immutability tests.
5. Add pagination and composite indexes.
6. Finish mock 6.7 in the workspace (the details page is on `useTenantQuery` / `QueryState` since 2026-10-03).
7. Add a form for workflow filings and history notes (recorded filings have record / edit since 2026-10-03); gate all write controls by role, then by permission codes with maker-checker.
8. Model signatory and certifying professional; make the evidence-document link write-once (FILING documents exist); link DSC usage (`dsc_usage_logs.filing_id`).
9. Create register rows from workspace / form-instance submission; refresh from MCA responses.
10. Re-run the PR-053 / PR-060 audits at the acceptance commit and record the result.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
