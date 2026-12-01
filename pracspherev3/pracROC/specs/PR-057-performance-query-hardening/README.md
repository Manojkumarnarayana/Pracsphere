# PR-057-performance-query-hardening — README.md

## Overview

**PR-057 — Performance & Query Hardening** is the sixth post-roadmap hardening batch (after PR-052 to PR-056). It adds no domain feature, no table, no migration, no endpoint and no screen. It adds a static source audit (`scripts/audit/performance_query_audit.py`) that reads the backend API modules, the SQLAlchemy models and the frontend TypeScript sources for query and fetching risks, two focused regression test files, generated JSON and Markdown evidence under `docs/audits/`, and a generator script (`scripts/P057.ps1`) whose verification block runs the TypeScript compile, a frontend corruption scan, a backend import check, `alembic upgrade head`, the two tests and the audit itself.

The audit answers one question from source alone: where does PracROC issue queries or fetches whose cost grows with tenant data volume without a bound? It reports unbounded `select()` modules, modules without pagination markers, queries issued once per loop iteration (N+1), join-heavy and `db.execute`-heavy modules, models with several foreign keys and no `index=True`, and frontend files with dense API-call markers. It measures nothing at runtime: no EXPLAIN plan, no request timing, no load test.

The batch's own remediation footprint was small and lives outside this folder: the five most recent module routers (`rbac.py`, `security.py`, `observability.py`, `production_readiness.py`, `release_acceptance.py`) cap their `/history` listings with `.limit(500)`, and their primary models index `tenant_id`. The two regression tests guard exactly those two facts. A later fix recorded in `CHANGELOG.md` removed the one real N+1 the audit family found (`GET /access/roles` now loads permission codes for all roles in one query). Three later loop queries found on 2026-10-03 (the company-master review loop in `company_master.py`, the sync-state lookup in `mca_intelligence.py`, the shareholder validation in `share_capital.py`) were also rewritten to one query each the same day.

Every status quoted in this folder is the one in the current reports (`docs/audits/pr057-performance-query-hardening.{md,json}`, regenerated 2026-10-03T11:31:20 UTC: `PASS_WITH_REVIEW`, 0 Critical / 0 High / 94 Medium / 40 Low / 0 Info). The previous committed report (2026-10-02T19:23:27 UTC, 93 Medium / 23 Low) is kept below as dated history where a comparison is useful. The rest of this folder is a static review of the working tree on 2026-10-03. An audit result is evidence of source-level review, not proof of production readiness.

---

## Specification ID

```text
PR-057
```

Requirement code used in this folder: `PQH` (for example `REQ-PQH-BE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Audit runner with three scans (`scan_api_queries`, `scan_model_indexes`, `scan_frontend_fetching`) and JSON + Markdown output | Built | `scripts/audit/performance_query_audit.py` (309 lines) |
| N+1 detection on the syntax tree (`loop_queries`) | Built | `scripts/audit/audit_rules.py` lines 211–271, imported by the runner (added after the generator; see Known Gaps 9) |
| `UNBOUNDED_QUERY` and `PAGINATION` rules | Partial | file-level text markers (`select(`, `.limit(`, `.offset(`); one `.limit(` anywhere clears the whole module (Known Gaps 2) |
| `JOIN_COMPLEXITY` and `QUERY_EXECUTION` rules | Built (count heuristics) | `.join(` >= 4 and `db.execute(` >= 8 per module, both LOW |
| `INDEX_ALIGNMENT` rule | Partial | counts `index=True` only; ignores `Index(...)` in `__table_args__`, `UniqueConstraint` and `op.create_index` (Known Gaps 3) |
| `FRONTEND_FETCHING` rule | Partial | counts `apiClient.<verb>` and `list[A-Z]\w+(` occurrences; matches function definitions in `frontend/src/api/*.ts` (Known Gaps 4) |
| `LARGE_RESPONSE` and `ORDERING` categories | Planned | named in the original SPEC, never emitted by the runner |
| Severity model and overall status (`BLOCKED` / `PASS_WITH_REVIEW`) | Built | `summary()`; `CRITICAL` and `INFO` are never produced |
| Committed reports | Built | `docs/audits/pr057-performance-query-hardening.json` (119 KB), `.md` (953 lines), `docs/audits/PR057-README.md`; regenerated 2026-10-03T11:31:20 UTC |
| Bounded `/history` listings in the five PR-047…PR-051 routers | Built | `.limit(500)` at `rbac.py:796`, `security.py:423`, `observability.py:570`, `production_readiness.py:407`, `release_acceptance.py:169` |
| `tenant_id` indexed on the five PR-047…PR-051 primary models | Built | `backend/app/models/{rbac_role,security_event,observability_service,production_readiness_assessment,release_acceptance}.py` |
| Regression tests | Partial | `backend/tests/test_performance_query_hardening.py` (2 tests), `test_recent_query_index_markers.py` (1 test); text-marker assertions only |
| Shared pagination helper and list-response envelope | Planned | `backend/app/core/pagination.py` is a 2-line placeholder; each module declares its own `limit`/`offset` (`reports.py` uses `page`/`page_size`) |
| Remediation of the 94 Medium findings | Partial | 11 of the 44 modules flagged on 2026-10-02 now carry `.limit(` and dropped out of the 2026-10-03 report (35 `UNBOUNDED_QUERY` / 34 `PAGINATION` remain; see API.md section 7); both `INDEX_ALIGNMENT` findings still fire (`team_members.membership_id` is now indexed by migration `0052_access_team_fields`, but neither model declares `index=True`) |
| Runtime measurement (EXPLAIN, timings, load test) | Planned | nothing in the repository |
| Continuous execution | Planned | `.github/workflows/*.yml` are manual-trigger placeholders |
| Generator verification block | Built | `scripts/P057.ps1` lines 526–637 |

---

## Scope

- A repeatable, dependency-free source audit of query and fetching cost drivers across `backend/app/api/v1/*.py`, `backend/app/models/*.py` and `frontend/src/**/*.{ts,tsx}`.
- Nine named finding categories (seven emitted today) with fixed severities and a two-state overall status.
- JSON and Markdown evidence written to `docs/audits/`, consumed by the PR-060 final release gate (`REQUIRED_AUDITS` in `scripts/audit/final_release_gate.py`).
- Two regression tests that pin the batch's own hardening: bounded history listings and indexed `tenant_id` on the most recent modules.
- Generator verification: `npx tsc --noEmit`, frontend corruption scan, `import app.main`, `alembic upgrade head`, the two tests, the audit, report existence.

## Out of Scope

- Fixing the Medium and Low findings (each belongs to the owning module's batch; this folder carries the backlog).
- Database tuning, connection-pool sizing, statement timeouts, caching (`backend/app/core/redis.py` is a placeholder) and background workers (`backend/app/workers/*` are placeholders).
- Frontend bundle size, rendering performance and accessibility (PR-058).
- Load testing, EXPLAIN plan capture and production telemetry (PR-049 observability tables record service metadata, not query timings).
- Tenant-isolation and authorization audits (PR-052, PR-056) and migration safety (PR-055); PR-057 reuses only `loop_queries` from the shared rules.

---

## Dependencies

Upstream:

- `PR-052-enterprise-audit` — establishes the audit-runner pattern, the report location and `scripts/audit/audit_rules.py`, whose `loop_queries()` this runner imports.
- `PR-004-users-access` — owns `role_permissions` and `team_members`, the two models the `INDEX_ALIGNMENT` rule flags.
- `PR-047-enterprise-rbac`, `PR-048-audit-security`, `PR-049-observability`, `PR-050-production-readiness`, `PR-051-release-acceptance` — the routers and models the two regression tests inspect.
- `PR-050-production-readiness` and `PR-051-release-acceptance` list "performance" as readiness and acceptance evidence; this batch is the source-level part of that evidence.

Downstream:

- `PR-060-final-release-gate` — fails closed if `docs/audits/pr057-performance-query-hardening.json` is missing or malformed and aggregates its severities.
- `PR-058-frontend-ux-accessibility` — the generator names it as the next batch; it audits the same `frontend/src` tree for different properties.
- `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` line 10: "PR-057 performance/query audit reviewed".

---

## As-Built Implementation Map

| Artefact | Path | Notes |
| --- | --- | --- |
| Generator script | `scripts/P057.ps1` | 668 lines; writes 6 files (this folder's original `README.md` and `SPEC.md`, the runner, two tests, `docs/audits/PR057-README.md`), then runs 7 checks |
| Audit runner | `scripts/audit/performance_query_audit.py` | `scan_api_queries`, `scan_model_indexes`, `scan_frontend_fetching`, `summary`, `markdown`, `main` |
| Shared rules | `scripts/audit/audit_rules.py` | `loop_queries(text)`, `_repeated_nodes`, `_is_db_query`; `DB_SESSION_NAMES = {"db", "session"}`, `DB_QUERY_METHODS = {"execute", "get", "scalar", "scalars", "query"}` |
| Models | none added | the model scan reads every `backend/app/models/*.py` with a `__tablename__` (197 in the 2026-10-03 report and the working tree; 184 in the 2026-10-02 report) |
| Migration | none | see `MIGRATION.md`; the generator runs `alembic upgrade head` as a verification step only |
| Schemas | none | — |
| Router | none | `backend/app/api/router.py` is not touched; the API scan reads all `backend/app/api/v1/*.py` (69 including `__init__.py` in the 2026-10-03 report; 66 on 2026-10-02) |
| Frontend pages | none | the frontend scan reads `frontend/src/**/*.ts` and `*.tsx` (274 files in the 2026-10-03 report; 245 on 2026-10-02) |
| Frontend API client | none | 23 client modules under `frontend/src/api/` are flagged in the 2026-10-03 report (from `directorsKmp.ts`, 27 markers, down to `entities.ts`, `observability.ts`, `rbac.ts`, 11 each); the 2026-10-02 report flagged three (`directorsKmp.ts`, `rbac.ts`, `shareholders.ts`) |
| Tests | `backend/tests/test_performance_query_hardening.py`, `backend/tests/test_recent_query_index_markers.py` | 3 test functions; shared-rule tests for `loop_queries` live in `backend/tests/test_audit_rules.py` lines 191–246 |
| Reports | `docs/audits/pr057-performance-query-hardening.json`, `docs/audits/pr057-performance-query-hardening.md`, `docs/audits/PR057-README.md` | regenerated on every run; current versions dated 2026-10-03T11:31:20 UTC (previous: 2026-10-02T19:23:27 UTC) |
| Gate consumer | `scripts/audit/final_release_gate.py` line 24 | the JSON file name is in `REQUIRED_AUDITS` |

---

## Known Gaps

Numbered remediation backlog. Items 1–5 are findings or their root causes; 6–11 are scanner limits and process gaps. Latest result: `PASS_WITH_REVIEW`, 0 Critical / 0 High / 94 Medium / 40 Low / 0 Info (regenerated 2026-10-03T11:31:20 UTC; the 2026-10-02 report had 93 Medium / 23 Low).

1. **35 API modules list without a bound.** Every module in the current `UNBOUNDED_QUERY` list (35 files, from `ai_drafting.py` to `work.py`; the `PAGINATION` list is the same minus `mca_intelligence.py`, which has one GET route) returns `list(db.execute(stmt).scalars().all())` from at least one GET route with no `.limit()`. The 2026-10-02 report listed 44; 11 of those (`access`, `ai_compliance`, `automation`, `billing`, `communications`, `company_master`, `financial_statements`, `fixed_assets`, `integrations`, `reports`, `xbrl`) have since added `limit`/`offset` query parameters, and two new modules (`document_templates.py`, `mca_intelligence.py`) joined the list. There is no shared helper: `backend/app/core/pagination.py` contains only the comment `# pagination`, and the only paged list endpoint that returns a total is `GET /reports/company-mis` (`GET /search` returns a total of the grouped hits it returns; `GET /notifications/summary` returns counts, not a page).
2. **The bound check is per file, not per route.** `scan_api_queries()` clears a module when the text `.limit(` appears anywhere in it. `rbac.py` has 9 GET routes and one `.limit(500)` (the history route), so its other eight listings are unreported. The same holds for the four other history-capped routers and for every module in item 1 that added one bounded route.
3. **`role_permissions` and `team_members` have no index on their second foreign key.** Both PR-004 join tables declare two `ForeignKey(...)` columns and a `UniqueConstraint` on `(role_id, permission_id)` / `(team_id, membership_id)`. The unique constraint indexes lookups by the leading column only, and `backend/migrations/versions/0004_users_access.py` creates no index on either table. Since the committed report, migration `0052_access_team_fields.py` (2026-10-03, `down_revision = "0051_release_acceptance"`) now creates `ix_team_members_team_id` and `ix_team_members_membership_id`, so only `role_permissions.permission_id` remains unindexed in the migration chain. The rule still flags both tables because neither model declares `index=True` (`team_member.py` was not updated to mirror the migration). Remaining fix (`Planned`): a migration adding `ix_role_permissions_permission_id`, plus `index=True` on `role_permission.py:permission_id` and on both `team_member.py` foreign keys so model and schema agree.
4. **`FRONTEND_FETCHING` flags client definition files, not pages.** The regex `list[A-Z]\w+\(` matches `export async function listRoles(` as readily as a call site, so all 23 findings in the 2026-10-03 report (three on 2026-10-02) are `frontend/src/api/*.ts` modules whose only content is function definitions. Page-level fetch behaviour (`useTenantQuery` keys, `staleTime`, duplicate queries across components) is not examined at all.
5. **The 35 `QUERY_EXECUTION` and 5 `JOIN_COMPLEXITY` Low findings carry no actionable detail.** They say only that a module has >= 8 `db.execute(` or >= 4 `.join(` occurrences (`access.py` joins=8, `clients.py` 5, `entities.py` 4, `rbac.py` 4, `reports.py` 4). The 2026-10-02 report had 23 and 0.
6. **Two documented categories are never emitted.** `LARGE_RESPONSE` and `ORDERING` appear in the original `SPEC.md` and in no code path. `CRITICAL` and `INFO` severities are likewise never produced, so the Markdown always prints `Critical: 0` and `Info: 0`.
7. **The five history caps are fixed and unpageable.** `.limit(500)` with no `offset` means a tenant with more than 500 history rows can never read the older ones through the API; `rbac.py` alone offers a `subject_reference` filter.
8. **No runtime evidence exists.** The runner's own "Interpretation" section says bottlenecks must be confirmed with EXPLAIN plans, request timings, load tests and production-like data; none of these artefacts exist in the repository, and `backend/app/core/database.py` configures only `pool_pre_ping=True` (no pool size, overflow or statement timeout).
9. **Regenerating overwrites the shared-rule wiring.** `scripts/P057.ps1` embeds the original runner, whose N+1 rule is the regex `for\s+.+?:[\s\S]{0,500}?db\.execute\(` (it matched from any `for` loop into the next function). The working tree imports `audit_rules.loop_queries` instead. Re-running the generator reverts this (warning recorded in `docs/audits/README.md`).
10. **Nothing detects a stale report.** The 2026-10-03T11:31:20 UTC report inventories 69 API modules, 197 models and 274 frontend files, matching the working tree at that time, but the tree is still changing. No check compares `generated_at` with the tree, and `.github/workflows/*.yml` are `workflow_dispatch` placeholders, so the audit runs only by hand. History: on 2026-10-03 a loop query in the company-master review loop (`company_master.py`) made `test_audit_rules.py::test_api_modules_issue_no_query_per_loop_iteration` fail (708 passed, 1 failed); it was fixed the same day together with the sync-state lookup in `mca_intelligence.py` and the shareholder validation in `share_capital.py` (one query each), the full backend suite then ran 710 passed, 0 failed, and the regenerated report has no `N_PLUS_ONE` finding.
11. **Regression tests are text-marker tests.** `test_recent_history_endpoints_are_bounded` passes when `.limit(` appears anywhere in a file that contains `/history`; `test_recent_tenant_models_index_tenant_id` passes when `tenant_id` and `index=True` both appear anywhere in a model file. Neither executes the runner against a fixture tree or asserts the `BLOCKED` derivation.

---

## Mock Screens

PR-057 has no screens. No folder under `specs/mockscreens/` and no prompt under `specs/mockscreens/prompts/` belongs to this batch.

Context only: the three API clients flagged in the 2026-10-02 report (still flagged on 2026-10-03, among 23) serve the screens in `specs/mockscreens/04-directors-kmp/` (`4.3 director-details.png`, `4.4 directors-list.png`; prompts `specs/mockscreens/prompts/04-directors-kmp/director-details.md`, `directors-list.md`), `specs/mockscreens/05-share-capital/5.5 shareholders-members.png` (prompt `specs/mockscreens/prompts/05-share-capital/shareholders-members.md`) and `specs/mockscreens/23-users-access/23.3 permissions-matrix.png`, `23.4 roles.png` (prompts `specs/mockscreens/prompts/23-users-access/permissions-matrix.md`, `roles.md`). None of them shows audit findings and none is in scope here.

---

## Document Index

| File | Content |
| --- | --- |
| `README.md` | This overview, status, implementation map, known gaps |
| `SPEC.md` | Specification: purpose, the three scans and nine categories, severity model, flow, platform-rule compliance, definition of done |
| `REQUIREMENTS.md` | `REQ-PQH-*` requirements with Built / Partial / Planned status and evidence |
| `ACCEPTANCE.md` | Acceptance criteria, verification commands, evidence to capture, sign-off table (not accepted) |
| `API.md` | No endpoints; what `scan_api_queries()` inspects per module, the committed inventory, pagination conventions as built |
| `DATABASE.md` | No schema change; what `scan_model_indexes()` inspects, the two index findings, `tenant_id` index coverage |
| `FRONTEND.md` | No screens; `scan_frontend_fetching()`, the TypeScript and corruption checks, caching as built |
| `BACKEND.md` | Runner and shared-rule layout, every function, the generator's checks, planned items |
| `SECURITY.md` | Unbounded queries as an availability and exposure risk; what the audit covers and misses |
| `TESTING.md` | Test inventory with every test function, commands, manual smoke script |
| `MIGRATION.md` | No migration; the `alembic upgrade head` verification step and the chain as it stands |
| `CHECKLIST.md` | Implementation checklist with statically verified items ticked |

---

## Related Documentation

- `../../docs/audits/README.md` — shared audit evidence context, including the "Loop queries (PR-057)" rule and the regeneration warning.
- `../../docs/audits/pr057-performance-query-hardening.md` — the committed Markdown report; `../../docs/audits/PR057-README.md` — its one-paragraph index.
- `../../docs/api/pagination.md`, `../../docs/api/conventions.md` — `pagination.md` records today's list-endpoint behaviour and proposes the target convention (not yet adopted in code).
- `../../docs/architecture/database-architecture.md`, `../../docs/database/schema-overview.md`, `../../docs/database/tenancy.md` — the schema the index scan inspects.
- `../../docs/operations/monitoring.md`, `../../docs/operations/observability.md` — where runtime query evidence would be captured.
- `../../docs/testing/strategy.md`, `../../docs/testing/backend.md` — where the regression tests sit.
- `../../docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` — line 10 consumes this audit.
- `../../SECURITY.md` — "Release gate" section (fail-closed report handling).
- `../../CHANGELOG.md` — entries for the `GET /access/roles` N+1 fix and the move of the runners to syntax-tree rules.
- `../../DESIGN.md` — frontend design system (not changed by this batch).
- Sibling specs: `../PR-052-enterprise-audit/README.md`, `../PR-055-database-integrity/README.md`, `../PR-056-security-auth-hardening/README.md`, `../PR-058-frontend-ux-accessibility/README.md`, `../PR-060-final-release-gate/README.md`, `../PR-004-users-access/README.md`, `../PR-047-enterprise-rbac/README.md`.
