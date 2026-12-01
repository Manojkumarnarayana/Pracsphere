# PR-044-ai-compliance-assistant — MIGRATION.md

## 1. Purpose

Describes the single Alembic migration delivered by this batch, read from
`backend/migrations/versions/0044_ai_compliance.py` (132 lines). No migration was run for this review.

---

## 2. Revision

| Field | Value |
|---|---|
| File | `backend/migrations/versions/0044_ai_compliance.py` |
| Docstring | `PR-044 AI compliance assistant`, Create Date `2026-10-02` |
| `revision` | `0044_ai_compliance` |
| `down_revision` | `0043_ai_drafting` (`backend/migrations/versions/0043_ai_drafting.py`) |
| Revised by | `0045_automation` (`down_revision = "0044_ai_compliance"`) |
| `branch_labels` / `depends_on` | `None` |

The chain is linear: `0043_ai_drafting → 0044_ai_compliance → 0045_automation`.

---

## 3. Tables created (`upgrade()`)

In order:

1. `ai_compliance_sessions` — 22 columns (`id`, `tenant_id`, `entity_id`, `title`, `module_code`, `topic`,
   `context_json`, `linked_reference_type`, `linked_reference_id`, `provider_name`, `model_name`,
   `prompt_version`, `status`, `review_status`, `owner_reference`, `reviewer_reference`, `last_message_at`,
   `reviewed_at`, `resolved_at`, `notes`, `created_at`, `updated_at`).
2. `ai_compliance_messages` — 18 columns (`id`, `tenant_id`, `session_id`, `role`, `message_text`,
   `source_references_json`, `recommended_actions_json`, `confidence_score`, `provider_name`, `model_name`,
   `prompt_version`, `review_status`, `reviewer_reference`, `reviewer_feedback`, `corrected_message_text`,
   `notes`, `created_at`, `updated_at`).
3. `ai_compliance_history` — 12 columns (`id`, `tenant_id`, `session_id`, `event_type`, `from_status`,
   `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes`, `created_at`, `updated_at`).

Server defaults: `status 'OPEN'`, `review_status 'PENDING'` (sessions and messages), `created_at` / `updated_at`
`now()`. Column types are in `DATABASE.md`. No table is altered; no data is written.

---

## 4. Constraints and indexes created

| Object | Definition |
|---|---|
| FK | `ai_compliance_sessions.tenant_id → tenants.id ON DELETE CASCADE` |
| FK | `ai_compliance_sessions.entity_id → entities.id ON DELETE SET NULL` |
| FK | `ai_compliance_messages.tenant_id → tenants.id ON DELETE CASCADE` |
| FK | `ai_compliance_messages.session_id → ai_compliance_sessions.id ON DELETE CASCADE` |
| FK | `ai_compliance_history.tenant_id → tenants.id ON DELETE CASCADE` |
| FK | `ai_compliance_history.session_id → ai_compliance_sessions.id ON DELETE CASCADE` |
| Index | `ix_ai_compliance_sessions_tenant_id` |
| Index | `ix_ai_compliance_sessions_entity_id` |
| Index | `ix_ai_compliance_sessions_status` |
| Index | `ix_ai_compliance_messages_tenant_id` |
| Index | `ix_ai_compliance_messages_session_id` |
| Index | `ix_ai_compliance_messages_review_status` |
| Index | `ix_ai_compliance_history_tenant_id` |
| Index | `ix_ai_compliance_history_session_id` |

No unique or check constraints. FK constraints are passed unnamed; names are derived from the
`NAMING_CONVENTION` in `backend/app/models/base.py` because `backend/migrations/env.py` sets
`target_metadata = Base.metadata`.

Prerequisites: `tenants` (PR-003) and `entities` (PR-006) must exist, which the linear chain guarantees.

---

## 5. Downgrade behaviour

```python
def downgrade():
    op.drop_table("ai_compliance_history")
    op.drop_table("ai_compliance_messages")
    op.drop_table("ai_compliance_sessions")
```

Children are dropped before the parent; indexes go with their tables. **All assistant sessions, messages
(including reviewed evidence) and history are lost** — back up before downgrading in any environment holding
real conversations.

---

## 6. Commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads          # expect a single head; on 2026-10-03 the working tree's head is the merge revision 0053_mockscreen_merge
cd backend && python -m alembic current
cd backend && python -m alembic downgrade 0043_ai_drafting   # removes exactly this revision's tables
cd backend && python -m alembic downgrade -1   # equivalent when 0044 is current
```

`scripts/runbackend.py` runs the upgrade before starting the API. None of these were executed here.

---

## 7. Data backfill

None required: the tables are new and the module has no predecessor data. Optional seed for demos (sessions
in each status) would be a `seed-data/` concern, not a migration.

---

## 8. Rollback and safety notes

- Idempotency: `create_table` fails if a table already exists; the migration has no `IF NOT EXISTS` guards, so a
  partially applied run must be cleaned up manually before retrying (standard Alembic behaviour; PostgreSQL
  DDL is transactional, so a failed `upgrade()` normally rolls back whole).
- Model / migration drift: the model declares no index on `status` while the migration creates
  `ix_ai_compliance_sessions_status`; `review_status` on messages likewise. Autogenerate would propose dropping
  them — keep the migration and add `index=True` to the models in a later batch.
- Forward changes needed by the target design (`SPEC.md` §5.2, `DATABASE.md` §10) would be a new revision:
  `CHECK` constraints on status / role / confidence, composite indexes, optional `actor_user_id` on history,
  and `JSONB` conversion of the three `*_json` columns (requires a cast migration with validation of existing text).
- Cascade on `tenants.id` means tenant deletion silently removes all assistant records; acceptable for
  offboarding, but tenant deletion should itself be an audited, rare operation.
