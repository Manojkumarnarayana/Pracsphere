# PR-055-database-integrity — MIGRATION.md

## 1. Purpose

Record the migration position of **PR-055 — Database Integrity & Migration Hardening**. The batch ships **no Alembic revision**. It audits the revisions that exist, so this document describes the migration graph as the audit saw it in the committed report (generated 2026-10-03T03:07:14Z), the checks applied, the commands the release owner runs, and rollback notes. Static review of the working tree on 2026-10-03; no `alembic` command was executed.

---

## 2. Revision for this batch

| Field | Value |
| --- | --- |
| Revision ID | none |
| `down_revision` | none |
| File | none under `backend/migrations/versions/` is owned by PR-055 |
| Reason | The batch changes no schema. Its deliverables are `scripts/audit/database_integrity_audit.py`, two tests and two reports. |

`scripts/P055.ps1` writes nothing under `backend/migrations/` and does not call `alembic revision`.

---

## 3. Migration graph as audited

| Fact | Value | Source |
| --- | --- | --- |
| Revision files | 60 | `backend/migrations/versions/*.py` (`0002_authentication.py` … `0053_mockscreen_merge.py`; there is no `0001`) |
| Linear chain | `0002_authentication` → … → `0051_release_acceptance` | each file's `down_revision` |
| Branch point | `0051_release_acceptance` has nine children: `0052_access_team_fields`, `0052_clients_workspace`, `0052_compliance_xbrl_validation`, `0052_directors_txn_transfer`, `0052_documents_slice`, `0052_mca_filing_dsc_ext`, `0052_meetings_records`, `0052_settings_tenant_settings`, `0052_shell_notifications` | each `0052_*` file: `down_revision = "0051_release_acceptance"` |
| Merge | `0053_mockscreen_merge` with `down_revision` = tuple of the nine `0052_*` IDs; `upgrade()` and `downgrade()` are `pass` | `0053_mockscreen_merge.py` |
| Heads | exactly one: `0053_mockscreen_merge` | report `migration_graph.heads`; expected by `scan_migration_graph` |
| Duplicate revisions / missing parents | none | zero `MIGRATION_GRAPH` findings |

```text
0002 ─ 0003 ─ … ─ 0050 ─ 0051_release_acceptance
                              ├─ 0052_access_team_fields ──────────┐
                              ├─ 0052_clients_workspace ───────────┤
                              ├─ 0052_compliance_xbrl_validation ──┤
                              ├─ 0052_directors_txn_transfer ──────┤
                              ├─ 0052_documents_slice ─────────────┼─ 0053_mockscreen_merge (head)
                              ├─ 0052_mca_filing_dsc_ext ──────────┤
                              ├─ 0052_meetings_records ────────────┤
                              ├─ 0052_settings_tenant_settings ────┤
                              └─ 0052_shell_notifications ─────────┘
```

Note on expectations: the audit and `backend/tests/test_database_integrity_hardening.py` expect the head `0053_mockscreen_merge`; `scripts/audit/final_release_gate.py` (lines 181–208) still checks that `0051_release_acceptance.py` exists with `down_revision = "0050_prod_readiness"` and reports "Latest migration chain: 0051_release_acceptance -> 0050_prod_readiness". The committed PR-060 report (generated 2026-10-03T08:47:52Z) still prints "PASS - Latest migration chain: 0051_release_acceptance -> 0050_prod_readiness", because that check only confirms the 0051 file and does not look at the head. Aligning the gate is a cross-batch item.

---

## 4. Tables created / altered by this batch

None.

## 5. Constraints and indexes created by this batch

None.

---

## 6. Migration-safety checks applied to the existing revisions

| Check | Mechanism | Result as committed |
| --- | --- | --- |
| `op.drop_column` inside `upgrade()` | `audit_rules.migration_operations(text, "drop_column", "upgrade")` (AST) | 0 findings; the 8 files containing `drop_column` (`0004_users_access.py` and seven `0052_*` files) use it only in `downgrade()` to reverse `add_column` |
| `op.execute(` | regex, whole file | 0 findings (no migration executes raw SQL) |
| `op.alter_column(… nullable=False` | regex, whole file | 0 findings (no migration uses `alter_column`) |
| `risk_patterns` per file | `migration_safety[]` in JSON | all 60 arrays empty |

Not checked: `op.drop_table` in `upgrade()`, type-narrowing `alter_column`, `op.drop_index` / `op.drop_constraint` in `upgrade()`, data backfills.

---

## 7. Downgrade behaviour

Not applicable to PR-055 (no revision). For the audited graph: `0053_mockscreen_merge.downgrade()` is a no-op; downgrading past it requires Alembic to walk each `0052_*` branch's `downgrade()`, which drop the indexes, constraints and columns those branches added (for example `0052_access_team_fields.downgrade()` drops `ix_team_members_membership_id`, `ix_team_members_team_id`, `ix_teams_manager_membership_id`, the FK `fk_teams_manager_membership_id_tenant_memberships`, then columns `teams.is_active` and `teams.manager_membership_id`). Those downgrades are data-losing for the added columns; that is expected and is why the audit allows `drop_column` in `downgrade()`.

---

## 8. Commands

Not executed in this review. Run from `backend/` with a `DATABASE_URL` that points at a disposable database (dev compose publishes PostgreSQL on `127.0.0.1:5436`).

```bash
python -m alembic heads            # expect exactly one line: 0053_mockscreen_merge (head)
python -m alembic current          # revision applied to the target database
python -m alembic upgrade head     # apply the full chain, including the nine 0052_* branches and the merge
python -m alembic downgrade -1     # from the merge, steps back onto the nine-branch state (merge downgrade is a no-op)
python -m alembic history --verbose | head -60
```

Optional complement (not wired into any script): `python -m alembic check` — compares `Base.metadata` (`backend/migrations/env.py` sets `target_metadata = Base.metadata`, `compare_type=True`) with the migrated database and fails if autogenerate would emit operations. This is the column-level drift check the audit does not perform. Requires Alembic ≥ 1.9; `backend/requirements.txt` lists `alembic` unpinned, so the installed version decides.

Then regenerate the report so it reflects the migrated tree:

```bash
python scripts/audit/database_integrity_audit.py
```

---

## 9. Data backfill needs

None for PR-055. Of the audited branches, `0052_access_team_fields` adds `teams.is_active` with `server_default=sa.true()`, so existing rows need no backfill; the other `add_column` migrations were not reviewed column by column here.

---

## 10. Rollback and safety notes

1. PR-055 can be reverted by deleting the runner, the two tests and the two reports; no schema state changes. Removing the report breaks `scripts/audit/final_release_gate.py` (`REQUIRED_AUDITS`), which then reports the batch missing and blocks.
2. Adding any new migration moves the head and makes the audit report HIGH ("Latest migration head is not the mock-screen merge (0053)") until the string in `scan_migration_graph` and the assertion in `test_latest_migration_exists` are updated. Treat those two edits as part of every migration pull request until a shared constant exists (**Planned**).
3. Never create a second head: parallel feature branches must either rebase onto the current head or add a merge revision like `0053_mockscreen_merge`. The audit flags a second head HIGH and the gate blocks.
4. Do not re-run `scripts/P055.ps1` to "refresh" the report; it overwrites the runner with an older version that expects head `0051` (see `BACKEND.md` §9). Run the runner directly.
5. `alembic downgrade` below `0051_release_acceptance` is a multi-table data loss event; follow `docs/runbooks/BACKUP_RESTORE.md` before any downgrade on a shared environment.
