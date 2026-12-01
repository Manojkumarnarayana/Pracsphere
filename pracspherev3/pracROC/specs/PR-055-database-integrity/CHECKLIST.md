# PR-055-database-integrity — CHECKLIST.md

## 1. Purpose

Implementation and verification checklist for **PR-055 — Database Integrity & Migration Hardening**. A ticked box means the file or content was seen in the working tree during the static review on 2026-10-03. It does not mean a command was run. Items that need execution (`alembic`, `pytest`, `tsc`, the audit, smoke, sign-off) stay unticked. Audit statuses quoted are those in the committed reports and were not re-run.

---

## 2. Deliverables present

- [x] `scripts/audit/database_integrity_audit.py` exists (559 lines) and defines `scan_migration_graph`, `extract_table_blocks`, `parse_create_table`, `scan_tables`, `scan_models`, `scan_model_migration_drift`, `scan_migration_safety`, `summary`, `markdown`, `main`.
- [x] Runner imports `migration_operations` from `scripts/audit/audit_rules.py` and uses it for `drop_column` in `upgrade()`.
- [x] `backend/tests/test_database_integrity_hardening.py` exists with 3 tests.
- [x] `backend/tests/test_recent_foreign_key_policies.py` exists with 2 tests.
- [x] `backend/tests/test_audit_rules.py` contains the three `drop_column` tests.
- [x] `docs/audits/pr055-database-integrity.json` and `.md` exist (generated 2026-10-03T03:07:14Z).
- [x] `docs/audits/PR055-README.md` exists.
- [x] `scripts/P055.ps1` exists and lists the eight verification checks.
- [x] `scripts/audit/final_release_gate.py:REQUIRED_AUDITS` includes `pr055-database-integrity.json`.
- [x] This folder holds the 12 standard files.

---

## 3. Migration graph

- [x] 60 revision files under `backend/migrations/versions/`; no `0001`.
- [x] Nine `0052_*` files each declare `down_revision = "0051_release_acceptance"`.
- [x] `0053_mockscreen_merge.py` lists all nine in a tuple `down_revision`; `upgrade()`/`downgrade()` are `pass`.
- [x] Runner's expected head string is `0053_mockscreen_merge`; the test asserts the same file and parents.
- [x] Committed report: `Migration heads: 0053_mockscreen_merge`; zero `MIGRATION_GRAPH` findings.
- [ ] `python -m alembic heads` prints exactly one head (not executed).
- [ ] `python -m alembic upgrade head` succeeds on a disposable database (not executed).
- [ ] `scripts/audit/final_release_gate.py` head expectation aligned with the runner (today `0051_release_acceptance`).

---

## 4. Inventory and rules

- [x] Report inventory: 197 tables, 197 models; working tree has 197 `op.create_table` calls and 197 model files with `__tablename__`.
- [x] All 451 `sa.ForeignKeyConstraint` entries in the JSON carry `ondelete` (CASCADE 355, SET NULL 93, RESTRICT 3); zero `CASCADE_POLICY` findings.
- [x] Zero `INDEX_COVERAGE` MEDIUM findings (every `tenant_id` column is indexed).
- [x] Zero `MODEL_MIGRATION_DRIFT` findings.
- [x] Zero `MIGRATION_SAFETY` findings; all 60 `risk_patterns` arrays are empty.
- [x] Regex coverage verified against the tree: no `op.f(…)`, inline `sa.ForeignKey(…)`, `sa.Index`, `CheckConstraint` or `sa.Enum` in any migration; `table_name=` appears only in `op.drop_index` calls inside `downgrade()`; the 451 FKs in the JSON equal the 451 `ForeignKeyConstraint(` occurrences.
- [ ] FKs from `op.create_foreign_key` (8) and columns from `op.add_column` (8 files) inventoried by the runner (Planned).
- [ ] Rules for `FOREIGN_KEYS`, `UNIQUE_CONSTRAINT`, `NULLABILITY`, `DATA_INTEGRITY` implemented (Planned).
- [ ] Index rule credits primary-key and unique-constraint leading columns (Planned).
- [ ] `op.execute` and `alter_column` scoped to `upgrade()` (Planned).
- [ ] Reverse and column-level drift; `alembic check` step (Planned).

---

## 5. Remediation backlog from the committed report

Status **PASS_WITH_REVIEW** — Critical 0, High 0, Medium 12, Low 33, Info 0. No High findings.

### 5.1 Medium — `TENANT_SCOPE` (12: 6 tables × migration and model side)

- [ ] `users` (`0002_authentication.py`, `models/user.py`) — decide: documented platform exemption.
- [ ] `auth_sessions` (`0002_authentication.py`, `models/auth_session.py`) — decide: documented platform exemption.
- [ ] `password_reset_tokens` (`0002_authentication.py`, `models/password_reset.py`) — decide: documented platform exemption.
- [ ] `permissions` (`0004_users_access.py`, `models/permission.py`) — decide: documented catalog exemption (as `rbac_permissions`).
- [ ] `role_permissions` (`0004_users_access.py`, `models/role_permission.py`) — decide: exemption via `roles.tenant_id`, or add `tenant_id`.
- [ ] `team_members` (`0004_users_access.py`, `models/team_member.py`) — decide: exemption via `teams.tenant_id`, or add `tenant_id`.
- [ ] Replace the two inline `tenant_exempt` sets with one named constant carrying reasons; emit exemptions as `INFO`.

### 5.2 Low — `INDEX_COVERAGE` (33 FK columns without an explicit index)

- [ ] 19 actor columns referencing `users.id` across `0013`, `0014`, `0016`, `0019`, `0020`, `0052_compliance_xbrl_validation`, `0052_documents_slice` (4), `0052_mca_filing_dsc_ext` (3), `0052_meetings_records` (2), `0052_settings_tenant_settings` — index those used in filters/joins; accept the rest in writing.
- [ ] `shareholder_memberships` (3, `0010_shareholders.py`: nominees, beneficial owners, holding history `membership_id`).
- [ ] `roles` (2): `invitations.role_id` (`0004`); `role_permissions.role_id` — false positive, covered by `uq_role_permissions_role_permission`.
- [ ] `entity_financial_years` (2): `entity_financial_years.prior_financial_year_id` (`0012`), `mca_form_instances.financial_year_id` (`0017`).
- [ ] One each: `mca_form_instances.compliance_item_id` (`0017`), `document_requests.fulfilled_document_id` (`0013`), `share_capital_transactions.event_filing_workspace_id` and `.resolution_id` (`0027`), `share_certificates.source_transaction_id` (`0028`), `role_permissions.permission_id` (`0004`), `rbac_permission_set_items.permission_id` (`0047`).
- [ ] Also outside the audit's view: `xbrl_fact_mappings.reviewed_by_user_id` (`0052_compliance_xbrl_validation.py`, `op.create_foreign_key`) has no index.

### 5.3 Structural

- [ ] Unify the expected head across runner, test, gate and generator (single constant).
- [ ] Stop `scripts/P055.ps1` from overwriting the runner and the spec files, or split it into write/verify modes.
- [ ] Add `PASS` status for a clean run; normalise report paths to `/`.
- [ ] Record the scanned commit in the report.

---

## 6. Tests

- [x] `test_latest_migration_exists` targets `0053_mockscreen_merge` and every `0052_*` branch.
- [x] `test_pr055_audit_runner_exists` checks the four scan names.
- [x] `test_recent_models_have_tenant_scope` covers five PR-047 … PR-051 models.
- [x] `test_recent_migrations_use_explicit_delete_policies`, `test_recent_migrations_index_tenant_id` cover `0047` … `0051`.
- [x] `test_no_migration_drops_a_column_on_upgrade` iterates every migration.
- [ ] `python -m pytest tests/test_database_integrity_hardening.py tests/test_recent_foreign_key_policies.py -q` (not executed).
- [ ] `python -m pytest tests/test_audit_rules.py -q` (not executed).
- [ ] Unit tests that import the runner and exercise each rule on synthetic input (T-01 … T-09 in `TESTING.md`, Planned).
- [ ] Extend named-file tests to `0052_*` (Planned).

---

## 7. Frontend and build

- [x] No route, page, sidebar entry or API client added (`App.tsx`, `navigation.ts`, `frontend/src/api/` checked).
- [ ] `npx tsc --noEmit` (not executed).
- [ ] Corruption scan in `scripts/P055.ps1` (not executed).
- [ ] `npm run build`, `npm run test` (not executed).

---

## 8. Documentation

- [x] `docs/audits/README.md` documents the `drop_column` rule and the regeneration caveat.
- [x] `CHANGELOG.md` records the move to syntax-tree audit rules.
- [x] README / SPEC / REQUIREMENTS / ACCEPTANCE / API / DATABASE / FRONTEND / BACKEND / SECURITY / TESTING / MIGRATION / CHECKLIST written to the 12-file standard.
- [ ] Written disposition for each Medium and Low finding linked from README "Known Gaps".

---

## 9. Acceptance

- [ ] Verification commands in `ACCEPTANCE.md` §5 executed by the release owner with evidence attached.
- [ ] Reports regenerated from the accepted commit.
- [ ] `docs/audits/pr060-final-release-gate.md` regenerated and showing `PASS - pr055-database-integrity.json`.
- [ ] Sign-off table in `ACCEPTANCE.md` completed.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
