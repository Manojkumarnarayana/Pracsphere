# PR-066-incorporation-data-gaps — MIGRATION.md

## 1. Migration

`backend/migrations/versions/0069_entity_classification_backfill.py` (revises `0068_user_pracauth_link`). Data only,
no schema change.

- Upgrade: for every `company_profiles` row joined to its entity (same `tenant_id`), each of `category`,
  `entity_class`, `sub_category`, `listing_status` that is empty on the entity and set on the profile is copied to the
  entity, with one `company_master_history` row (`EDIT`, `actor_name` `System (migration 0069)`, a fixed note) and the
  entity's `updated_at` bumped.
- Conflicts: where both are set and differ (ignoring case and spacing), nothing changes. Each conflict is logged on
  `alembic.runtime.migration` as `0069 conflict: tenant=… entity=… '<legal name>' <field>: entity='…' profile='…'`.
  The list for a database appears in the output of `alembic upgrade` (in Docker, the `migrate` job's log).
- Uses `op.get_bind()` with SQLAlchemy Core, not `op.execute`.

`scripts/audit/database_integrity_audit.py` now expects head `0069_entity_classification_backfill` (it still said
`0067` although `0068` had landed).

## 2. Verification (2026-10-27)

On a throwaway database `pracroc_gapfix_check` on the Docker Postgres (127.0.0.1:6101), created for the check and
dropped afterwards:

1. `alembic upgrade 0068_user_pracauth_link` from scratch.
2. Seeded one tenant and four companies: profile-only values, a conflicting class, entity-only values, nothing set.
3. `alembic upgrade head`: 4 values copied with 4 history rows, 1 conflict logged (`entity_class`: entity `Public`,
   profile `Private`) and left unchanged; other rows untouched.
4. `alembic downgrade 0068_user_pracauth_link`: the 4 copied values emptied, the 4 history rows removed, every other
   value as seeded.
5. `alembic upgrade head` again: same result as step 3.

The integrity audit reports no finding for 0069 and no head-pin finding. Its three HIGH findings are the existing
raw-SQL `op.execute` in 0057, 0060 and 0064. The rewritten `docs/audits/*` reports were restored with git.

## 3. Rollback (0069)

`alembic downgrade 0068_user_pracauth_link` empties the entity values this revision filled, only where they still
hold the copied value, and deletes the history rows it wrote (identified by actor name and note). Values edited by a
person after the upgrade are kept.

## 4. Migration 0070 (item 1)

`backend/migrations/versions/0070_entity_office_history.py` (revises `0069_entity_classification_backfill`).

- Schema: `entity_addresses.district`, `company_office_history.district` (`String(120)`, nullable) and
  `company_office_history.source` (`String(40)`, nullable).
- Data (through `op.get_bind()` with SQLAlchemy Core): for every entity and address type, the current address
  (primary, then newest, then id) gets one open `company_office_history` row (`effective_from` empty, `source`
  `MIGRATION_0070`) unless an open row of that type already exists. No other row changes; no master-history row is
  written, because no value changes. The count is logged as `0070: added N open office-history row(s)`.
- Downgrade deletes the `MIGRATION_0070` rows and drops the three columns. Rows written by the application after the
  upgrade are kept (their district is lost).

`scripts/audit/database_integrity_audit.py` now expects head `0070_entity_office_history`.

## 5. Verification of 0070 (2026-10-27)

On the throwaway `pracroc_gapfix_check` database (Docker Postgres 127.0.0.1:6101), dropped afterwards:

1. `alembic upgrade 0069_entity_classification_backfill` from scratch.
2. Seeded one tenant and two companies: A with a primary and an older non-primary registered address plus a
   non-primary corporate address; B with a registered address and an open manual office-history row.
3. `alembic upgrade head`: 2 rows added (A registered = the primary address, A corporate); B untouched; 4 addresses
   intact.
4. `alembic downgrade 0069_entity_classification_backfill`: the 2 rows removed, columns dropped, B's manual row and
   the 4 addresses intact.
5. `alembic upgrade head` again: same result as step 3.

The integrity audit reports head `0070_entity_office_history`, no finding for 0070 and no head-pin finding; its
three HIGH findings are the existing `op.execute` in 0057, 0060 and 0064. `alembic check` shows no drift for the
two tables (the existing index drift elsewhere is unchanged). The rewritten `docs/audits/*` reports were restored
with git.

## 6. Migration 0071 (item 3)

`backend/migrations/versions/0071_roc_jurisdiction_normalise.py` (revises `0070_entity_office_history`). Data only,
no schema change, through `op.get_bind()` with SQLAlchemy Core.

- The alias table is a frozen copy of `compliance-rules/company/roc-offices.json` at this revision (name, full name,
  aliases; ambiguous names excluded); `tests/test_cin_decoder_roc_master.py` checks it still equals the data file.
- Upgrade: `entities.roc_jurisdiction` values that match an office but are not its name become the name, with one
  `company_master_history` row each (`EDIT`, `actor_name` `System (migration 0071)`, fixed note).
  `incorporation_cases.roc_jurisdiction`, `llp_profiles.roc_jurisdiction` and `default_roc_office` in the
  `MCA_ROC` tenant setting are normalised the same way with one `security_audit_events` row each
  (`ROC_JURISDICTION_NORMALISED`, old and new value). The settings `version` is not changed.
- Unmatched values (including ambiguous older names) are left and logged: `0071 unmatched: '<value>' (<n> row(s))`.
- Downgrade restores old values where the column still holds the value this revision wrote, and deletes the
  history and audit rows it added.

`scripts/audit/database_integrity_audit.py` now expects head `0071_roc_jurisdiction_normalise`.

## 7. Verification of 0071 (2026-10-27)

On the throwaway `pracroc_gapfix_check` database (Docker Postgres 127.0.0.1:6101), dropped afterwards:

1. `alembic upgrade 0070_entity_office_history` from scratch.
2. Seeded one tenant, eight companies with ROC values "ROC Hyderabad", "ROC Hyderabad (Registrar of Companies,
   Telangana)", "ROC Telangana", "RoC-Hyderabad", "ROC Mumbai", "ROC Bengaluru", a free-text value and none; an
   incorporation case with "ROC Telangana", an LLP profile with "ROC Kanpur" and an `MCA_ROC` setting with
   "RoC Hyderabad".
3. `alembic upgrade head`: 6 values normalised (4 entity history rows, 2 audit rows); "ROC Mumbai", "ROC Kanpur" and
   the free-text value logged as unmatched and left; the rest untouched.
4. `alembic downgrade -1`: every seeded value restored, history and audit rows removed.
5. `alembic upgrade head` again: same result as step 3. Then `downgrade base` and `upgrade head` on the empty
   database also ran clean.

The integrity audit reports head `0071_roc_jurisdiction_normalise` and no finding for 0071; its three HIGH findings
are the existing `op.execute` in 0057, 0060 and 0064. The rewritten `docs/audits/*` reports were restored with git.

## 8. Migration 0072 (item 5)

`backend/migrations/versions/0072_shareholder_director_link.py` (revises `0071_roc_jurisdiction_normalise`).

- Schema: `shareholder_people.director_person_id` (nullable, FK to `director_kmp_people.id`, ON DELETE SET NULL) and
  the partial unique index `ix_shareholder_people_tenant_director_person` (`tenant_id`, `director_person_id`).
- Data, through `op.get_bind()` with SQLAlchemy Core: within each tenant, a shareholder with a PAN is linked to the
  one director with the same PAN (trimmed, upper-cased) and normalised name. A shareholder with several matching
  directors, or a director matched by several shareholders, is left unlinked (logged). The rule is a frozen copy of
  `app/services/person_link.py`.
- Downgrade drops the index, the FK and the column, which removes exactly the links this revision and the
  application wrote; nothing else is touched.

`scripts/audit/database_integrity_audit.py` now expects head `0072_shareholder_director_link`.

## 9. Verification of 0072 (2026-10-27)

On the throwaway `pracroc_gapfix_check` database (Docker Postgres 127.0.0.1:6101), dropped afterwards:

1. `alembic upgrade 0071_roc_jurisdiction_normalise` from scratch.
2. Seeded one tenant, two directors (synthetic PANs) and three shareholders: one with the same PAN in lower case
   with a leading space and the name "MR. <name>", one with the same PAN and a different name, one with no PAN.
3. `alembic upgrade head`: 1 link (the first pair); the different-name and no-PAN shareholders left unlinked.
4. `alembic downgrade 0071_roc_jurisdiction_normalise`: column and index dropped; the 2 directors and 3 shareholders
   intact.
5. `alembic upgrade head` again: same result as step 3.

`alembic check` reports nothing for `shareholder_people` (the existing index drift elsewhere is unchanged). The
integrity audit reports head `0072_shareholder_director_link` and no finding for 0072; its three HIGH findings are
the existing `op.execute` in 0057, 0060 and 0064. The rewritten `docs/audits/*` reports were restored with git.

## 10. Migration 0073 (item 6)

`0073_incorporation_document_import`, schema only:

- `ai_extraction_fields.source_document_id` (nullable, FK `documents.id` ON DELETE SET NULL, index
  `ix_ai_extraction_fields_source_document_id`) and `ai_extraction_fields.sort_order` (nullable integer).
- `ai_extraction_jobs.result_json` (nullable text).
- Downgrade drops the index and the three columns; existing jobs, fields and history keep every other value.

`scripts/audit/database_integrity_audit.py` now expects head `0073_incorporation_document_import`.

## 11. Verification of 0073 (2026-10-27)

On the throwaway `pracroc_gapfix_check` database, dropped afterwards:

1. `alembic upgrade 0072_shareholder_director_link` from scratch.
2. Seeded one tenant, one extraction job, one field (ACCEPTED) and one history row.
3. `alembic upgrade head`: the three columns added; the seeded rows intact.
4. `alembic downgrade -1`: columns dropped; the job, field and history rows intact with their values.
5. `alembic upgrade head` again: head `0073_incorporation_document_import`.

The integrity audit reports head 0073 and no finding for 0073; its three HIGH findings are the existing
`op.execute` in 0057, 0060 and 0064. The rewritten `docs/audits/*` reports were restored with git.

## Related

[DATABASE.md](DATABASE.md)

_Last reviewed: 2026-10-27._
