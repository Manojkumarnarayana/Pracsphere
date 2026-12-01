# PR-055-database-integrity — DATABASE.md

## 1. Purpose

Describe what **PR-055 — Database Integrity & Migration Hardening** does to and with the PracROC schema. The batch **creates no table, column, constraint or index**. It inspects the schema as declared in `backend/migrations/versions/` and `backend/app/models/` and reports on its integrity. This document records what the audit inspects, how, the inventory and findings in the committed report (generated 2026-10-03T03:07:14Z, not re-run in this review), and the integrity gaps the report and the review surfaced.

---

## 2. Schema changes in this batch

None. `scripts/P055.ps1` writes no file under `backend/migrations/` or `backend/app/models/`. The `0052_*` and `0053_mockscreen_merge` revisions present in the working tree belong to the mock-screen alignment work and are inputs to this audit, not outputs of it.

---

## 3. What the audit inspects

### 3.1 Sources

| Source | How read | Skipped |
| --- | --- | --- |
| `backend/migrations/versions/*.py` (60 files) | `ast.parse` for `revision` / `down_revision`; raw text with regex for `create_table`, `create_index`, risk patterns; `audit_rules.migration_operations` (AST) for `drop_column` in `upgrade()` | `__pycache__` |
| `backend/app/models/*.py` (217 files) | Raw text; `__tablename__ = "…"` regex; substring checks for `tenant_id`, `UniqueConstraint`, `ForeignKey(` | `__init__.py`, `base.py`, and any file without `__tablename__` (18 two-line legacy scaffolds such as `company.py`, `filing.py`, `srn.py`) |

### 3.2 Per-table extraction (`parse_create_table`)

From each `op.create_table(` block (found by `extract_table_blocks`, which walks parentheses to the matching close):

| Element | Pattern | Captured into JSON |
| --- | --- | --- |
| Table name | `op.create_table("name"` | `table` |
| Columns | `sa.Column("name"` | `columns[]` (names only; no type, nullability or default) |
| Foreign keys | `sa.ForeignKeyConstraint(["col"], ["table.col"], ondelete="X")` — `ondelete` optional | `foreign_keys[] {column, target, ondelete}` |
| Unique constraints | `sa.UniqueConstraint( … )` | `unique_constraints[]` (raw argument text) |
| Origin | file path | `migration` |

Indexes are collected separately from `op.create_index("name", "table", ["col", …])` anywhere in any migration and stored under `table_inventory.indexes[table][] {name, columns}`. All 498 `create_index` calls use positional string arguments (several span multiple lines, which the regex tolerates through `\s*` and `re.S`), and all 451 `ForeignKeyConstraint` calls open with `(["col"], ["table.col"]` on one line, so the regexes match them all (the 451 FKs in the committed JSON equal the 451 `ForeignKeyConstraint(` occurrences in the tree). No migration uses `op.f(…)`, inline `sa.ForeignKey(...)`, `sa.Index(...)` inside `create_table`, `sa.CheckConstraint` or `sa.Enum`; the `table_name=` keyword appears only in `op.drop_index` calls inside `downgrade()`.

### 3.3 Rules applied

| # | Rule | Category | Severity | Exemptions |
| --- | --- | --- | --- | --- |
| T1 | Migration table without `tenant_id` column | `TENANT_SCOPE` | MEDIUM | `tenants`, `alembic_version`, `rbac_permissions` |
| T2 | Model file without `tenant_id:` / `tenant_id =` text | `TENANT_SCOPE` | MEDIUM | `tenants`, `rbac_permissions` |
| I1 | Table has `tenant_id` but no index containing `tenant_id` | `INDEX_COVERAGE` | MEDIUM | — |
| I2 | FK column in no index on its table | `INDEX_COVERAGE` | LOW | — |
| C1 | FK without `ondelete` | `CASCADE_POLICY` | LOW | — |
| D1 | Model table with no `create_table` in any migration | `MODEL_MIGRATION_DRIFT` | HIGH | — |
| G1–G4 | Duplicate revision / missing parent (CRITICAL); head count ≠ 1 / head ≠ `0053_mockscreen_merge` (HIGH) | `MIGRATION_GRAPH` | see left | — |
| S1–S3 | `drop_column` in `upgrade()` (HIGH); `op.execute(` (HIGH); `alter_column … nullable=False` (MEDIUM) | `MIGRATION_SAFETY` | see left | — |

---

## 4. Inventory as reported (2026-10-03T03:07:14Z)

| Item | Value |
| --- | --- |
| Migration revisions | 60 |
| Heads | `0053_mockscreen_merge` |
| Tables inventoried | 197 |
| Models inventoried | 197 |
| FKs inside `create_table` | 451 — `ondelete`: CASCADE 355, SET NULL 93, RESTRICT 3, missing 0 |
| `create_index` calls | 498 |
| Migrations with any `risk_patterns` | 0 of 60 |

Not inventoried (outside `create_table`): 8 `op.create_foreign_key` calls (`0004_users_access.py` ×1, `0052_access_team_fields.py` ×1, `0052_clients_workspace.py` ×3, `0052_compliance_xbrl_validation.py` ×1, `0052_directors_txn_transfer.py` ×2), all declared with `ondelete="SET NULL"`. Seven of the eight columns receive an `op.create_index` in the same migration; `xbrl_fact_mappings.reviewed_by_user_id` (`0052_compliance_xbrl_validation.py`, line 77) does not, and the audit cannot see it. 8 migrations use `op.add_column`.

---

## 5. Findings as reported

Overall status **PASS_WITH_REVIEW** — Critical 0, High 0, Medium 12, Low 33, Info 0. No `MIGRATION_GRAPH`, `CASCADE_POLICY`, `MODEL_MIGRATION_DRIFT` or `MIGRATION_SAFETY` finding.

### 5.1 Medium — `TENANT_SCOPE` (12)

| Table | Migration side | Model side | Why it has no `tenant_id` | Proposed decision |
| --- | --- | --- | --- | --- |
| `users` | `0002_authentication.py` | `backend/app/models/user.py` | Platform identity; a user belongs to tenants through `tenant_memberships` | Exempt (documented) |
| `auth_sessions` | `0002_authentication.py` | `auth_session.py` | Per-user, `FK users.id ondelete=CASCADE` | Exempt (documented) |
| `password_reset_tokens` | `0002_authentication.py` | `password_reset.py` | Per-user, `FK users.id ondelete=CASCADE` | Exempt (documented) |
| `permissions` | `0004_users_access.py` | `permission.py` | PR-004 platform catalog, same role as `rbac_permissions` which is already exempt | Exempt (documented) |
| `role_permissions` | `0004_users_access.py` | `role_permission.py` | Join table; scoped through `roles.tenant_id` (`FK roles.id CASCADE`, `uq_role_permissions_role_permission`) | Exempt or denormalise `tenant_id` — decision needed |
| `team_members` | `0004_users_access.py` | `team_member.py` | Join table; scoped through `teams.tenant_id` and `tenant_memberships.tenant_id` (`uq_team_members_team_membership`) | Exempt or denormalise `tenant_id` — decision needed |

### 5.2 Low — `INDEX_COVERAGE` (33): FK columns with no explicit index

By referenced table: `users` 19 (actor columns: `user_id`, `owner_id`, `*_by_id`, `*_by_user_id`, `reviewer_user_id`, `approver_user_id`, `author_user_id`), `shareholder_memberships` 3 (`membership_id` on nominees, beneficial owners, holding history), `roles` 2 (`role_permissions.role_id`, `invitations.role_id`), `entity_financial_years` 2, and one each for `compliance_items`, `documents`, `event_filing_workspaces`, `permissions`, `rbac_permissions`, `resolutions`, `share_capital_transactions`.

By migration: `0052_documents_slice.py` 4; `0004_users_access.py`, `0010_shareholders.py`, `0013_documents.py`, `0016_workflow_tasks.py`, `0052_mca_filing_dsc_ext.py` 3 each; `0017_mca_form_engine.py`, `0027_share_capital.py`, `0052_meetings_records.py` 2 each; `0012`, `0014`, `0019`, `0020`, `0028`, `0047`, `0052_compliance_xbrl_validation`, `0052_settings_tenant_settings` 1 each.

Known false positive: `role_permissions.role_id` leads `uq_role_permissions_role_permission`, which PostgreSQL implements as a unique index. The rule does not credit unique constraints or primary keys.

The full list is in `docs/audits/pr055-database-integrity.md`; it is not repeated here.

---

## 6. Tenant isolation statement

As reported, every one of the 197 migration tables except the six above (and the exempt `tenants`, `rbac_permissions`) has a `tenant_id` column, and every table with `tenant_id` has an index containing `tenant_id` (zero rule I1 findings). The audit does **not** verify that `tenant_id` is `NOT NULL`, that it references `tenants.id`, or that its `ondelete` is `CASCADE`; those remain conventions enforced by review (see `../PR-003-tenancy/README.md`).

---

## 7. Status / enum values

Not applicable — the audit stores no rows. Its own vocabularies are fixed in code: severities `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`; categories as in §3.3; statuses `BLOCKED`, `PASS_WITH_REVIEW`.

---

## 8. History tables

None created. The inventory lists every `*_history` and `*_versions` table alongside the rest (for example `compliance_item_history`, `annual_filing_history`, `document_versions`, `meeting_minutes_versions`). Their parent FKs are mostly `ondelete="CASCADE"`; the audit does not single them out, so a cascade from a filing or document to its history rows is accepted without comment. Reviewing whether history rows should instead `RESTRICT` deletion is a target item (platform rules 6 and 9).

---

## 9. Integrity gaps (audit as built vs target)

1. Rules exist for 6 of the 10 categories named in the original SPEC; `FOREIGN_KEYS`, `UNIQUE_CONSTRAINT`, `NULLABILITY`, `DATA_INTEGRITY` have no implementation.
2. Column types, nullability and defaults are not captured (`columns[]` holds names only), so no rule can reason about nullable FKs or `NOT NULL tenant_id`.
3. FKs and indexes created outside `create_table` (`op.create_foreign_key`, `op.add_column`) are not inventoried.
4. Unique constraints are captured as raw text and never evaluated; there is no per-tenant uniqueness rule for business identifiers (`cin`, `llpin`, `din`, `pan`, `srn`).
5. Drift is by table name only, one direction; `alembic check` against a migrated database (env has `target_metadata = Base.metadata`, `compare_type=True`) is not run anywhere.
6. The exemption set is duplicated inline in `scan_tables` and `scan_models` and has no documented reasons.
7. `op.execute` and `alter_column` patterns are matched on the whole file, including `downgrade()`.

---

## 10. Data retention and immutability

The batch holds no data. Its outputs are two files under `docs/audits/` that are overwritten on every run and versioned by git; prior results survive only in history. The runner never deletes or modifies source files. The release gate's fail-closed parsing (`SECURITY.md` root, "Release gate") means a corrupted report blocks the release rather than being ignored.
