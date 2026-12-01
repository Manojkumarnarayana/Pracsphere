# PR-052-enterprise-audit — README.md

## Overview

**PR-052 — Enterprise Audit & Hardening Baseline** is the first post-roadmap hardening batch after PR-051. It adds no domain feature. It adds a static source audit (`scripts/audit/enterprise_audit.py`), two focused regression test files, generated JSON and Markdown evidence under `docs/audits/`, and a generator script whose verification block runs the TypeScript compile, a frontend corruption scan, a backend import check, `alembic upgrade head`, the baseline tests and the audit itself.

The batch's purpose is to create the evidence baseline that PR-053 to PR-060 build on. It audits five things: the Alembic migration chain, the backend API module inventory and its tenant-isolation and authorization markers, risky source patterns and embedded secrets, frontend file integrity, and the size of the backend test inventory.

PR-052 does not claim the application is production-ready. An audit result is evidence of source-level review, not proof of production readiness. Every status quoted in this folder is the one in the committed reports; nothing was re-run in this review (static review of the working tree on 2026-10-03).

---

## Specification ID

```text
PR-052
```

Requirement code used in this folder: `EAU` (for example `REQ-EAU-BE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Audit runner with five scans and JSON + Markdown output | Built | `scripts/audit/enterprise_audit.py` |
| Syntax-tree rules shared with PR-054 to PR-057 (tenant-context exemptions, loop queries, migration operations) | Built | `scripts/audit/audit_rules.py` (added after the generator; see Known Gaps 7) |
| Migration-chain validation (parse, duplicate revision, missing parent, single head, PR-051 present) | Partial | `scan_migrations()`; merge migrations with a tuple `down_revision` are misread (Known Gaps 1) |
| API inventory with tenant-context and authorization markers | Partial | `scan_api()`; counts only `@router.` decorators, text-marker heuristics (Known Gaps 2, 3) |
| Tenant-context exemptions verified route by route | Built | `audit_rules.TENANT_CONTEXT_EXEMPTIONS`, `tenant_context_violations()` |
| Secret and risky-pattern scan | Partial | `scan_source()`; first match per pattern per file, limited scope (Known Gaps 4) |
| Frontend corruption scan (Python and PowerShell variants) | Built | `scan_frontend()`; `scripts/P052.ps1` "Frontend corruption scan" block |
| Test-inventory size check | Built | `scan_tests()` (MEDIUM when fewer than 10 `test_*.py`) |
| Baseline regression tests | Built | `backend/tests/test_enterprise_audit_baseline.py` (3 tests), `backend/tests/test_audit_rules.py` (18 tests) |
| Committed evidence reports | Built | `docs/audits/pr052-enterprise-audit.json`, `docs/audits/pr052-enterprise-audit.md` (generated 2026-10-02T19:23:18 UTC, `BASELINE_PASS`) |
| Consumption by the final release gate | Built | `scripts/audit/final_release_gate.py` lists `pr052-enterprise-audit.json` in `REQUIRED_AUDITS` |
| Continuous execution (CI) | Planned | `.github/workflows/security.yml` is a manual-trigger placeholder |
| Report freshness check against the working tree | Planned | none; the committed report predates 10 new migrations, 3 new API modules and 29 new test files |
| Database schema, API endpoints, frontend screens | Not applicable | PR-052 adds none |

Nothing in this table was executed. `Built` means the code was read in the working tree.

---

## Scope

- Repository integrity audit of the backend and frontend source trees.
- Backend API module inventory (routes, mutations, tenant-context and tenant-filter markers).
- Alembic migration-chain validation from the migration files, without a database.
- Tenant-isolation source scan with governed exemptions for the pre-tenant modules `health.py`, `auth.py`, `tenants.py`.
- Authorization-marker scan on modules that declare mutating routes.
- Secret and risky-pattern scan (private keys, AWS access keys, embedded credentials, `eval(`, `subprocess ... shell=True`, `debug=True`).
- Frontend corruption scan for three known corruption signatures.
- Focused regression tests that pin the runner, the latest hardening migrations and API modules, and the shared rules.
- Generated JSON and Markdown audit reports with an overall status (`BASELINE_PASS` or `BLOCKED`).

---

## Out of Scope

- Runtime testing of any endpoint, migration or page (PR-053 covers integration and end-to-end).
- API contract validation against Pydantic schemas (PR-054).
- Database integrity (foreign keys, indexes, `drop_column` safety) beyond chain validity (PR-055).
- Authentication and session hardening (PR-056), query performance (PR-057), frontend accessibility (PR-058), backup and DR (PR-059).
- Fixing the findings. PR-052 reports; later batches remediate.
- A central audit-log service. `backend/app/audit/{events,middleware,service}.py` are 1–2 line placeholders; this batch does not change that.

---

## Dependencies

**Upstream (what the audit inspects or relies on)**

- PR-001-foundation: `backend/app/main.py` (import check), `backend/app/api/v1/health.py` (exempt module).
- PR-002-authentication: `backend/app/api/v1/auth.py` (exempt module; `get_current_user` is the replacement control).
- PR-003-tenancy: `backend/app/core/tenancy.py:get_tenant_context` (the marker every tenant route must carry), `backend/app/repositories/tenants.py:get_membership`, `backend/app/api/v1/tenants.py`.
- PR-047-enterprise-rbac and PR-048-audit-security: the `require_rbac_admin(` / `require_security_admin(` / `require_permission` markers the authorization scan recognises.
- PR-051-release-acceptance: `0051_release_acceptance` must exist in the migration chain or the scan reports HIGH.

**Downstream (what relies on PR-052)**

- PR-054, PR-055, PR-056, PR-057 import `scripts/audit/audit_rules.py` (shared rules).
- PR-060-final-release-gate reads `docs/audits/pr052-enterprise-audit.json` and fails closed if it is missing or malformed.
- `docs/audits/README.md` documents the exemption table and the regeneration warning.

---

## As-Built Implementation Map

| Component | Path | Notes |
| --- | --- | --- |
| Generator script | `scripts/P052.ps1` (771 lines) | Writes 5 files, then runs 7 verification checks; exits 1 on any failure |
| Audit runner | `scripts/audit/enterprise_audit.py` (479 lines) | `scan_migrations`, `scan_api`, `scan_source`, `scan_frontend`, `scan_tests`, `markdown`, `main` |
| Shared rules | `scripts/audit/audit_rules.py` (296 lines) | `TENANT_CONTEXT_EXEMPTIONS`, `tenant_context_violations`, `loop_queries`, `migration_operations` |
| Models | none | no tables |
| Migration | none | no schema change |
| Schemas | none | no Pydantic models |
| Router | none | no endpoints |
| Frontend pages | none | no hash routes in `frontend/src/App.tsx`, no entries in `frontend/src/app/navigation.ts` |
| Frontend API client | none | |
| Tests | `backend/tests/test_enterprise_audit_baseline.py`, `backend/tests/test_audit_rules.py` | file-system and AST tests; no database fixture |
| Reports | `docs/audits/pr052-enterprise-audit.json`, `docs/audits/pr052-enterprise-audit.md` | regenerated on every run; committed |
| Shared evidence context | `docs/audits/README.md` | team-maintained |

---

## Known Gaps

Numbered remediation backlog. Items 1–6 are scanner defects or limits; 7–10 are process gaps. Latest committed result: `BASELINE_PASS`, 0 Critical / 0 High / 2 Medium / 0 Low / 3 Info (not re-run in this review).

1. **Merge migrations are misread.** `parse_migration()` returns `down_revision` as whatever `ast.literal_eval` yields. `backend/migrations/versions/0053_mockscreen_merge.py` declares a nine-element tuple. `scan_migrations()` adds the tuple itself to `referenced`, so none of the nine `0052_*` revisions counts as referenced; by static reading a re-run would report CRITICAL "Missing down_revision target." for the merge file and HIGH "Expected exactly one migration head." with ten heads, and the status would flip to `BLOCKED` although the chain is a valid Alembic merge. The scanner must flatten tuple and list parents.
2. **Authorization scan is a file-level text heuristic.** A module passes if the string `membership_role` or any `require_*` marker appears anywhere in the file; it fails if none does, even when every mutation is scoped to the caller. The two committed MEDIUM findings (`auth.py`, `tenants.py`) are of this kind, and `backend/app/api/v1/notifications.py` (7 routes, 4 mutations, all filtered by `context.user.id`) would receive a third on re-run. Needs per-route AST evaluation like `tenant_context_violations()`. The same kind of text-marker rule in PR-056 (`guard_markers` in `scripts/audit/security_auth_audit.py`) reports `notifications.py` as HIGH `PRIVILEGED_ROUTE` in the 2026-10-03T11:31:19Z run, which makes the PR-060 gate `BLOCKED`; its four POST routes only mark the caller's own notifications (every query goes through `own_notifications(context)`), so the finding is a rule limitation awaiting a security decision (for example an audited owner-scoped exemption), not a confirmed vulnerability.
3. **Route inventory counts only `@router.` decorators.** `scan_api()` uses `@router\.(get|post|put|patch|delete)`; routes on `probe_router` in `health.py` (`""`, `/live`, `/ready`) are not counted (report shows 1 route; 4 are declared). `audit_rules.route_functions()` already handles `*_router`; `scan_api()` should use it.
4. **Secret scan limits.** One finding per pattern per file (first match only); files that fail UTF-8 decoding are skipped silently; `.env*`, `docker-compose*.yml`, `scripts/`, `backend/migrations/` and `backend/scripts/` are outside the scanned set; the credential regex requires the literal to be 12+ characters.
5. **Severity `LOW` is never emitted.** The runner's vocabulary has five levels but no rule produces `LOW`; the Markdown always prints `Low: 0`.
6. **`scan_tests()` measures count only.** Ten files is the only threshold; it says nothing about what the tests cover.
7. **Regenerating overwrites the shared-rule wiring.** `scripts/P052.ps1` embeds the original runner, which has no `audit_rules` import and no exemption logic (every tenant-less module was HIGH). Re-running the generator reverts `enterprise_audit.py` (warning recorded in `docs/audits/README.md`).
8. **The committed report is stale.** It inventories 50 migration files, 66 API modules and 79 test files; the working tree on 2026-10-03 has 60, 69 and 108 (test count at the time of this review; it is still growing). No check compares report `generated_at` to the tree.
9. **No continuous execution.** `.github/workflows/security.yml` is a `workflow_dispatch` placeholder that echoes a string; the audit runs only when someone executes the generator or the script by hand.
10. **Baseline tests are shallow.** `test_enterprise_audit_baseline.py` asserts file existence and that four function names appear in the runner text. Nothing executes the scanner against fixture trees or asserts the `BLOCKED` / `BASELINE_PASS` derivation.

---

## Mock Screens

PR-052 has no screens. No folder under `specs/mockscreens/` and no prompt under `specs/mockscreens/prompts/` belongs to this batch.

Context only: the operational screens whose data this audit would eventually feed are `specs/mockscreens/24-settings/24.6 system-health.png` (prompt `specs/mockscreens/prompts/24-settings/system-health.md`) and `specs/mockscreens/24-settings/24.4 security-settings.png` (prompt `specs/mockscreens/prompts/24-settings/security-settings.md`). Neither shows audit findings today and neither is in scope here.

---

## Document Index

| File | Content |
| --- | --- |
| `README.md` | This overview, status, implementation map, known gaps |
| `SPEC.md` | Specification: purpose, scans, rules, severity model, flow, platform-rule compliance, definition of done |
| `REQUIREMENTS.md` | `REQ-EAU-*` requirements with Built / Partial / Planned status and evidence |
| `ACCEPTANCE.md` | Acceptance criteria, verification commands, evidence to capture, sign-off table (not accepted) |
| `API.md` | No endpoints; what the API scan audits per module and how it appears in the report |
| `DATABASE.md` | No schema change; what the migration scan inspects and the chain as committed and as it stands now |
| `FRONTEND.md` | No screens; the frontend corruption scan, the TypeScript check and their patterns |
| `BACKEND.md` | Runner and shared-rules module layout, every function, outputs, planned items |
| `SECURITY.md` | The audit as a security control: exemption governance, what it detects, what it misses |
| `TESTING.md` | Test inventory with every test function, commands, manual smoke script |
| `MIGRATION.md` | No migration; the `alembic upgrade head` verification step and chain notes |
| `CHECKLIST.md` | Implementation checklist with statically verified items ticked |

---

## Related Documentation

- `../../docs/audits/README.md` — shared audit evidence context and the exemption table.
- `../../docs/audits/pr052-enterprise-audit.md` — the committed Markdown report.
- `../../docs/security/security-model.md`, `../../docs/architecture/multi-tenancy.md`, `../../docs/database/tenancy.md` — tenancy model the tenant-isolation scan enforces.
- `../../docs/database/migrations.md` — migration conventions the chain scan assumes.
- `../../docs/testing/strategy.md`, `../../docs/testing/backend.md` — where the baseline tests sit.
- `../../docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` — the sign-off that consumes the audit evidence.
- `../../SECURITY.md` — "Release gate" and "Known gaps" sections.
- `../../CHANGELOG.md` — entry recording the move of the runners to syntax-tree rules.
- Sibling specs: `../PR-051-release-acceptance/README.md`, `../PR-053-integration-e2e-hardening/README.md`, `../PR-054-api-contract-validation/README.md`, `../PR-055-database-integrity/README.md`, `../PR-056-security-auth-hardening/README.md`, `../PR-057-performance-query-hardening/README.md`, `../PR-060-final-release-gate/README.md`.
