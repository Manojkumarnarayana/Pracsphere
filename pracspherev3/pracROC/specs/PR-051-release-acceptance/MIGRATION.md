# PR-051-release-acceptance — MIGRATION.md

## 1. Purpose

Describe migration `0051_release_acceptance` as written in
`backend/migrations/versions/0051_release_acceptance.py` (143 lines): what it creates, how it
downgrades, the commands to apply it, and the safety notes. The migration was not applied in this
review.

---

## 2. Revision

| Field | Value |
|---|---|
| `revision` | `0051_release_acceptance` |
| `down_revision` | `0050_prod_readiness` |
| `branch_labels` / `depends_on` | `None` |
| Docstring | `PR-051 release acceptance`, Create Date 2026-10-02 |
| Position in chain | last feature-batch migration (PR-052 … PR-060 add none), but no longer the head: nine `0052_*` mock-screen alignment migrations (`0052_access_team_fields`, `0052_clients_workspace`, `0052_compliance_xbrl_validation`, `0052_directors_txn_transfer`, `0052_documents_slice`, `0052_mca_filing_dsc_ext`, `0052_meetings_records`, `0052_settings_tenant_settings`, `0052_shell_notifications`) each have `down_revision = "0051_release_acceptance"`, and `0053_mockscreen_merge` merges them into the single head. The committed `docs/audits/pr060-final-release-gate.md` still records "Latest migration chain: 0051_release_acceptance -> 0050_prod_readiness" |

`backend/tests/test_release_gate_dependencies.py::test_latest_release_migration_exists` asserts the
file exists and contains both revision strings, as does
`backend/tests/test_integration_hardening.py::test_latest_release_migration_chain`; `backend/tests/test_database_integrity_hardening.py::test_latest_migration_exists`
asserts every `0052_*` file revises `0051_release_acceptance` and is merged by `0053_mockscreen_merge`.

---

## 3. Tables created (in order)

1. `release_acceptances`
2. `release_acceptance_criteria`
3. `release_acceptance_decisions`
4. `release_acceptance_evidence`
5. `release_acceptance_history`

No table is altered. Column definitions match the models (see `DATABASE.md`); every table has
`created_at` / `updated_at` `TIMESTAMPTZ NOT NULL server_default now()`.

---

## 4. Constraints and indexes created

| Object | Name | Definition |
|---|---|---|
| Unique | `uq_release_acceptance_tenant_code` | `release_acceptances (tenant_id, acceptance_code)` |
| FK | unnamed | `*.tenant_id → tenants.id ON DELETE CASCADE` on all five tables |
| FK | unnamed | `*.acceptance_id → release_acceptances.id ON DELETE CASCADE` on criteria, decisions, evidence |
| Index | `ix_release_acceptances_tenant_id` | `release_acceptances (tenant_id)` |
| Index | `ix_release_acceptances_status` | `release_acceptances (status)` — not declared on the model |
| Index | `ix_release_acceptance_criteria_tenant_id` | `(tenant_id)` |
| Index | `ix_release_acceptance_criteria_acceptance_id` | `(acceptance_id)` |
| Index | `ix_release_acceptance_criteria_status` | `(status)` — not declared on the model |
| Index | `ix_release_acceptance_decisions_tenant_id` | `(tenant_id)` |
| Index | `ix_release_acceptance_decisions_acceptance_id` | `(acceptance_id)` |
| Index | `ix_release_acceptance_evidence_tenant_id` | `(tenant_id)` |
| Index | `ix_release_acceptance_evidence_acceptance_id` | `(acceptance_id)` |
| Index | `ix_release_acceptance_history_tenant_id` | `(tenant_id)` |

Server defaults: `release_acceptances.status 'DRAFT'`, `release_acceptance_criteria.status
'NOT_TESTED'`, `release_acceptance_criteria.required 'YES'`,
`release_acceptance_decisions.decision_status 'PENDING'`. Primary keys are declared inline
(`primary_key=True`) and take the convention name `pk_<table>` only if the environment's MetaData
applies the convention; otherwise PostgreSQL's default `<table>_pkey`.

---

## 5. Downgrade behaviour

```python
def downgrade():
    op.drop_table("release_acceptance_history")
    op.drop_table("release_acceptance_evidence")
    op.drop_table("release_acceptance_decisions")
    op.drop_table("release_acceptance_criteria")
    op.drop_table("release_acceptances")
```

Children are dropped before the parent, so FK order is respected. Indexes fall with their tables.
Downgrade destroys all acceptance records, criteria, decisions, evidence references and history for
every tenant; it is not reversible without a backup.

---

## 6. Commands

```bash
cd backend && python -m alembic heads          # expect a single head: 0053_mockscreen_merge (working tree at review time)
cd backend && python -m alembic current
cd backend && python -m alembic upgrade head
# Destructive; disposable database only. Reverts 0053_mockscreen_merge and the nine 0052_* first.
cd backend && python -m alembic downgrade 0050_prod_readiness
cd backend && python -m alembic upgrade head
```

Connection settings come from `backend/app/core/config.py` / `../.env` (PostgreSQL on
127.0.0.1:5436 in the dev compose files). Not executed in this review.

---

## 7. Data backfill

None required: the migration only creates empty tables. No seed data exists for the module
(`backend/scripts/seed.py` is a placeholder). Tenants gain acceptance records only through the API.

---

## 8. Rollback and safety notes

- Upgrade is additive and safe to run on a live database; it takes no locks on existing tables
  other than the FK reference to `tenants`.
- Downgrade deletes evidence-bearing tables. Take a backup first (`docs/runbooks/BACKUP_RESTORE.md`)
  and record the decision, since release-acceptance rows are themselves release evidence.
- Index drift: the two `status` indexes are migration-only. A future `alembic revision --autogenerate`
  would propose dropping them; either add `index=True` to the model columns or accept the drift
  consciously before generating further migrations (the `0052_*` revisions mention
  `release_acceptance` only in their `Revises` / `down_revision` lines and do not alter these tables).
- FK constraint names are not set explicitly; if a later migration must drop or alter them, read the
  actual names from `information_schema.table_constraints` first.
- Any lifecycle work (`acceptance_id` on history, user-id FKs, CHECK constraints, pagination indexes)
  must arrive as a new revision on top of the current head (`0053_mockscreen_merge` at review time),
  never by editing this file.
- Because nine later revisions depend on `0051_release_acceptance`, `alembic downgrade -1` from head
  no longer reaches this migration; downgrading it means first reverting every `0052_*` branch and
  the merge.
