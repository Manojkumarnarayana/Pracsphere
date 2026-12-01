# PR-001-foundation — MIGRATION.md

## 1. Purpose

This document defines the database migration strategy for **PR-001 — Foundation** of **PracROC**.

All schema changes must be version-controlled, repeatable, reviewable, and deployable through migrations.

Manual production schema changes must not be used as a substitute for migration files.

**PR-001 has no migration.** It creates no table, so it has no revision file. Its contribution is the Alembic configuration that every later revision runs under.

---

## 2. Migration Technology

Preferred migration framework:

- Alembic
- SQLAlchemy
- PostgreSQL

Expected backend structure in the earlier draft (recommendation, **not built**):

```text
backend/
├── alembic/
│   ├── versions/
│   ├── env.py
│   └── script.py.mako
├── alembic.ini
└── app/
```

As built:

```text
backend/
├── alembic.ini                 script_location = migrations, prepend_sys_path = .
├── migrations/
│   ├── env.py                  64 lines
│   ├── script.py.mako          empty (2 bytes)
│   └── versions/
│       ├── 0002_authentication.py      first revision, down_revision = None (PR-002)
│       ├── …
│       ├── 0051_release_acceptance.py  last revision of the linear chain (PR-051)
│       ├── 0052_*.py                   nine revisions, each with down_revision = 0051_release_acceptance
│       └── 0053_mockscreen_merge.py    merge revision whose down_revision is the tuple of the nine 0052_* ids
└── app/models/__init__.py      imports every model so Base.metadata is complete
```

The chain is linear from `0002` to `0051`. After the foundation batch, nine parallel `0052_*` revisions (`access_team_fields`, `clients_workspace`, `compliance_xbrl_validation`, `directors_txn_transfer`, `documents_slice`, `mca_filing_dsc_ext`, `meetings_records`, `settings_tenant_settings`, `shell_notifications`) were added and joined by the merge revision `0053_mockscreen_merge`, so the file graph has one head again. None of them belongs to PR-001.

---

## 3. Revision

| Item | Value |
| --- | --- |
| Revision ID | none for PR-001 |
| `down_revision` | not applicable |
| File path | none |
| First revision in the chain | `0002_authentication` in `backend/migrations/versions/0002_authentication.py`, `down_revision = None` |
| Why there is no `0001` | The generator script `scripts/PR001.ps1` states "No domain migration is required yet"; numbering follows the batch number, so the first schema batch (PR-002) is `0002` |

---

## 4. Tables, Constraints and Indexes

| Created or altered by PR-001 | |
| --- | --- |
| Tables | none |
| Constraints | none |
| Indexes | none |

The only database object the foundation code touches is Alembic's bookkeeping table, described in section 5.

---

## 5. Alembic Environment As Built

`backend/alembic.ini`

- `script_location = migrations`, `prepend_sys_path = .` (so `app` is importable when Alembic runs from `backend/`).
- No `sqlalchemy.url`; the URL is injected by `env.py`.
- Logging: root and `sqlalchemy.engine` at `WARN`, `alembic` at `INFO`, console handler on `stderr`.

`backend/migrations/env.py`

| Step | Behaviour |
| --- | --- |
| URL | `config.set_main_option("sqlalchemy.url", settings.database_url)` — the same `DATABASE_URL` the application uses |
| Metadata | `target_metadata = Base.metadata` from `app.models` |
| Offline mode | `run_migrations_offline()` configures with the URL, `literal_binds=True`, `compare_type=True` |
| Online mode | `run_migrations_online()` builds an engine with `pool.NullPool` |
| Version table | Before migrating, runs `CREATE TABLE IF NOT EXISTS alembic_version (version_num varchar(255) NOT NULL, CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))`, then `ALTER TABLE alembic_version ALTER COLUMN version_num TYPE varchar(255)`, then commits. Reason given in the file: Alembic's default column is `varchar(32)` and the descriptive revision IDs can be longer |
| Comparison | `compare_type=True` so autogenerate reports column type changes |

Part B (B.6) requires revision IDs of 32 characters or fewer; the built chain does not meet that rule (`0015_compliance_calendar_reminders` is 34 characters) and relies on this widening instead.

Because `env.py` imports `app.core.config`, the configuration guard also applies to migrations: outside local environments Alembic refuses to run with development-default secrets.

---

## 6. Downgrade Behaviour

Not applicable: there is no `downgrade()` for PR-001. Downgrading the whole chain to base removes the tables of PR-002 onward and leaves an empty `alembic_version` table (width `varchar(255)`), which `env.py` created outside any revision.

---

## 7. Commands

Run from `backend/` with the virtual environment active. None of these was executed in this review.

```bash
cd backend && python -m alembic heads
cd backend && python -m alembic current
cd backend && python -m alembic history
cd backend && python -m alembic upgrade head
cd backend && python -m alembic downgrade -1
```

`scripts/runbackend.py` runs `alembic upgrade head`, then `pytest`, then `uvicorn app.main:app --reload`; pass `--skip-tests` to skip the test step.

---

## 8. Data Backfill

None. PR-001 holds no data.

---

## 9. Rules for Later Revisions

1. One revision per schema change, with a working `downgrade()`.
2. Keep a single head; rebase a revision rather than merging heads. (The working tree already departs from this: `0053_mockscreen_merge` merges nine `0052_*` heads.)
3. Name constraints and indexes explicitly, following `NAMING_CONVENTION` in `backend/app/models/base.py`.
4. Add `tenant_id` and its index to every tenant-owned table.
5. Never edit a revision that has been applied to a shared environment; add a new one.
6. Never call `Base.metadata.create_all()`; no such call exists in `backend/app`, `backend/scripts` or `backend/migrations`.

---

## 10. Rollback and Safety Notes

- The `ALTER TABLE alembic_version …` statement runs on every online invocation. It is idempotent, and it needs `ALTER` privilege on that table each time, including for read-only commands such as `alembic current`.
- The version-table statements are committed before the migration transaction starts, so they persist even if the migration fails.
- Offline mode (`--sql`) does not include the version-table widening; a script generated offline relies on Alembic's own default version table.
- Take a database backup before any production upgrade; see [docs/runbooks/BACKUP_RESTORE.md](../../docs/runbooks/BACKUP_RESTORE.md).

---

## 11. Gaps

| Gap | Status |
| --- | --- |
| `migrations/script.py.mako` is empty, so `alembic revision` and `--autogenerate` cannot render a revision file | Planned |
| No CI job checks for a single head or applies the chain to an empty database (`.github/workflows/migrations.yml` is a placeholder) | Planned |
| No automated upgrade / downgrade round-trip test | Planned |
| No documented baseline for environments created before the version-table widening | Planned |

Related: [DATABASE.md](DATABASE.md), [docs/database/migrations.md](../../docs/database/migrations.md).

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This document defines the migration strategy, rules, safety requirements, verification steps, rollback expectations, deployment sequencing, and database-change governance for PR-001 — Foundation of PracROC.

All schema changes introduced by PR-001 and all future PracROC modules must follow this migration standard.

### B.2 Migration Goals

The migration framework must ensure:

- reproducible schema changes
- version-controlled database evolution
- safe production deployment
- fresh database bootstrap
- controlled rollback/recovery
- tenant-safe changes
- auditable migration history
- CI validation
- zero manual schema drift
- compatibility with rolling deployments where practical

### B.3 Migration Tool

For the Python/SQLAlchemy backend, use:

Alembic

Required files should include:

```text
backend/alembic.ini
backend/migrations/
backend/migrations/env.py
backend/migrations/versions/
```

Equivalent paths are acceptable if documented.

### B.4 Core Rule

Every database schema change must be represented by a migration.

This includes:

- creating tables
- dropping tables
- adding columns
- dropping columns
- changing column types
- changing nullability
- adding indexes
- dropping indexes
- adding constraints
- dropping constraints
- creating PostgreSQL extensions
- creating views
- modifying views
- creating materialized views
- adding reference data required for schema correctness

### B.5 Manual Schema Changes

Production schema changes must not be performed manually except during an approved emergency.

If emergency SQL is executed:

1. record the exact SQL
2. record the reason
3. record date/time and operator
4. create an equivalent migration immediately
5. reconcile schema history
6. verify no drift remains

### B.6 Alembic Revision ID Rule

PracROC requirement:

Alembic revision IDs must be 32 characters or fewer.

Every generated revision must be checked before commit.

Example:

revision = "pr001_foundation_001"

Avoid long autogenerated identifiers if they violate repository constraints.

### B.7 Migration Naming

Migration filenames should be descriptive.

Recommended:

```text
20261002_001_create_foundation_tables.py
20261002_002_add_audit_indexes.py
```

The filename may be descriptive while the internal revision ID remains <= 32 characters.

### B.8 Migration Structure

Each migration must contain:

```text
def upgrade():
    ...

def downgrade():
    ...
```

If downgrade is intentionally unsupported, the migration must clearly document why.

### B.9 Upgrade Requirements

upgrade() must:

- make only intended changes
- be deterministic
- avoid environment-specific assumptions
- avoid hard-coded local paths
- avoid dependency on developer-only files
- avoid hidden network calls
- preserve existing data where required
- consider production lock impact

### B.10 Downgrade Requirements

downgrade() should reverse the migration where safely possible.

If irreversible:

- raise an explicit error or document limitation
- provide recovery guidance
- do not provide a fake unsafe downgrade

### B.11 Fresh Database Requirement

A completely empty database must be able to reach current schema using:

```text
alembic upgrade head
```

No manual pre-creation of application tables should be required.

### B.12 Repeat Upgrade Requirement

Running:

```text
alembic upgrade head
```

again after reaching head must not corrupt the database.

### B.13 Single Head Requirement

The migration tree should have one expected head.

CI should detect unexpected multiple heads.

Check with:

```text
alembic heads
```

### B.14 Current Revision

Current database revision should be inspectable with:

```text
alembic current
```

### B.15 Migration History

Migration history should be inspectable with:

```text
alembic history
```

### B.16 Creating Migrations

Recommended command:

```text
alembic revision --autogenerate -m "description"
```

Autogenerated migrations must always be reviewed manually.

### B.17 Autogenerate Review

Review every generated migration for:

- accidental table drops
- accidental column drops
- false rename detection
- incorrect type changes
- missing indexes
- missing constraints
- unexpected nullable changes
- bad defaults
- unsafe backfills
- extension changes
- duplicate operations

### B.18 Destructive Change Policy

The following are destructive and require explicit review:

- DROP TABLE
- DROP COLUMN
- type narrowing
- reducing length
- changing nullable to non-null
- replacing identifiers
- deleting reference data
- removing enum values
- rewriting large tables

### B.19 Expand-and-Contract Pattern

For risky production changes, use:

1. expand schema
2. deploy compatible code
3. backfill data
4. switch reads/writes
5. verify
6. remove old schema in later migration

Do not combine incompatible application cutover and destructive DB change into one unsafe deployment unless required.

### B.20 Adding Non-Nullable Columns

For existing populated tables:

Preferred sequence:

1. add nullable column
2. deploy compatible code
3. backfill
4. validate backfill
5. add default if appropriate
6. set NOT NULL

Avoid adding expensive non-null columns with table-wide rewrite without review.

### B.21 Column Renames

For high-risk production tables, prefer compatibility migration:

```text
old_column
new_column
```

with dual-read/write or staged migration if required.

### B.22 Type Changes

Before type change, verify:

- all existing values are convertible
- index/constraint impact
- locking behavior
- ORM compatibility
- rollback strategy

### B.23 Large Backfills

Large data backfills should:

- run in batches
- be resumable
- be idempotent
- record progress
- avoid long transactions
- avoid long table locks
- preserve tenant boundaries

### B.24 Data Migration Scripts

Large backfills may be separate controlled scripts rather than heavy Alembic transactions.

If separated:

- version the script
- link it to the schema migration
- document execution order
- verify completion before subsequent destructive steps

### B.25 Transaction Safety

Migrations should use transactions where supported and appropriate.

Be aware that some PostgreSQL operations may have special transactional behavior.

### B.26 Lock Safety

Before production migration, review operations that may lock tables.

Examples:

- table rewrite
- adding some constraints
- dropping columns
- large index creation
- changing types

### B.27 Index Creation

For large production tables, consider concurrent index creation where appropriate.

Example PostgreSQL strategy:

CREATE INDEX CONCURRENTLY

This requires Alembic transaction handling to be configured appropriately.

### B.28 Index Removal

Dropping large indexes must also be reviewed for production impact.

### B.29 Constraint Creation

Before adding a constraint to existing data:

- validate current data
- identify violations
- clean data
- add constraint

### B.30 Foreign Keys

Foreign-key migrations must ensure referenced data already exists and no orphan records violate the new constraint.

### B.31 Unique Constraints

Before adding uniqueness:

- identify duplicates
- define merge/cleanup policy
- fix duplicates
- add constraint

### B.32 Check Constraints

Before adding check constraint:

- verify historical data complies
- backfill/fix invalid rows
- then enable constraint

### B.33 Enum Changes

PostgreSQL enum changes require careful planning.

For frequently changing statuses, prefer a flexible strategy defined in DATABASE.md.

### B.34 Extension Migrations

PostgreSQL extensions must be enabled through migrations.

Example:

CREATE EXTENSION IF NOT EXISTS pgcrypto;

Only install extensions actually used.

### B.35 Views

Views must be created and changed through migrations.

Do not edit production views manually.

### B.36 Materialized Views

Materialized views must include:

- creation migration
- indexes where needed
- refresh strategy
- drop/recreate strategy when schema changes

### B.37 Seed Data

Schema migrations may include only data required for system correctness.

Development/demo seed data belongs outside production migrations.

### B.38 Reference Data

Stable required reference data may be inserted through migrations when necessary.

Data migration must be idempotent or protected from duplicate insertion.

### B.39 Tenant-Safe Migration Rules

For tenant-aware tables:

- preserve tenant_id
- do not merge tenant data
- backfills must operate tenant-safely
- indexes should include tenant scope where appropriate
- uniqueness changes must consider tenant scope
- cross-tenant references must be prevented

### B.40 Audit Safety

Migration of audit/history tables must preserve historical integrity.

Do not silently rewrite audit history unless the migration explicitly requires and documents it.

### B.41 Data Preservation

Existing production data must be preserved by default.

Any migration deleting or transforming data must document:

- what changes
- why
- validation
- rollback/recovery
- approval

### B.42 Migration Environment

Migration environment must use the same configuration source as the backend where practical.

Do not duplicate production credentials in migration files.

### B.43 Secret Safety

Migration logs must not print:

- DB passwords
- full credential-bearing URLs
- provider secrets
- encryption keys

### B.44 Database Role

Migration execution may use a dedicated migration role with required DDL privileges.

Runtime application role should remain least-privileged.

### B.45 CI Migration Validation

CI should:

1. create clean PostgreSQL DB
2. install dependencies
3. run migrations
4. verify current head
5. run backend tests

### B.46 Required CI Command

```text
alembic upgrade head
```

must pass.

### B.47 Migration Smoke Test

At minimum verify:

- Alembic config loads
- upgrade head succeeds
- current revision equals expected head
- schema objects exist
- backend imports after migration

### B.48 Migration Unit/Integration Tests

Where feasible, tests should cover:

- fresh upgrade
- upgrade from previous revision
- critical downgrade/upgrade
- data preservation
- uniqueness/constraint migration
- tenant-safe backfill

### B.49 Pre-Deployment Migration Checklist

- [ ] Migration file reviewed.
- [ ] Revision ID <= 32 characters.
- [ ] down_revision correct.
- [ ] No unintended branch.
- [ ] Upgrade reviewed.
- [ ] Downgrade reviewed.
- [ ] Destructive changes identified.
- [ ] Lock risk reviewed.
- [ ] Large table impact reviewed.
- [ ] Backfill strategy reviewed.
- [ ] Index impact reviewed.
- [ ] Constraint impact reviewed.
- [ ] Tenant impact reviewed.
- [ ] Rollback/recovery plan exists.
- [ ] Tested on realistic schema/data where needed.

### B.50 Deployment Ordering

Deployment must explicitly define whether migration runs:

before application deployment

after application deployment

between compatible deployments

The chosen order must match code/schema compatibility.

### B.51 Backward-Compatible Migration

Preferred production migration should allow old and new application versions to coexist temporarily where practical.

### B.52 Rolling Deployment Compatibility

Avoid migration patterns where:

new schema instantly breaks old app

if multiple application replicas may overlap during deployment.

### B.53 Migration Failure

If migration fails:

- stop deployment
- do not start incompatible application version
- inspect DB state
- determine whether transaction rolled back
- restore/repair according to runbook
- rerun only after cause is understood

### B.54 Partial Migration

Never assume a failed migration is fully rolled back without verification.

Check:

```text
alembic current
```

and inspect affected objects if required.

### B.55 Rollback Strategy

Rollback may involve:

- Alembic downgrade
- application rollback
- restore backup
- compensating migration

Choose based on migration type.

### B.56 Backup Before High-Risk Migration

High-risk destructive migrations should require recent verified backup or point-in-time recovery capability.

### B.57 Recovery Migration

When rollback is unsafe, create a forward recovery migration instead of forcing destructive downgrade.

### B.58 Migration Observability

Production migration logs should record:

- start time
- source revision
- target revision
- duration
- success/failure

### B.59 Long Migration Monitoring

Large migrations should expose progress through:

- batch counts
- timing
- logs
- database monitoring

### B.60 Migration Timeouts

Long-running DDL should have intentional timeout behavior.

Avoid infinite waiting on table locks.

### B.61 Statement Timeout

Where appropriate, use controlled PostgreSQL statement/lock timeouts for production migrations.

### B.62 Lock Timeout

High-risk migrations should avoid waiting indefinitely for locks.

### B.63 Schema Drift

Manual schema drift is prohibited.

If drift is detected:

- document difference
- determine source
- reconcile with migration
- restore migration history consistency

### B.64 Migration Documentation

Every significant migration should be understandable from:

- migration filename
- commit/PR
- code comments where needed
- deployment notes for risky changes

### B.65 Breaking Schema Change

Any migration breaking current application compatibility requires explicit deployment coordination.

### B.66 Migration Ownership

The feature spec introducing a schema change owns:

- migration definition
- tests
- documentation
- rollback/recovery notes
- data backfill if needed

### B.67 Foundation Migration Scope

PR-001 should create only foundational technical schema that is actually needed.

Do not pre-create speculative tables for future modules.

### B.68 Initial Foundation Migration

Possible PR-001 migration scope may include:

- required extensions
- audit infrastructure if implemented
- idempotency infrastructure if implemented
- background job infrastructure if implemented
- system technical metadata

Business-domain tables belong to their own specs.

### B.69 Migration Verification Sequence

Run:

```text
alembic current
```

Then:

```text
alembic heads
```

Then:

```text
alembic upgrade head
```

Then verify:

```text
python -c "import app.main"
```

Then run:

```text
pytest
```

### B.70 Fresh Database Verification

Required workflow:

create empty test DB

→ configure DATABASE_URL

→ alembic upgrade head

→ backend import

→ database integration tests

All must pass.

### B.71 Corruption Check

Migration source must be checked for:

- malformed revision strings
- broken SQL
- accidental PowerShell interpolation
- malformed URLs
- incorrect down_revision
- duplicated operations
- unresolved placeholders

### B.72 PowerShell Generation Safety

If migration files are generated by PowerShell batch scripts:

Use literal single-quoted here-strings only:

@'

...

'@

The closing:

'@

must begin at column 0.

Do not use expandable here-strings for Python/SQL migration code.

### B.73 Patch Safety

Migration-related patches must:

- use literal markers
- be idempotent
- fail if marker missing
- use [regex]::Escape(...) for literal regex matching
- never silently corrupt env.py, alembic.ini, or migration files

### B.74 Required Acceptance Checklist

- [ ] Alembic configured.
- [ ] Migration folder exists.
- [ ] env.py configured.
- [ ] Metadata discovery works.
- [ ] Revision IDs <= 32 chars.
- [ ] Fresh DB migration succeeds.
- [ ] alembic heads shows expected head.
- [ ] alembic current matches expected revision.
- [ ] alembic upgrade head passes.
- [ ] Migration does not require manual DB steps.
- [ ] Destructive changes follow review policy.
- [ ] Backfills are safe.
- [ ] Tenant data remains isolated.
- [ ] Secrets are not exposed.
- [ ] CI validates migrations.
- [ ] Backend import passes after migration.
- [ ] Tests pass after migration.

### B.75 Negative Acceptance Conditions

Migration foundation is incomplete if:

- migrations fail on fresh DB
- revision IDs exceed 32 characters
- multiple unintended heads exist
- manual production schema steps are required
- migration files contain secrets
- schema drift is knowingly ignored
- destructive migration has no recovery plan
- large backfill is unbounded
- tenant data can be mixed
- current app becomes incompatible without coordinated deployment
- CI does not validate migration path

### B.76 Definition of Done

PR-001 — Foundation — MIGRATION is complete only when:

1. Alembic is fully configured.
2. Every schema change is version-controlled.
3. Revision IDs obey the 32-character requirement.
4. A fresh database reaches head successfully.
5. Production migration safety rules are documented and followed.
6. Destructive changes, backfills, indexes, and constraints have safe procedures.
7. Tenant isolation is preserved during schema/data changes.
8. CI validates migration execution.
9. Migration failure and rollback/recovery procedures are defined.
10. alembic upgrade head, backend import, and required tests pass.
