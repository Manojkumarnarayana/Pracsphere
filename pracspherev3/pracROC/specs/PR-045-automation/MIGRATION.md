# PR-045-automation — MIGRATION.md

## 1. Purpose

Reference for the Alembic migration that creates the automation schema, read from
`backend/migrations/versions/0045_automation.py` on 2026-10-03. States what `upgrade()` and `downgrade()`
do, how to run them, and the safety considerations. No migration was applied in this review.

---

## 2. Revision

| Field | Value |
| --- | --- |
| File | `backend/migrations/versions/0045_automation.py` |
| Docstring | `PR-045 automation` · `Create Date: 2026-10-02` |
| `revision` | `"0045_automation"` |
| `down_revision` | `"0044_ai_compliance"` |
| `branch_labels` / `depends_on` | `None` / `None` |
| Revised by | `0046_integrations` (`down_revision = "0045_automation"`) |
| Position | 44th migration in the chain `0002_authentication` … `0051_release_acceptance` (there is no `0001`), which is linear up to `0051`; on 2026-10-03 the working tree also holds nine `0052_*` branch revisions off `0051` merged into one head by `0053_mockscreen_merge` (dated 2026-10-03). None of them touches the automation tables. |

The previous stub recorded only "Revision: 0045_automation / Previous: 0044_ai_compliance"; both values are
confirmed against the file.

---

## 3. `upgrade()` — Objects Created (in order)

### 3.1 Table `automation_rules`

23 columns (`id`, `tenant_id`, `entity_id`, `rule_code`, `rule_name`, `description`, `module_code`,
`trigger_type`, `action_type`, `trigger_config_json`, `action_config_json`, `schedule_expression`, `timezone`,
`linked_reference_type`, `linked_reference_id`, `status`, `enabled`, `last_run_at`, `next_run_at`,
`owner_reference`, `notes`, `created_at`, `updated_at`). Server defaults: `status = 'DRAFT'`,
`enabled = false`, `created_at` / `updated_at = now()`.

Constraints: PK `id`; `ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE")`;
`ForeignKeyConstraint(["entity_id"], ["entities.id"], ondelete="SET NULL")`;
`UniqueConstraint("tenant_id", "rule_code", name="uq_automation_rule_tenant_code")`.

Indexes: `ix_automation_rules_tenant_id`, `ix_automation_rules_entity_id`, `ix_automation_rules_status`,
`ix_automation_rules_enabled`.

### 3.2 Table `automation_runs`

18 columns (`id`, `tenant_id`, `rule_id`, `run_source`, `status`, `triggered_at`, `started_at`,
`completed_at`, `input_payload_json`, `output_payload_json`, `attempt_number`, `retry_count`, `error_code`,
`error_message`, `external_reference`, `notes`, `created_at`, `updated_at`). Server defaults:
`run_source = 'SYSTEM'`, `status = 'PENDING'`, `attempt_number = 1`, `retry_count = 0`, timestamps `now()`.

Constraints: PK `id`; FK `tenant_id → tenants.id` CASCADE; FK `rule_id → automation_rules.id` CASCADE.

Indexes: `ix_automation_runs_tenant_id`, `ix_automation_runs_rule_id`, `ix_automation_runs_status`.

### 3.3 Table `automation_history`

12 columns (`id`, `tenant_id`, `rule_id`, `event_type`, `from_status`, `to_status`, `event_at`,
`related_reference_type`, `related_reference_id`, `notes`, `created_at`, `updated_at`). Timestamps `now()`.

Constraints: PK `id`; FK `tenant_id → tenants.id` CASCADE; FK `rule_id → automation_rules.id` CASCADE.

Indexes: `ix_automation_history_tenant_id`, `ix_automation_history_rule_id`.

### 3.4 Not touched

No existing table is altered; no data is written; no enum types are created (all vocabulary columns are
`VARCHAR`). Dependencies: `tenants` (`0003_multitenancy`) and `entities` (`0006_entity_master`) must exist —
guaranteed by the chain.

---

## 4. `downgrade()`

```python
def downgrade():
    op.drop_table("automation_history")
    op.drop_table("automation_runs")
    op.drop_table("automation_rules")
```

Child tables first, then the parent; indexes and constraints go with their tables. Downgrade **destroys
every rule, run and history row** — there is no archive step. Because `0046_integrations` revises this
revision, downgrading past `0045_automation` requires downgrading everything after it first
(`0053_mockscreen_merge`, the nine `0052_*` revisions, then `0051` … `0046`).

---

## 5. Model / Migration Consistency

| Aspect | Model | Migration | Note |
| --- | --- | --- | --- |
| Columns, types, lengths, nullability | as listed | identical | verified column by column |
| `uq_automation_rule_tenant_code` | `__table_args__` | `UniqueConstraint` | identical |
| FKs and `ondelete` | identical | identical | |
| `ix_*_tenant_id`, `ix_automation_rules_entity_id`, `ix_*_rule_id` | `index=True` | `op.create_index` | identical |
| `ix_automation_rules_status`, `ix_automation_rules_enabled`, `ix_automation_runs_status` | **not declared** | created | autogenerate would propose dropping them |
| Defaults | Python-side (`default=`) | `server_default` | rows inserted outside the ORM get the server defaults; ORM rows get the Python values |
| `created_at` / `updated_at` | `datetime.utcnow` (naive) | `now()` | platform-wide pattern |

`docs/audits/pr055-database-integrity.json` lists the file under `migration_safety` with
`"risk_patterns": []` and inventories the three tables and nine indexes exactly as above.

---

## 6. Commands

```bash
cd backend && python -m alembic heads                 # expect a single head (0053_mockscreen_merge on 2026-10-03)
cd backend && python -m alembic current
cd backend && python -m alembic upgrade head
cd backend && python -m alembic downgrade -1          # only when current == 0045_automation
cd backend && python -m alembic downgrade 0044_ai_compliance
cd backend && python -m alembic upgrade head
```

`scripts/runbackend.py` runs `alembic upgrade head` before starting uvicorn; `scripts/P045.ps1` ran
`alembic upgrade head` and `pytest tests/test_automation_models.py` as its verification step when the
batch was generated (the script must not be re-run).

---

## 7. Data Backfill

None required. All three tables start empty; no existing module data is migrated into them.

Future increments that will need data migrations (none written):

- Converting `trigger_config_json` / `action_config_json` from `TEXT` to `JSONB` with a `config_version`
  column — requires validating every stored string first and quarantining invalid ones.
- Adding `created_by` / `updated_by` / `actor_user_id` — backfill with `NULL` or a system user.
- Adding check constraints on vocabulary columns — requires normalising any stored off-vocabulary values
  first (none are expected while the UI cannot write).

---

## 8. Rollback and Safety Notes

- Forward migration is additive and safe to run on a live database; it takes only metadata locks on new
  tables.
- Rollback is destructive. Before `downgrade`, export the three tables (`pg_dump -t automation_rules
  -t automation_runs -t automation_history`) if any rule has been configured; runs and history are
  evidence of what the system did and must not be lost once an engine exists.
- `ON DELETE CASCADE` from `tenants` means deleting a tenant row removes all its automation data; the
  platform has no tenant hard-delete route, but the behaviour should be considered when one is added.
- No long-running statements, no table rewrites, no enum changes (static reading of the file; runtime was
  not measured).
- Not applied, not timed and not downgraded in this review.
