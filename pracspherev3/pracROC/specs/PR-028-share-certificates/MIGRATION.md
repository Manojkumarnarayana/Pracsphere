# PR-028-share-certificates — MIGRATION.md

## 1. Purpose

This document describes the Alembic migration that creates the PR-028 schema, how to apply and reverse it,
and the safety notes that go with it. The migration file was read on 2026-10-03; it was not executed.

---

## 2. Revision

| Field | Value |
|---|---|
| Revision ID | `0028_share_certificates` |
| `down_revision` (previous) | `0027_share_capital` |
| `branch_labels` | `None` |
| `depends_on` | `None` |
| File | `backend/migrations/versions/0028_share_certificates.py` |
| Docstring create date | 2026-10-01 |
| Next revision in the chain | `0029_llp_compliance` (its `down_revision` is `0028_share_certificates`) |

The chain is linear; this revision neither branches nor merges.

---

## 3. Tables created

`upgrade()` creates two tables and alters none.

| Table | Columns | Notes |
|---|---|---|
| `share_certificates` | 24 | server defaults: `certificate_type` = `ORIGINAL`, `status` = `ISSUED` |
| `share_certificate_history` | 12 | no server defaults |

Column definitions are in [DATABASE.md](DATABASE.md). `id`, `created_at` and `updated_at` have no server
default in the migration; the ORM supplies them.

Prerequisite tables (must exist before this revision runs): `tenants`, `entities`,
`share_capital_profiles`, `share_classes`, `share_capital_transactions`. The last three are created by
`0027_share_capital`.

---

## 4. Constraints and indexes created

Foreign keys:

| Table | Column | References | `ondelete` |
|---|---|---|---|
| `share_certificates` | `tenant_id` | `tenants.id` | `CASCADE` |
| `share_certificates` | `entity_id` | `entities.id` | `CASCADE` |
| `share_certificates` | `capital_profile_id` | `share_capital_profiles.id` | `CASCADE` |
| `share_certificates` | `share_class_id` | `share_classes.id` | `RESTRICT` |
| `share_certificates` | `source_transaction_id` | `share_capital_transactions.id` | `SET NULL` |
| `share_certificate_history` | `tenant_id` | `tenants.id` | `CASCADE` |
| `share_certificate_history` | `certificate_id` | `share_certificates.id` | `CASCADE` |

Unique constraint: `uq_share_certificate_tenant_entity_number` on
(`tenant_id`, `entity_id`, `certificate_number`).

Indexes (created with `op.create_index`):

```text
ix_share_certificates_tenant_id                 share_certificates (tenant_id)
ix_share_certificates_entity_id                 share_certificates (entity_id)
ix_share_certificates_capital_profile_id        share_certificates (capital_profile_id)
ix_share_certificates_share_class_id            share_certificates (share_class_id)
ix_share_certificate_history_tenant_id          share_certificate_history (tenant_id)
ix_share_certificate_history_certificate_id     share_certificate_history (certificate_id)
```

No index is created on `share_certificates.source_transaction_id` (PR-055 Low `INDEX_COVERAGE` finding).

---

## 5. Downgrade behaviour

`downgrade()` runs, in order:

```python
op.drop_table("share_certificate_history")
op.drop_table("share_certificates")
```

- The child table is dropped first, which satisfies the foreign key from history to certificates.
- Indexes and constraints are not dropped explicitly; they are removed with their tables.
- Downgrade is destructive: every certificate and history row is lost. There is no data-preserving path.

---

## 6. Commands

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic upgrade head
cd backend && python -m alembic downgrade -1
```

To target this revision exactly:

```bash
cd backend && python -m alembic upgrade 0028_share_certificates
cd backend && python -m alembic downgrade 0027_share_capital
```

`alembic downgrade -1` reverses only the latest applied revision; on a database at a later head it does not
reach `0028_share_certificates`. None of these commands was run in this review.

---

## 7. Data backfill needs

- None for this revision: both tables are new and start empty.
- Existing free-text certificate data elsewhere is not migrated: `shareholder_holdings.certificate_numbers` /
  `distinctive_numbers` (PR-010) and `share_capital_transactions.certificate_number` / `distinctive_numbers`
  (PR-027). If `share_certificates` becomes the source of truth, a later data migration must reconcile them.
- Tenants onboarding with existing paper registers need an import path for historical certificates; none exists.

---

## 8. Rollback and safety notes

1. Take a database backup before downgrading in any environment that holds real certificates
   (see `docs/runbooks/BACKUP_RESTORE.md`).
2. Do not edit `0028_share_certificates.py` after it has been applied anywhere. Every schema change in
   [DATABASE.md](DATABASE.md) section 12 must be a new revision at the head of the chain.
3. Later revisions depend on this one through the linear chain; downgrading below it requires downgrading
   every later revision first.
4. The `ON DELETE CASCADE` rules created here mean deleting a tenant, entity or capital profile removes
   certificates and history. Operational procedures must not delete those parents for tenants with issued
   certificates until the cascade is replaced.
5. `share_class_id` is `RESTRICT`: a share class that has certificates cannot be deleted.

---

## 9. Planned migrations

Not written. Proposed follow-up revisions, each to be added at the then-current head:

| Proposal | Content |
|---|---|
| index on `source_transaction_id` | closes the PR-055 finding |
| check constraints | allowed `status` / `certificate_type` values, `number_of_shares > 0` |
| replacement link and numeric distinctive ranges | supports duplicate / renewal and overlap validation |
| actor column on history | attributable audit |
| numbering-series, print-log and signatory tables | numbering and printing |
| cascade changes | `RESTRICT` instead of `CASCADE` on `entity_id` and `capital_profile_id` |
