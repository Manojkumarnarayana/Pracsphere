# PR-053-integration-e2e-hardening — ACCEPTANCE.md

## 1. Purpose

This document defines the observable conditions under which **PR-053 — Integration & End-to-End Hardening** may be accepted, and records the sign-off. Acceptance is a human decision taken after the verification commands below have been run and their evidence captured. This review (2026-10-03) was static; no command was executed, and every quoted status is read from the report files in the working tree.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

State on 2026-10-03: the report of 2026-10-02 was `BLOCKED` with 4 HIGH findings (missing `filing_register.py` and `srn.py` under `backend/app/api/v1/`, and the two flows that named them). The working-tree runner has been corrected to name `filings.py` / `filing_references.py`, and the regenerated `docs/audits/pr053-integration-e2e.md` (2026-10-03T08:47:21) is `PASS_WITH_REVIEW` with no finding; the PR-060 gate lists no PR-053 blocker (it was `READY_FOR_SIGNOFF` at 2026-10-03T08:47:52Z; the 11:31:30Z re-run is `BLOCKED` by one HIGH from PR-056 on `notifications.py`, unrelated to this batch). Acceptance remains open: the correction is uncommitted, `scripts/P053.ps1` still embeds the uncorrected runner, the runtime commands below have not been run for this review, the Playwright foundation is not runnable, and no reviewer has signed.

---

## 3. Dependencies

- [PR-052-enterprise-audit](../PR-052-enterprise-audit/README.md) — evidence pattern and shared `docs/audits/` folder.
- [PR-021-filing-register](../PR-021-filing-register/README.md) and [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md) — the routers (`filings.py`, `filing_references.py`) whose names the audit must agree with.
- PR-005 … PR-051 — every audited module.
- [PR-060-final-release-gate](../PR-060-final-release-gate/README.md) — consumes this batch's JSON report.

---

## 4. Acceptance criteria

### 4.1 Audit runner

- [ ] `scripts/audit/integration_e2e_audit.py` exists and runs from the repository checkout with the backend interpreter.
- [ ] Running it writes `docs/audits/pr053-integration-e2e.json` and `docs/audits/pr053-integration-e2e.md` and prints `Status:` and `Severity counts:` lines.
- [ ] Every name in `BACKEND_MODULES` and `FLOW_REQUIREMENTS` exists under `backend/app/api/v1/`, or is an accepted alias of a registered router.
- [ ] All 17 `FRONTEND_ROUTE_MARKERS` are present in `frontend/src/App.tsx`.
- [ ] All 10 flows report `PASS`.
- [ ] `latest_migration_ok` is `true` and the check validates the real head, not only the pinned `0051` file.
- [ ] All 11 expected model files are present.
- [ ] `summary.status` is `PASS_WITH_REVIEW` with `HIGH = 0` and `CRITICAL = 0`.
- [ ] The audit exits non-zero when `summary.status` is `BLOCKED`.

### 4.2 Regression tests

- [ ] `backend/tests/test_integration_hardening.py` passes (3 tests).
- [ ] `backend/tests/test_cross_module_reference_conventions.py` passes (2 tests).
- [ ] The module list in `test_critical_backend_modules_exist` agrees with the audit's `BACKEND_MODULES` for every name that is expected to exist.

### 4.3 Playwright foundation

- [ ] `frontend/e2e/pr053-shell-smoke.spec.ts` and `frontend/e2e/pr053-critical-navigation.spec.ts` exist.
- [ ] `frontend/playwright.config.ts` declares `testDir`, and a `baseURL` or `webServer`, so `npm run test:e2e` discovers and runs the two specs.
- [ ] The navigation spec runs with an authenticated storage state and visits all 17 audited routes including `#filings`.
- [ ] Both specs pass against the dev server.

### 4.4 Generator verification block (`scripts/P053.ps1`)

- [ ] `npx tsc --noEmit` passes in `frontend/`.
- [ ] The frontend corruption scan finds no line matching `^\s*/api/`, `=\s*#` or `https?:/(?!/)`.
- [ ] `python -c "import app.main"` passes in `backend/`.
- [ ] `python -m alembic upgrade head` passes in `backend/`.
- [ ] The focused pytest run passes.
- [ ] Both report files exist after the audit.

### 4.5 Final gate

- [ ] `docs/audits/pr060-final-release-gate.md` regenerated after the fix lists no blocking finding sourced from `pr053-integration-e2e.json`.

### 4.6 Documentation

- [ ] The 12 files in this folder describe the audit as built and the remediation taken.
- [ ] `scripts/P053.ps1` embeds the corrected runner, or is retired, so a re-run cannot restore `filing_register.py` / `srn.py`.

---

## 5. Required verification commands

Run from the repository root unless stated. The generator uses `backend\.venv\Scripts\python.exe` when it exists, otherwise `python`.

```bash
# Audit (direct invocation, as the generator does it)
backend/.venv/Scripts/python.exe scripts/audit/integration_e2e_audit.py

# Focused tests
cd backend && python -m pytest tests/test_integration_hardening.py tests/test_cross_module_reference_conventions.py -q

# Backend import and migrations
cd backend && python -c "import app.main"
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads

# Frontend
cd frontend && npx tsc --noEmit
cd frontend && npm run build
cd frontend && npm run test
cd frontend && npm run test:e2e        # requires playwright.config.ts to be configured

# Final gate after remediation
backend/.venv/Scripts/python.exe scripts/audit/final_release_gate.py
```

Do not re-run `scripts/P053.ps1` to regenerate the report: it overwrites this folder's README, SPEC and ACCEPTANCE and the audit runner, tests and specs.

---

## 6. Evidence to capture

- Console output of the audit run (`Status:` and `Severity counts:` lines).
- The regenerated `docs/audits/pr053-integration-e2e.md` header (Generated, Overall status) and Flow Results.
- pytest summary line for the two focused files.
- `alembic heads` output showing one head.
- Playwright HTML or list reporter output for the two specs.
- The regenerated `docs/audits/pr060-final-release-gate.md` "Blocking Findings" section.
- The diff of whichever remediation option was chosen (audit list change, router rename or alias modules).

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Engineering lead | | | |
| QA / release | | | |
| Security reviewer | | | |
| Product owner | | | |
