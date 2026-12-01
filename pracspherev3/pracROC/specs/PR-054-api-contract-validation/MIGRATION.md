# PR-054-api-contract-validation — MIGRATION.md

## 1. Purpose

This document states that **PR-054 — API Contract & Validation Hardening** ships no Alembic migration, explains why, records how the batch interacts with the migration chain during verification, and gives the commands a reviewer uses to confirm the chain is healthy before and after running the audit.

---

## 2. Revision

| Item | Value |
| --- | --- |
| Revision ID | none — no file `backend/migrations/versions/0054_*.py` exists |
| `down_revision` | n/a |
| Tables created / altered | none |
| Constraints / indexes created | none |
| `downgrade()` | n/a |

The batch is a static audit: it reads `backend/app/api/v1/*.py` and `backend/app/schemas/*.py`, generates the OpenAPI document in memory, and writes two files under `docs/audits/`. Nothing it writes is persisted in PostgreSQL.

---

## 3. State of the chain around this batch (working tree, 2026-10-03)

```text
0050_prod_readiness
  └─ 0051_release_acceptance
       ├─ 0052_access_team_fields
       ├─ 0052_clients_workspace
       ├─ 0052_compliance_xbrl_validation
       ├─ 0052_directors_txn_transfer
       ├─ 0052_documents_slice
       ├─ 0052_mca_filing_dsc_ext
       ├─ 0052_meetings_records
       ├─ 0052_settings_tenant_settings
       └─ 0052_shell_notifications
            └─ 0053_mockscreen_merge   (merge revision; upgrade()/downgrade() are `pass`)
```

The nine `0052_*` revisions and the merge belong to mock-screen alignment work on feature modules, not to the hardening batches. The numbering coincidence with PR-052 / PR-053 should not be read as hardening-batch migrations. PR-054 adds nothing to this tree.

---

## 4. How the generator touches migrations

`scripts/P054.ps1` runs, as its fourth verification gate:

```powershell
# inside backend/, with backend\.venv\Scripts\python.exe when present
python -m alembic upgrade head
```

The gate exists so that the audited application is known to boot against the current schema before `import app.main` is exercised by the audit. If the chain has more than one head the command fails and the generator reports `PR-054 APPLIED WITH VERIFICATION FAILURES`. Because `0053_mockscreen_merge` now joins the `0052_*` branches, a single head is expected; this was not executed in this review.

---

## 5. Commands

```bash
cd backend && python -m alembic heads          # expect exactly one head
cd backend && python -m alembic current        # revision applied to the configured database
cd backend && python -m alembic upgrade head   # the generator's gate; needs PostgreSQL (dev port 5436)
cd backend && python -m alembic downgrade -1   # not relevant to PR-054; would revert the merge revision
```

The audit itself (`python ../scripts/audit/api_contract_audit.py` from `backend/`) and the seven PR-054 tests do not require any of these to have run.

---

## 6. Data backfill

None required.

---

## 7. Rollback and safety notes

- Rolling back PR-054 means deleting `scripts/audit/api_contract_audit.py`, the two test files and the two reports; `scripts/audit/final_release_gate.py` lists `pr054-api-contract-validation.json` in `REQUIRED_AUDITS`, so the gate would then report status `INCOMPLETE` (a present but unparseable file is instead replaced by the `invalid_report()` payload: status `INVALID` with one CRITICAL `REPORT_PARSE` finding), which is the intended fail-closed behaviour.
- Re-running `scripts/P054.ps1` is not a rollback and is unsafe: it overwrites the runner with the embedded pre-`audit_rules` version (see `docs/audits/README.md` "Regenerating the runners").
- Future rule changes that need persisted triage decisions (for example an accepted-findings table) would be the first thing in this batch to require a migration; today the accepted list is documentary ([CHECKLIST.md](CHECKLIST.md) §7).
