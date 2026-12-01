# PR-057-performance-query-hardening — ACCEPTANCE.md

## 1. Purpose

Acceptance criteria for the PR-057 performance and query audit: the checks `scripts/P057.ps1` runs, what the regenerated reports must show, the correctness of the scanner rules, and the remediation decisions a reviewer must record before the batch counts as accepted. Every box is observable from a command or a file. None was executed in this review; the statuses quoted below are those in the reports regenerated on 2026-10-03T11:31:20 UTC (`PASS_WITH_REVIEW`, 0 High / 94 Medium / 40 Low).

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Acceptance is a human sign-off recorded in section 8. A passing audit run is necessary evidence, not acceptance.

---

## 3. Dependencies

- PR-052 accepted or at least its `scripts/audit/audit_rules.py` present: the runner imports `loop_queries` from it and fails at import time without it.
- `backend/.venv/Scripts/python.exe` or a `python` on `PATH` with the backend requirements installed (needed by the generator's import, Alembic and pytest checks; the audit script itself needs only the standard library plus `audit_rules.py` beside it).
- A reachable PostgreSQL for `alembic upgrade head` (dev port 5436 per `docker-compose.yml`) and a configuration that `backend/app/core/config.py` accepts (`backend/tests/conftest.py` imports `app.main` at collection time, so even the two filesystem tests need it).
- Node and `npx` for `tsc --noEmit`.

---

## 4. Acceptance Criteria

### A. Original generator checks (from `scripts/P057.ps1`, lines 526–637)

- [ ] `npx tsc --noEmit` in `frontend/` exits 0.
- [ ] The PowerShell frontend corruption scan reports no line under `frontend/src/**/*.ts|tsx` matching `^\s*/api/`, `=\s*#` or `https?:/(?!/)`.
- [ ] `python -c "import app.main"` in `backend/` exits 0.
- [ ] `python -m alembic upgrade head` in `backend/` exits 0 (the chain head is currently `0053_mockscreen_merge`; see `MIGRATION.md`).
- [ ] `python -m pytest tests/test_performance_query_hardening.py tests/test_recent_query_index_markers.py` in `backend/` exits 0 (3 tests).
- [ ] `python scripts/audit/performance_query_audit.py` exits 0 and prints `Status:` and `Severity counts:`.
- [ ] `docs/audits/pr057-performance-query-hardening.json` and `.md` exist after the run, and the console shows `PR-057 PERFORMANCE HARDENING COMPLETED` rather than `APPLIED WITH VERIFICATION FAILURES`.

### B. Report content

- [ ] The Markdown header shows `Overall status: **PASS_WITH_REVIEW**` (or a future stricter status), never `BLOCKED`.
- [ ] `summary.blocking_findings` equals `CRITICAL + HIGH` and equals 0; there is no `N_PLUS_ONE` finding.
- [ ] `generated_at` is later than the last commit touching `backend/app/api/v1/`, `backend/app/models/` or `frontend/src/`.
- [ ] `api_queries` has one row per `backend/app/api/v1/*.py` (69 files including `__init__.py` on 2026-10-03), `model_indexes` one row per model with `__tablename__` (197), `frontend_fetching` one row per `frontend/src` `.ts`/`.tsx` file (274 in the 2026-10-03 report; these counts are still changing).
- [ ] Each `MEDIUM` finding has been reviewed and is either remediated in its owning module or listed as accepted, with a reason, in the sign-off notes (section 7). The 2026-10-03 report has 94: 35 `UNBOUNDED_QUERY`, 34 `PAGINATION`, 2 `INDEX_ALIGNMENT`, 23 `FRONTEND_FETCHING`.
- [ ] The 35 `LOW` `QUERY_EXECUTION` and 5 `LOW` `JOIN_COMPLEXITY` findings have been scanned for repeated-query patterns; any real N+1 that the AST rule cannot see (for example a query inside a helper called from a loop) is fixed or recorded.

### C. Shared rule

- [ ] `python -m pytest tests/test_audit_rules.py -q -k query` exits 0 (the 5 loop-query tests, the only ones in that file with `query` in their name: inside `for` body, inside comprehension element, iterable not reported, query after loop not reported, no API module issues a query per iteration).
- [ ] `performance_query_audit.py` still reads `from audit_rules import loop_queries` after any regeneration, or `scripts/P057.ps1` has been updated to embed the AST rule.

### D. Hardening pinned by this batch

- [ ] `GET /rbac/history`, `GET /security/history`, `GET /observability/history`, `GET /production-readiness/history`, `GET /release-acceptance/history` each contain `.order_by(<Model>.created_at.desc()).limit(500)` (or a `limit` query parameter with an upper bound).
- [ ] `rbac_roles`, `security_events`, `observability_services`, `production_readiness_assessments`, `release_acceptances` declare `tenant_id` with `index=True`.
- [ ] `GET /access/roles` loads permission codes with one `IN (...)` query, not one query per role (`CHANGELOG.md` "Fixed").

### E. Remediation decisions (README Known Gaps)

- [ ] A list-endpoint pagination convention (`limit`/`offset` or `page`/`page_size`, default and maximum sizes, response envelope) is written in `docs/api/pagination.md`, and `backend/app/core/pagination.py` either implements it or is removed.
- [ ] Each of the 35 modules that still has GET routes with `select(` and no `.limit(` (the 2026-10-03 `UNBOUNDED_QUERY` list in `API.md` section 7) has an owner and a target batch, or a recorded acceptance (for example registers that must be read whole for statutory retention).
- [ ] `role_permissions.permission_id` is indexed by a new migration (`team_members.membership_id` is already indexed by `0052_access_team_fields`) and both models declare the matching `index=True`, or the acceptance reason (small, admin-only tables) is recorded.
- [ ] The five `.limit(500)` history caps either gain `offset`/`limit` parameters or the acceptance reason is recorded.

### F. Scanner correctness (optional for acceptance, required for the next hardening round)

- [ ] `UNBOUNDED_QUERY`/`PAGINATION` evaluate per route function (AST) rather than per file.
- [ ] `FRONTEND_FETCHING` ignores function definitions and counts call sites in `frontend/src/pages/**` and `components/**` only.
- [ ] `INDEX_ALIGNMENT` recognises `Index(...)`, `UniqueConstraint` leading columns and `op.create_index`.
- [ ] `LARGE_RESPONSE` and `ORDERING` are either implemented or removed from `SPEC.md` section 5.

---

## 5. Required verification commands

Run from the repository root unless stated. None was executed in this review.

```bash
# Full batch verification (writes the reports; re-run only with the regeneration warning in mind)
powershell -ExecutionPolicy Bypass -File D:\pracspherev3\pracROC\scripts\P057.ps1
# or with another checkout:
powershell -ExecutionPolicy Bypass -File scripts\P057.ps1 -Root D:\other\checkout

# Audit only, exactly as the generator invokes it (backend venv first, else python on PATH)
D:\pracspherev3\pracROC\backend\.venv\Scripts\python.exe D:\pracspherev3\pracROC\scripts\audit\performance_query_audit.py
python scripts/audit/performance_query_audit.py

# Regression tests
cd backend && python -m pytest tests/test_performance_query_hardening.py tests/test_recent_query_index_markers.py -q
cd backend && python -m pytest tests/test_audit_rules.py -q

# Frontend checks the generator runs
cd frontend && npx tsc --noEmit

# Report inspection without re-running
head -14 docs/audits/pr057-performance-query-hardening.md
grep -c '"severity": "MEDIUM"' docs/audits/pr057-performance-query-hardening.json
grep -o '"category": "[A-Z_]*"' docs/audits/pr057-performance-query-hardening.json | sort | uniq -c
```

---

## 6. Evidence to capture

| Evidence | Where |
| --- | --- |
| Console transcript of `scripts/P057.ps1` showing seven `PASS:` lines and the completion banner | attach to the sign-off record |
| Regenerated `docs/audits/pr057-performance-query-hardening.json` and `.md` with their `generated_at` | commit |
| Commit hash of the tree audited | sign-off notes (the report does not record it) |
| pytest summary line for the three PR-057 tests and the five loop-query tests | sign-off notes |
| Decision list for the 94 Medium findings (remediated / accepted with reason / deferred to batch) | sign-off notes, section 7 |
| For any remediation that adds a migration (FK indexes): the new revision id and `alembic heads` output showing one head | `MIGRATION.md` update + sign-off notes |
| At least one EXPLAIN plan and request timing for the largest tenant listing in a production-like dataset | `docs/operations/monitoring.md` or an attached file; required by the report's own "Interpretation" section |

---

## 7. Review notes

Free text for the reviewer: accepted findings with reasons, deferred items with target batch, deviations from the criteria above.

```text
(empty)
```

---

## 8. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Backend lead | | | |
| Database owner | | | |
| Frontend lead | | | |
| Release manager | | | |
| Product owner | | | |
