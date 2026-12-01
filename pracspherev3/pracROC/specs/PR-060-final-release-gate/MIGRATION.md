# PR-060-final-release-gate — MIGRATION.md

## 1. Purpose

State that PR-060 adds no Alembic revision, record exactly what the gate reads about migrations and what the generator runs, and document the gap between the gate's pinned check and the migration graph in the working tree on 2026-10-03. Nothing executed.

---

## 2. Revision

None. PR-060 creates no file under `backend/migrations/versions/` and alters none. There is no `revision` / `down_revision` to report for this batch. The hardening batches PR-052 to PR-060 are documentation, audit scripts, tests and reports only.

---

## 3. Migration the gate reads

File: `backend/migrations/versions/0051_release_acceptance.py` (PR-051).

```python
revision = "0051_release_acceptance"
down_revision = "0050_prod_readiness"
branch_labels = None
depends_on = None
```

`runtime_checks()` reads the file as text (`utf-8-sig`) and records `Latest migration chain` as `PASS` when both the `revision` and `down_revision` lines above are present verbatim, `FAIL` with detail `0051_release_acceptance.py missing` when the file is absent, and `FAIL` with detail `0051_release_acceptance -> 0050_prod_readiness` when the file exists but a literal differs. `test_latest_release_migration_exists` asserts the same two literals.

Latest result (2026-10-03T11:31:30Z, unchanged since the 08:47:52Z run): `PASS - Latest migration chain: 0051_release_acceptance -> 0050_prod_readiness`.

---

## 4. Migration graph in the working tree (not seen by the gate)

```text
backend/migrations/versions/   60 files (0002_authentication … 0053_mockscreen_merge; there is no 0001)

0050_prod_readiness
  └── 0051_release_acceptance
        ├── 0052_access_team_fields
        ├── 0052_clients_workspace
        ├── 0052_compliance_xbrl_validation
        ├── 0052_directors_txn_transfer
        ├── 0052_documents_slice
        ├── 0052_mca_filing_dsc_ext
        ├── 0052_meetings_records
        ├── 0052_settings_tenant_settings
        └── 0052_shell_notifications
              └── 0053_mockscreen_merge   down_revision = (all nine 0052_* ids); upgrade()/downgrade() are `pass`
```

Every `0052_*` file declares `down_revision = "0051_release_acceptance"`. `0053_mockscreen_merge` is a pure merge revision (docstring: "Merge the mock-screen alignment branch migrations into a single head", create date 2026-10-03). `pr055-database-integrity.md` (regenerated 2026-10-03T03:07Z) records `Migration revisions: 60` and `Migration heads: 0053_mockscreen_merge`; `pr052-enterprise-audit.json` (2026-10-02) still records `count: 50` and head `0051_release_acceptance`, which shows the graph moved between those two runs.

Because the gate only looks for two strings inside `0051`, it would report `PASS` on all of the following: nine unmerged heads, a `0052_*` file with a syntax error, a `0053` with a wrong `down_revision` tuple. Those states are caught, if at all, by `alembic heads` / `alembic upgrade head` in the generator (console only) and by PR-055's migration-graph scan.

---

## 5. Commands

Not executed in this review. The generator runs the first two from `backend/`.

```bash
cd backend && python -m alembic heads          # expect exactly one head; today 0053_mockscreen_merge
cd backend && python -m alembic upgrade head   # needs PostgreSQL (dev 127.0.0.1:5436)
cd backend && python -m alembic current
cd backend && python -m alembic downgrade -1   # on a disposable database only
```

`alembic.ini` lives in `backend/`; `backend/app/core/config.py` reads `../.env` relative to the working directory.

---

## 6. Data backfill

None. No data is created, moved or transformed by PR-060.

---

## 7. Downgrade behaviour

Not applicable (no revision). For context: `0053_mockscreen_merge.downgrade()` is `pass`; downgrading below it re-opens the nine heads. `0051_release_acceptance.downgrade()` is documented in `../PR-051-release-acceptance/MIGRATION.md`.

---

## 8. Rollback and safety notes

- Re-running `scripts/P060.ps1` rewrites the gate script, both tests, the checklist and the two short spec files it embeds; it does not touch migrations. It does run `alembic upgrade head` against the configured database.
- A gate report must be regenerated after any change to the migration graph; the pinned check will not notice the change, so the reviewer must read `alembic heads` output alongside the report.
- Proposed fix (Planned, `REQ-FRG-DB-002`): in `runtime_checks()`, build `alembic.config.Config("alembic.ini")` and `ScriptDirectory.from_config(...)`, assert `len(get_heads()) == 1`, and compare the single head with a configured expected head; record both values in `detail`.
