# PR-055-database-integrity — ACCEPTANCE.md

## 1. Purpose

Acceptance criteria for **PR-055 — Database Integrity & Migration Hardening**. Acceptance is a human sign-off by the release owner after running the verification commands below and attaching the evidence. This document was prepared by static review on 2026-10-03; none of the commands were executed, and the audit statuses quoted are those in the committed reports.

The original acceptance list (kept here, updated to the working tree) required: Alembic graph analysed; exactly one migration head; the head is the current merge revision; foreign keys inventoried; tenant-scoped tables reviewed; index and unique-constraint coverage reviewed; migration-safety patterns reviewed; the focused DB hardening tests pass; JSON and Markdown reports generated; backend import passes; `alembic upgrade head` passes.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

| Item | Value |
| --- | --- |
| Committed audit status | `PASS_WITH_REVIEW` (generated 2026-10-03T03:07:14Z) — Critical 0, High 0, Medium 12, Low 33, Info 0 |
| PR-060 gate view of this report | `PASS - pr055-database-integrity.json` (`docs/audits/pr060-final-release-gate.md`, regenerated 2026-10-03T11:31:30Z, after the current PR-055 report). Overall gate status is `BLOCKED` (0 critical, 1 high, 131 medium, 285 low, 61 info); the single blocker is the PR-056 HIGH `PRIVILEGED_ROUTE` on `backend/app/api/v1/notifications.py`, not this report. The earlier 08:47:52Z gate run read `READY_FOR_SIGNOFF` |
| Runtime checks (`tsc`, import, `alembic heads`, `alembic upgrade head`, pytest, audit) | Not executed in this review |

---

## 3. Dependencies

- PostgreSQL reachable through `DATABASE_URL` (dev compose publishes `127.0.0.1:5436`) for `alembic upgrade head`.
- Backend virtual environment at `backend/.venv` or `python` on `PATH` (the generator falls back to `python`).
- Node and `npx tsc` for the frontend type-check.
- `scripts/audit/audit_rules.py` present beside the runner (the runner imports `migration_operations` from it).
- Upstream migrations `0002` … `0053_mockscreen_merge` unchanged since the report, or the audit re-run.

---

## 4. Acceptance criteria

### 4.1 Migration graph

- [ ] `python -m alembic heads` (run from `backend/`) prints exactly one head and it is `0053_mockscreen_merge`.
- [ ] Every `0052_*.py` file in `backend/migrations/versions/` has `down_revision = "0051_release_acceptance"` and is named in the `down_revision` tuple of `0053_mockscreen_merge.py`.
- [ ] The audit reports zero `MIGRATION_GRAPH` findings.
- [ ] `scripts/audit/final_release_gate.py` and `scripts/audit/database_integrity_audit.py` agree on the expected head (today they do not: `0051_release_acceptance` vs `0053_mockscreen_merge`).

### 4.2 Inventory

- [ ] The JSON report's `table_inventory.count` equals the number of `op.create_table` calls in `backend/migrations/versions/` (197 at review time).
- [ ] The JSON report's `models` length equals the number of model files declaring `__tablename__` (197 at review time).
- [ ] Every entry under `table_inventory.tables.*.foreign_keys` has a non-null `ondelete` (451 of 451 at review time).

### 4.3 Tenant scope and indexes

- [ ] Each of the 12 Medium `TENANT_SCOPE` findings (`users`, `auth_sessions`, `password_reset_tokens`, `permissions`, `role_permissions`, `team_members`; migration and model side) is either resolved by a migration adding `tenant_id`, or recorded in a written exemption that names the replacement control (parent-table scoping or platform-level identity).
- [ ] Each of the 33 Low `INDEX_COVERAGE` findings is either resolved by an index migration or accepted per column with a one-line reason in the triage record.
- [ ] No table with `tenant_id` lacks a `tenant_id` index (zero `INDEX_COVERAGE` MEDIUM findings — true in the committed report).

### 4.4 Migration safety and drift

- [ ] The audit reports zero `MIGRATION_SAFETY` findings; all 60 `migration_safety[].risk_patterns` arrays are empty.
- [ ] `test_no_migration_drops_a_column_on_upgrade` in `backend/tests/test_audit_rules.py` passes.
- [ ] The audit reports zero `MODEL_MIGRATION_DRIFT` findings.

### 4.5 Reports and gate

- [ ] `docs/audits/pr055-database-integrity.json` and `.md` are regenerated from the accepted commit and their `generated_at` is later than the last migration or model change.
- [ ] `summary.severity_counts` in the JSON equals the counts of `findings[].severity`.
- [ ] `summary.status` is `PASS_WITH_REVIEW` (or `BLOCKED` with every blocking finding resolved before sign-off).
- [ ] `python scripts/audit/final_release_gate.py` lists `pr055-database-integrity.json` as PASS.

### 4.6 Tests and build

- [ ] `python -m pytest tests/test_database_integrity_hardening.py tests/test_recent_foreign_key_policies.py -q` passes (5 tests).
- [ ] `python -m pytest tests/test_audit_rules.py -q` passes.
- [ ] `python -c "import app.main"` succeeds from `backend/`.
- [ ] `npx tsc --noEmit` succeeds from `frontend/`.
- [ ] The frontend corruption scan in `scripts/P055.ps1` reports no lines matching `^\s*/api/`, `=\s*#` or `https?:/(?!/)`.

### 4.7 Documentation

- [ ] This folder's 12 files reflect the accepted state (statuses, counts, head).
- [ ] `docs/audits/README.md` still describes the `drop_column` rule as implemented.

---

## 5. Required verification commands

Run from the paths shown. These were **not** executed in this review.

```bash
# Migration graph (backend/)
python -m alembic heads
python -m alembic upgrade head

# Focused tests (backend/)
python -m pytest tests/test_database_integrity_hardening.py tests/test_recent_foreign_key_policies.py -q
python -m pytest tests/test_audit_rules.py -q

# Backend import (backend/)
python -c "import app.main"

# Audit runner (any cwd; the script resolves the repo root from its own path)
python scripts/audit/database_integrity_audit.py

# Final gate (any cwd)
python scripts/audit/final_release_gate.py

# Frontend (frontend/)
npx tsc --noEmit
```

Equivalent one-shot runner (also rewrites files — see `BACKEND.md` §9 before using it):

```powershell
powershell -File scripts\P055.ps1 -Root D:\pracspherev3\pracROC
```

---

## 6. Evidence to capture

| Evidence | Where |
| --- | --- |
| Console output of `alembic heads` and `alembic upgrade head` | attach to the acceptance ticket |
| pytest summary lines for the three test files | attach |
| `docs/audits/pr055-database-integrity.md` header (status, counts, inventory) | commit |
| `docs/audits/pr055-database-integrity.json` | commit |
| Triage record for the 12 Medium and 33 Low findings (decision per item) | `specs/PR-055-database-integrity/README.md` Known Gaps or a linked ticket |
| `docs/audits/pr060-final-release-gate.md` showing `PASS - pr055-database-integrity.json` | commit |

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Backend lead | | | |
| Database / migrations owner | | | |
| Security reviewer | | | |
| Release owner | | | |
