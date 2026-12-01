# PR-022-srn-challan-ack — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration of **PR-022 — SRN / Challan / Acknowledgement**, what it creates, how it reverts, and what to check before running it. The migration file was read; it was not executed.

---

## 2. Revision

| Field | Value |
|---|---|
| File | `backend/migrations/versions/0022_srn_challan_ack.py` |
| `revision` | `0022_srn_challan_ack` |
| `down_revision` | `0021_filing_register` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| Create date (docstring) | 2026-10-01 |
| Next revision in the chain | `0023_dsc` (`down_revision = "0022_srn_challan_ack"`) |

The revision id is 21 characters, within Alembic's 32-character limit for the `alembic_version` column.

---

## 3. Tables created

### `filing_references`

Columns in migration order: `id`, `tenant_id`, `filing_id`, `reference_type`, `srn`, `challan_number`, `acknowledgement_number`, `payment_status`, `filing_status`, `approval_status`, `amount_due`, `amount_paid`, `submitted_at`, `paid_at`, `acknowledged_at`, `approved_at`, `resubmission_due_at`, `portal_reference`, `response_code`, `reason`, `notes`, `created_at`, `updated_at`.

Server defaults: `reference_type = 'PRIMARY'`, `payment_status = 'NOT_APPLICABLE'`, `filing_status = 'SUBMITTED'`, `approval_status = 'PENDING'`. `created_at` and `updated_at` are `NOT NULL` without a server default (the ORM supplies them).

### `filing_reference_history`

Columns: `id`, `tenant_id`, `filing_reference_id`, `event_type`, `from_status`, `to_status`, `event_at`, `srn`, `challan_number`, `acknowledgement_number`, `notes`, `created_at`, `updated_at`. No server defaults.

Column types match the models exactly (see [DATABASE.md](DATABASE.md)).

---

## 4. Constraints and indexes created

| Object | Definition |
|---|---|
| Primary key | `filing_references.id`, `filing_reference_history.id` |
| Foreign key | `filing_references.tenant_id -> tenants.id ON DELETE CASCADE` |
| Foreign key | `filing_references.filing_id -> filing_register.id ON DELETE CASCADE` |
| Foreign key | `filing_reference_history.tenant_id -> tenants.id ON DELETE CASCADE` |
| Foreign key | `filing_reference_history.filing_reference_id -> filing_references.id ON DELETE CASCADE` |
| Index | `ix_filing_references_tenant_id (tenant_id)` |
| Index | `ix_filing_references_filing_id (filing_id)` |
| Index | `ix_filing_references_srn (srn)` |
| Index | `ix_filing_reference_history_tenant_id (tenant_id)` |
| Index | `ix_filing_reference_history_reference_id (filing_reference_id)` |

No unique or check constraints. Foreign keys are declared with `sa.ForeignKeyConstraint` without a `name`; the resulting names depend on whether the naming convention in `backend/app/models/base.py` is applied through `target_metadata` in `backend/migrations/env.py` (it is passed there) — not verified against a database.

Note the index name `ix_filing_reference_history_reference_id`: the model's `index=True` under the project naming convention would produce `ix_filing_reference_history_filing_reference_id`. An autogenerate comparison may flag this; it does not affect correctness.

---

## 5. Tables altered

None. `filing_register` (PR-021) already holds `srn`, `challan_number` and `acknowledgement_number`; this migration does not touch it.

---

## 6. Downgrade behaviour

```python
def downgrade():
    op.drop_table("filing_reference_history")
    op.drop_table("filing_references")
```

Child table first, then parent, so foreign keys do not block the drop. Indexes are removed with their tables. All reference and history rows are destroyed; there is no data export step.

---

## 7. Commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic current
cd backend && python -m alembic downgrade -1      # from 0022_srn_challan_ack back to 0021_filing_register
```

None of these was run for this document.

**Chain state on 2026-10-03.** The working tree contains nine `0052_*` revision files (for example `0052_mca_filing_dsc_ext`, `0052_documents_slice`, `0052_clients_workspace`), each with `down_revision = "0051_release_acceptance"`, and a merge revision `0053_mockscreen_merge` whose `down_revision` is the tuple of all nine, with empty `upgrade()` / `downgrade()`. Read statically, that gives a single head; `alembic heads` was not run. This is in-flight work outside PR-022; PR-022's own revision is linear and unaffected.

---

## 8. Data backfill

None required. The tables start empty. Existing `filing_register` rows that already carry an SRN are not back-filled into `filing_references`; a reference exists only when created through the API. Reports that read `filing_references` therefore miss filings recorded before this batch, unless a one-off backfill (`Planned`, not written) creates a `PRIMARY` reference per filing with a non-empty `srn`.

---

## 9. Related later migration

`0052_mca_filing_dsc_ext` (read on 2026-10-03, in-flight) creates `filing_resubmission_issues` (ROC remarks per filing, with `resolved_by_user_id -> users.id`) and `dsc_usage_logs`, both with `filing_id -> filing_register.id`. It does not alter the PR-022 tables. Resubmission-issue handling is described in [BACKEND.md](BACKEND.md) section 8.

---

## 10. Rollback and safety notes

- Upgrade is additive: two new tables, no data change, no lock on existing tables beyond the foreign-key validation against `tenants` and `filing_register`.
- Downgrade deletes filing evidence. In any environment that holds real filings, take a backup of both tables before `downgrade -1`, and treat the downgrade as a last resort rather than a routine rollback.
- The cascade from `filing_register` and `tenants` means operational deletes of those rows also remove evidence; see [DATABASE.md](DATABASE.md) section 9.
- Future changes that this spec requires (database-level write-once protection, actor columns, document links, `RESTRICT` foreign keys, unique SRN per tenant) must each arrive as a new revision; this file must not be edited after it has been applied anywhere.
