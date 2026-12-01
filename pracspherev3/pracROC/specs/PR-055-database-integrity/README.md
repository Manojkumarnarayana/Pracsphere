# PR-055-database-integrity — README.md

## Overview

**PR-055 — Database Integrity & Migration Hardening** is a hardening batch for the **PracROC** platform. It adds no domain feature, table, API route or screen. It delivers a static audit of the Alembic migration chain and the SQLAlchemy model layer, two focused regression tests, and a pair of committed audit reports that the PR-060 final release gate consumes.

The batch answers one question for the release board: is the PracROC schema, as expressed in `backend/migrations/versions/` and `backend/app/models/`, internally consistent and safe to migrate? It inspects the migration graph (one head, no broken `down_revision`), tenant-isolation coverage (`tenant_id` on tenant-owned tables and models), index coverage of `tenant_id` and foreign-key columns, explicit `ondelete` policies, model-to-migration drift, and risk-sensitive migration operations.

This folder states the target (what the batch must deliver) and records what exists in the working tree as of the static review on 2026-10-03. Audit statuses quoted here are those in the committed reports under `docs/audits/`; the audit was not re-run in this review, and nothing was executed.

---

## Specification ID

```text
PR-055
```

Requirement code used in this folder: `DBI` (for example `REQ-DBI-DB-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Migration-graph scan (duplicate revisions, missing parents, head count, expected head) | Built | `scripts/audit/database_integrity_audit.py:scan_migration_graph` |
| Merge-migration support (tuple `down_revision`) | Built | `scan_migration_graph` inner `parents()`; `backend/migrations/versions/0053_mockscreen_merge.py` |
| Table inventory from `op.create_table` blocks (columns, FKs, `ondelete`, unique constraints) | Built | `extract_table_blocks`, `parse_create_table`, `scan_tables` |
| Index inventory from `op.create_index` | Built | `scan_tables` (regex over every migration) |
| Tenant-scope check on migration tables and on models | Built | `scan_tables`, `scan_models` |
| Index-coverage check (`tenant_id`, FK columns) | Built | `scan_tables` |
| Cascade-policy check (FK without `ondelete`) | Built | `scan_tables` |
| Model-to-migration drift (model table with no `create_table`) | Built | `scan_model_migration_drift` |
| Migration-safety scan (`drop_column` in `upgrade()`, `op.execute`, `alter_column … nullable=False`) | Built | `scan_migration_safety`; `scripts/audit/audit_rules.py:migration_operations` |
| JSON and Markdown report writers | Built | `summary`, `markdown`, `main` → `docs/audits/pr055-database-integrity.{json,md}` |
| Regression tests | Built | `backend/tests/test_database_integrity_hardening.py`, `backend/tests/test_recent_foreign_key_policies.py` |
| Rule-level tests for the shared `drop_column` rule | Built | `backend/tests/test_audit_rules.py` (three `drop_column` tests) |
| Generator and verification runner | Built | `scripts/P055.ps1` (tsc, corruption scan, backend import, `alembic heads`, `alembic upgrade head`, pytest, audit, report existence) |
| Consumption by the final gate | Built | `scripts/audit/final_release_gate.py:REQUIRED_AUDITS` lists `pr055-database-integrity.json` |
| Categories `FOREIGN_KEYS`, `UNIQUE_CONSTRAINT`, `NULLABILITY`, `DATA_INTEGRITY` (listed in the original SPEC) | Planned | No code path emits these categories |
| FKs and indexes added outside `op.create_table` (`op.create_foreign_key`, `op.add_column`) | Planned | Not parsed by the audit (8 `create_foreign_key` calls in 5 migrations are unscanned) |
| Column-level drift (model column vs migration column, types, nullability) | Planned | Drift check compares table names only |
| Documented exemption list for platform-level tables | Planned | `tenant_exempt = {"rbac_permissions"}` is duplicated inline in two functions; the 12 Medium findings are all unlisted platform/join tables |
| Database-backed verification (`alembic upgrade head`, `alembic check`) in CI | Planned | `.github/workflows/*.yml` are manual placeholders; the generator runs these locally only |

Nothing in this table was executed. `Built` means the code was read in the working tree.

---

## Scope

- Alembic graph continuity: every `down_revision` resolves, no duplicate `revision`, exactly one head, and the head is the expected revision (`0053_mockscreen_merge` as the script stands today).
- Foreign-key inventory with `ondelete` policy for every `sa.ForeignKeyConstraint` inside `op.create_table` blocks.
- `tenant_id` coverage review on migration-created tables and on model files.
- Index coverage review for `tenant_id` and foreign-key columns.
- Unique-constraint inventory (captured into the JSON; no finding rule yet).
- Model-vs-migration drift indicator at table-name level.
- Migration-safety pattern scan.
- Focused database regression tests (static, file-based).
- JSON and Markdown audit reports under `docs/audits/`.

## Out of Scope

- Any schema change. PR-055 adds no migration; the `0052_*` and `0053_mockscreen_merge` revisions belong to the mock-screen alignment work, not to this batch.
- Runtime database inspection (`information_schema`, `pg_indexes`, row counts, orphan rows). The audit reads source files only.
- Query performance (PR-057), API contract (PR-054), authentication (PR-056), backup and restore (PR-059).
- Data migrations or backfills.

---

## Dependencies

**Upstream (what this batch inspects):**

- PR-001-foundation — `backend/app/models/base.py` (`Base`, `TimestampMixin`, naming convention), `backend/migrations/env.py`.
- PR-002 … PR-051 — the 50 feature migrations `0002_authentication.py` … `0051_release_acceptance.py` and their model files (the audit also inspects the nine `0052_*` mock-screen migrations and the merge; together they yield the 197 tables and 197 models reported).
- PR-003-tenancy — defines what "tenant-owned" means (`tenant_id` → `tenants.id`).
- PR-052-enterprise-audit — introduced `scripts/audit/` and the report conventions reused here; `scripts/audit/audit_rules.py` is shared.

**Downstream (what relies on this batch):**

- PR-060-final-release-gate — `scripts/audit/final_release_gate.py` refuses to pass without `docs/audits/pr055-database-integrity.json` and treats any `HIGH`/`CRITICAL` finding in it as blocking.
- PR-059-resilience-backup-dr — restore drills assume a single Alembic head.

---

## As-Built Implementation Map

| Artefact | Path | Notes |
| --- | --- | --- |
| Audit runner | `scripts/audit/database_integrity_audit.py` | 559 lines; stdlib + `audit_rules`; writes both reports |
| Shared rule | `scripts/audit/audit_rules.py:migration_operations` | AST walk returning line numbers of `op.<operation>(…)` inside one migration function |
| Generator / verifier | `scripts/P055.ps1` | 963 lines; rewrites README/SPEC/ACCEPTANCE, the audit script, both tests and `docs/audits/PR055-README.md`, then runs eight checks |
| Tests | `backend/tests/test_database_integrity_hardening.py` | 3 tests: merge head, runner presence, tenant scope on five PR-047…051 models |
| Tests | `backend/tests/test_recent_foreign_key_policies.py` | 2 tests: `ondelete=` and `tenant_id` + `create_index` in migrations 0047…0051 |
| Tests (shared rule) | `backend/tests/test_audit_rules.py` | `test_drop_column_is_scoped_to_the_migration_function`, `test_drop_column_on_upgrade_is_reported`, `test_no_migration_drops_a_column_on_upgrade` |
| Reports | `docs/audits/pr055-database-integrity.md`, `.json` | Generated 2026-10-03T03:07:14Z; 386 and 12 525 lines |
| Evidence note | `docs/audits/PR055-README.md` | Short (8-line) note written by the generator naming the two reports |
| Shared audit context | `docs/audits/README.md` | Documents the `drop_column` rule and the regeneration caveat |
| Models | `backend/app/models/*.py` | 217 files; 197 declare `__tablename__`; 18 two-line legacy scaffolds plus `__init__.py`, `base.py` are skipped or ignored |
| Migrations | `backend/migrations/versions/*.py` | 60 revisions: `0002` … `0051`, nine `0052_*`, `0053_mockscreen_merge` |
| Migration | none for this batch | — |
| Schemas | none | — |
| Router | none | — |
| Frontend pages / API client | none | The generator only type-checks `frontend/` and scans it for corruption patterns |

---

## Known Gaps

Audit result as committed (`docs/audits/pr055-database-integrity.md`, generated 2026-10-03T03:07:14Z, not re-run here): **PASS_WITH_REVIEW** — Critical 0, High 0, Medium 12, Low 33, Info 0. Inventory: 60 revisions, head `0053_mockscreen_merge`, 197 tables, 197 models. There are no High findings. The remediation backlog below combines the report's findings with gaps between the audit as built and the target in `SPEC.md`.

1. **12 Medium `TENANT_SCOPE` findings are undocumented platform-level exemptions.** Six tables (`users`, `auth_sessions`, `password_reset_tokens`, `permissions`, `role_permissions`, `team_members`) and their six model files are flagged for having no `tenant_id`. `users`, `auth_sessions` and `password_reset_tokens` are platform identity tables scoped by `users.id`; `permissions` is the PR-004 catalog; `role_permissions` and `team_members` are join tables scoped through `roles.tenant_id` and `teams.tenant_id`. The audit's exemption set is `{"rbac_permissions"}` only. Decide per table: add `tenant_id`, or add the table to a documented exemption list with the replacement control (as `docs/audits/README.md` does for route modules).
2. **33 Low `INDEX_COVERAGE` findings: FK columns with no explicit index.** 19 of 33 are actor columns referencing `users.id` (`user_id`, `owner_id`, `*_by_id`, `*_by_user_id`, `reviewer_user_id`, `approver_user_id`, `author_user_id`); the rest reference `shareholder_memberships` (3), `roles` (2), `entity_financial_years` (2) and one each of `compliance_items`, `documents`, `event_filing_workspaces`, `permissions`, `rbac_permissions`, `resolutions`, `share_capital_transactions`. Spread over 17 migrations (largest: `0052_documents_slice.py` 4, then `0004`, `0010`, `0013`, `0016`, `0052_mca_filing_dsc_ext` 3 each). Triage: index the columns that are filtered or joined on; the `role_permissions.role_id` finding is a false positive because the column leads `uq_role_permissions_role_permission`, which PostgreSQL backs with an index.
3. **Four SPEC categories have no rule.** `FOREIGN_KEYS`, `UNIQUE_CONSTRAINT`, `NULLABILITY` and `DATA_INTEGRITY` appear in the original SPEC but no code path emits them. Unique constraints are inventoried into the JSON (`unique_constraints`) but never evaluated; nullable FKs are not examined; there is no data-level check.
4. **The scan sees only `op.create_table` blocks.** FKs added with `op.create_foreign_key` (8 calls in `0004_users_access.py` and four `0052_*` files, all `ondelete="SET NULL"`) and columns added with `op.add_column` (8 migrations) are not inventoried, so their `ondelete` and index coverage are unchecked. The index rule also does not credit unique constraints or primary keys as coverage.
5. **Drift is table-name only.** `scan_model_migration_drift` reports a model whose `__tablename__` has no `create_table`, but not the reverse (a migrated table with no model) nor any column, type, nullability or constraint difference. `backend/migrations/env.py` sets `target_metadata = Base.metadata` with `compare_type=True`, so `alembic check` (Alembic ≥ 1.9) against a migrated database is the natural complement; it is not wired into the generator or CI.
6. **Expected head is hard-coded in three places and they disagree.** `database_integrity_audit.py` expects `0053_mockscreen_merge`; `test_database_integrity_hardening.py` asserts the same; `scripts/audit/final_release_gate.py` (lines 181–208) still checks `0051_release_acceptance -> 0050_prod_readiness`, and the embedded copy inside `scripts/P055.ps1` expects `0051_release_acceptance`. Re-running `P055.ps1` would overwrite the runner with the older version (no merge support, no `audit_rules` import) and the old head expectation — see `docs/audits/README.md`, "Regenerating the runners".
7. **The audit has no `PASS` state.** `summary()` returns `BLOCKED` when `CRITICAL + HIGH > 0` and `PASS_WITH_REVIEW` otherwise, even with zero findings. `INFO` is counted but never emitted.
8. **Model tenant detection is textual.** `scan_models` treats `"tenant_id:" in text or "tenant_id =" in text` as proof of a tenant column; a comment or relationship mentioning `tenant_id` satisfies it. An AST read of `mapped_column` names would be exact.
9. **Tests cover five migrations and five models by name.** `test_recent_foreign_key_policies.py` and `test_recent_models_have_tenant_scope` check `0047`…`0051` only; the nine `0052_*` migrations are covered solely by `test_latest_migration_exists` (parent and inclusion in the merge).
10. **No database-backed verification in CI.** `alembic heads`, `alembic upgrade head` and pytest run only when a developer runs `scripts/P055.ps1` locally; `.github/workflows/*.yml` are manual-trigger placeholders.

---

## Mock Screens

PR-055 has no screen. No folder under `specs/mockscreens/` or `specs/mockscreens/prompts/` relates to database integrity (the 24 module folders, `01-global-shell` … `24-settings`, were listed and none covers audit tooling). `frontend/src/App.tsx` and `frontend/src/app/navigation.ts` contain no route or sidebar entry for this batch.

---

## Document Index

| File | Content |
| --- | --- |
| `README.md` | This overview, status, implementation map, known gaps and remediation backlog |
| `SPEC.md` | Specification: purpose, objectives, audit categories and rules, architecture, platform-rule compliance, definition of done |
| `REQUIREMENTS.md` | Testable requirements `REQ-DBI-*` with Built / Partial / Planned status and evidence |
| `ACCEPTANCE.md` | Acceptance criteria, verification commands, evidence to capture, blank sign-off table |
| `API.md` | States that the batch adds no API and describes the API-adjacent checks the generator runs |
| `DATABASE.md` | No schema change; what the audit inspects, inventory as reported, finding categories, integrity gaps |
| `FRONTEND.md` | No screens; the frontend checks (`tsc --noEmit`, corruption scan) the generator runs |
| `BACKEND.md` | Audit runner layout, every function and what it does, severity and status logic, outputs |
| `SECURITY.md` | Tenant-isolation and migration-safety controls the audit enforces, exemptions, gaps |
| `TESTING.md` | Test inventory with each test function and its assertions, coverage gaps, planned tests, commands |
| `MIGRATION.md` | No migration for this batch; migration-graph facts the audit verified; rollback notes |
| `CHECKLIST.md` | Implementation checklist with static-review ticks and open runtime items |

---

## Related Documentation

- `../../docs/audits/pr055-database-integrity.md` — the committed Markdown report (findings in full).
- `../../docs/audits/pr055-database-integrity.json` — machine-readable report consumed by the final gate.
- `../../docs/audits/PR055-README.md` — evidence note written by the generator.
- `../../docs/audits/README.md` — shared audit rules, including the `drop_column` migration-safety rule and the regeneration caveat.
- `../../docs/audits/pr060-final-release-gate.md` — gate report that lists `pr055-database-integrity.json` as PASS.
- `../../docs/database/migrations.md`, `../../docs/database/schema-overview.md`, `../../docs/database/tenancy.md` — database reference documents.
- `../../docs/runbooks/BACKUP_RESTORE.md`, `../../docs/runbooks/DISASTER_RECOVERY.md` — backup/restore and DR runbooks (the DR runbook includes a "Validate migration head" step).
- `../../docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` — release sign-off that cites the audit reports.
- `../../SECURITY.md` — platform security policy (tenant isolation, release gate fail-closed behaviour).
- `../../CHANGELOG.md` — records the move of the audit runners to syntax-tree rules in `audit_rules.py`.
- `../PR-052-enterprise-audit/README.md`, `../PR-054-api-contract-validation/README.md`, `../PR-056-security-auth-hardening/README.md`, `../PR-057-performance-query-hardening/README.md`, `../PR-060-final-release-gate/README.md` — sibling hardening batches sharing `scripts/audit/`.
- `../PR-003-tenancy/README.md` — source of the tenant-isolation rule this audit checks.
