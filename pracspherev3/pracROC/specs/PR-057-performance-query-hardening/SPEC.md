# PR-057-performance-query-hardening — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-057 |
| Name | Performance & Query Hardening |
| Product | PracROC |
| Status | Built (audit runner, reports, tests) / Partial (rule precision, remediation) — see README Status table |
| Priority | High (release-gate input) |
| Type | Hardening batch: static audit, evidence, regression tests; no domain feature |
| Dependencies | PR-052 (audit pattern, `audit_rules.py`); PR-004, PR-047…PR-051 (inspected modules); consumed by PR-060 |

---

## 2. Purpose

Find, from source alone and before any load test, the places where PracROC's cost grows with tenant data volume without a bound: list endpoints that return every row, queries issued once per loop iteration, join-heavy or `db.execute`-heavy modules, models whose foreign keys have no index, and frontend files with dense API-call markers. Record the result as versioned evidence (`docs/audits/pr057-performance-query-hardening.{json,md}`) that the PR-060 final release gate consumes, and pin the batch's own hardening (bounded history listings, indexed `tenant_id`) with regression tests.

The original `SPEC.md` written by `scripts/P057.ps1` listed nine categories and a review checklist for list endpoints (`.limit(...)`, `page/page_size`, `offset/limit`, bounded history caps, tenant filters, indexed foreign-key filters, repeated `db.execute(...)` inside loops, nested frontend Promise/fetch patterns) and the rule "HIGH/CRITICAL findings should be resolved before release". This document keeps those facts and states how far the runner implements them.

---

## 3. Objectives

1. Run with the standard library only, from any working directory, against the repository that contains the script (`ROOT = Path(__file__).resolve().parents[2]`).
2. Scan three source sets: `backend/app/api/v1/*.py`, `backend/app/models/*.py` (files with `__tablename__`, excluding `__init__.py` and `base.py`), `frontend/src/**/*.ts|tsx`.
3. Emit findings in fixed categories with fixed severities and derive a two-state overall status.
4. Write machine-readable (JSON) and human-readable (Markdown) evidence with a UTC `generated_at`.
5. Make `N_PLUS_ONE` a true positive: a query inside the body of a loop or comprehension, never a query used as the iterable or a query in the next function (`audit_rules.loop_queries`).
6. Keep the most recent module routers' `/history` listings bounded and their primary models' `tenant_id` indexed, and prove both with tests.
7. Leave a remediation backlog for the owning batches (README Known Gaps).

---

## 4. Scope

### In

- `scripts/audit/performance_query_audit.py` and its import of `loop_queries` from `scripts/audit/audit_rules.py`.
- `backend/tests/test_performance_query_hardening.py`, `backend/tests/test_recent_query_index_markers.py`.
- `docs/audits/pr057-performance-query-hardening.json`, `.md`, `docs/audits/PR057-README.md`.
- `scripts/P057.ps1` verification block (TypeScript compile, corruption scan, backend import, `alembic upgrade head`, the two tests, the audit, report existence).
- The `.limit(500)` caps already present in `rbac.py`, `security.py`, `observability.py`, `production_readiness.py`, `release_acceptance.py` history routes.

### Out

- Remediating the Medium/Low findings in the owning modules; a shared pagination helper (`backend/app/core/pagination.py` is a placeholder); caching (`backend/app/core/redis.py` is a placeholder); connection-pool and statement-timeout tuning; EXPLAIN plans, request timings and load tests; frontend rendering performance (PR-058); tenant-isolation, authorization and migration-safety audits (PR-052, PR-055, PR-056).

---

## 5. Domain model and business rules

The audit's domain is findings, not tenant data. Values below are quoted from `performance_query_audit.py`.

**Finding** — `{"severity", "category", "path", "message", "evidence"}`; `evidence` is `None` unless the rule supplies a string.

**Severities** (vocabulary in `summary()`): `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`. Only `HIGH`, `MEDIUM`, `LOW` are produced.

**Categories and rules as built** (per scanned file; counts are plain substring counts unless stated):

| Category | Severity | Rule | Message |
| --- | --- | --- | --- |
| `UNBOUNDED_QUERY` | MEDIUM | `@router.get(` >= 1 and `select(` >= 1 and `.limit(` == 0 | "GET/list API module has select() calls but no .limit() marker." |
| `PAGINATION` | MEDIUM | `@router.get(` >= 3 and `.limit(` == 0 and `.offset(` == 0 | "Module has several GET routes but no obvious pagination markers." |
| `JOIN_COMPLEXITY` | LOW | `.join(` >= 4; evidence `joins=N` | "Module contains several joins; review query plans and indexes." |
| `QUERY_EXECUTION` | LOW | `db.execute(` >= 8; evidence `db.execute=N` | "Module contains many db.execute calls; review for repeated-query patterns." |
| `N_PLUS_ONE` | HIGH | each `(line, call)` from `loop_queries(text)`; evidence `line N: db.execute(` | "Database query issued once per loop iteration." |
| `INDEX_ALIGNMENT` | MEDIUM | model file with `__tablename__`, `ForeignKey(` >= 2 and `index=True` == 0; evidence = table name | "Model has multiple foreign keys but no index=True markers." |
| `FRONTEND_FETCHING` | LOW | `Promise.all(` >= 3; evidence `Promise.all=N` | "Many Promise.all blocks; review page-level over-fetching." |
| `FRONTEND_FETCHING` | MEDIUM | regex `(?:apiClient\.(?:get\|post\|put\|patch\|delete)\|list[A-Z]\w+\()` >= 10 matches; evidence `calls=N` | "High API-call density in one frontend source file." |
| `LARGE_RESPONSE`, `ORDERING` | — | not implemented | — |

**Loop-query rule** (`audit_rules.loop_queries`): parse the module with `ast`; for every `For`/`AsyncFor` (body), `While` (test + body), list/set/generator/dict comprehension (element, `ifs`, and the `iter` of every generator after the first), report each call whose receiver is `db` or `session` and whose attribute is one of `execute`, `get`, `scalar`, `scalars`, `query`. The iterable of a `for` loop and of a comprehension's first generator runs once and is excluded.

**Overall status** (`summary()`): `blocking_findings = CRITICAL + HIGH`; `status = "BLOCKED"` if blocking else `"PASS_WITH_REVIEW"`. There is no third state: a run with zero findings is still `PASS_WITH_REVIEW` and its Markdown says "No findings detected by this performance baseline."

**Rule of release** (original SPEC, unchanged): HIGH/CRITICAL findings should be resolved before release. MEDIUM/LOW findings require review and either remediation in the owning module or a recorded acceptance.

---

## 6. Architecture and flow

```text
scripts/P057.ps1 (optional wrapper, 7 checks)
  |-- npx tsc --noEmit                      (frontend/)
  |-- corruption scan  ^\s*/api/  =\s*#  https?:/(?!/)   (frontend/src/**/*.ts|tsx)
  |-- python -c "import app.main"           (backend/)
  |-- python -m alembic upgrade head        (backend/)
  |-- python -m pytest tests/test_performance_query_hardening.py tests/test_recent_query_index_markers.py
  |-- python scripts/audit/performance_query_audit.py
  |       |-- scan_api_queries()      backend/app/api/v1/*.py        -> api_queries[] + findings
  |       |     \-- audit_rules.loop_queries(text)  (AST)             -> N_PLUS_ONE
  |       |-- scan_model_indexes()    backend/app/models/*.py        -> model_indexes[] + findings
  |       |-- scan_frontend_fetching() frontend/src/**/*.ts|tsx      -> frontend_fetching[] + findings
  |       |-- summary(findings)                                      -> severity_counts, blocking_findings, status
  |       \-- write docs/audits/pr057-performance-query-hardening.{json,md}; print status to console
  \-- report existence check
        \-- consumed by scripts/audit/final_release_gate.py (REQUIRED_AUDITS)
```

The runner has no dependency on the backend package, a database, Node or network. Only the wrapper's other checks need `backend/.venv` (or `python` on `PATH`), PostgreSQL and `npx`.

---

## 7. Data model summary

No tables, columns or migrations. The JSON report is the only persisted structure (excerpt from the 2026-10-02 report; the report regenerated on 2026-10-03T11:31:20 UTC has the same shape, 69 / 197 / 274 inventory rows and `"severity_counts": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 94, "LOW": 40, "INFO": 0}`):

```json
{
  "generated_at": "2026-10-02T19:23:27.721072+00:00",
  "api_queries": [{"file": "backend\\app\\api\\v1\\rbac.py", "get_routes": 8, "selects": 16, "executes": 16, "limits": 1, "offsets": 0, "joins": 3}],
  "model_indexes": [{"file": "backend\\app\\models\\team_member.py", "table": "team_members", "foreign_keys": 2, "indexed_columns": 0}],
  "frontend_fetching": [{"file": "frontend\\src\\api\\rbac.ts", "promise_all": 0, "api_call_markers": 11}],
  "findings": [{"severity": "MEDIUM", "category": "INDEX_ALIGNMENT", "path": "backend\\app\\models\\team_member.py", "message": "Model has multiple foreign keys but no index=True markers.", "evidence": "team_members"}],
  "summary": {"severity_counts": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 93, "LOW": 23, "INFO": 0}, "blocking_findings": 0, "status": "PASS_WITH_REVIEW"}
}
```

Paths are written with the OS separator of the machine that ran the audit (backslashes in the committed report). `DATABASE.md` describes what the model scan inspects and the two tables it flagged.

---

## 8. API summary

No endpoint is added or changed. `backend/app/api/router.py` (58 `include_router` calls) is untouched. `API.md` documents the per-module counters the API scan records, the 2026-10-02 inventory, the regenerated 2026-10-03 report and the pagination conventions that exist today (a `limit: int = Query(...)` parameter in 14 modules, of which 5 also take `offset`; `page`/`page_size` only in `GET /reports/company-mis`).

---

## 9. Frontend summary

No page, route, sidebar entry or API-client function is added. `App.tsx` and `app/navigation.ts` have no entry for this batch. `FRONTEND.md` documents the fetching scan, the TypeScript and corruption checks the generator runs, the flagged client files (23 in the 2026-10-03 report) and the caching defaults in `frontend/src/app/queryClient.ts` (`staleTime: 30_000`, `retry: 1`, `refetchOnWindowFocus: false`) and `frontend/src/hooks/useTenantQuery.ts`.

---

## 10. Platform-rule compliance

| Rule | How this batch meets it | Where it does not yet |
| --- | --- | --- |
| 3. Tenant isolation | Every flagged list route still filters `tenant_id == context.tenant.id`; the index scan complements isolation by checking FK indexes; the regression test requires `tenant_id` + `index=True` on five recent models | The audit does not check tenant filters itself (PR-052 does); the two unindexed FKs are on tenant-less join tables |
| 4. Audit sensitive changes | Reports carry a UTC `generated_at` and are committed as evidence | No record of who ran the audit or against which commit |
| 7. Database migrations | None required; the generator verifies `alembic upgrade head` | Proposed FK indexes (README Known Gaps 3) need a new migration |
| 10. Maker-checker | Findings require human review before release; status `PASS_WITH_REVIEW` is explicit about it | No workflow records the review decision; `PRODUCTION_SIGNOFF_CHECKLIST.md` line 10 is a manual box |
| 11. Acceptance checklist | `ACCEPTANCE.md` enumerates the generator's checks and report criteria | Not accepted; nothing executed in this review |
| 1, 2, 5, 6, 8, 9 (form logic, rules, AI review, evidence immutability, adapters, provenance) | Not applicable: no form, rule, AI, evidence document or integration code is touched | — |

---

## 11. Non-functional requirements

- Runner: standard library only, deterministic for a given tree (file order is `sorted()` for API and models; frontend order follows `rglob`), no network, UTF-8-SIG tolerant reads (undecodable files are treated as empty, not reported).
- Output: JSON indented 2; Markdown headed `# PracROC PR-057 Performance & Query Audit`; both overwritten in place on each run (previous evidence must be preserved by version control, not by the runner).
- Exit behaviour: the runner exits 0 regardless of status; only the generator's wrapper turns a failed check into `exit 1`.
- Consumption: `final_release_gate.py` must be able to parse the JSON as an object with a `findings` list (otherwise a CRITICAL `REPORT_PARSE` finding); `summary.severity_counts` is read only to catch a summary that claims more HIGH/CRITICAL findings than are listed, and a missing file makes the gate `INCOMPLETE`.

---

## 12. Risks and open questions

1. False confidence: file-level `.limit(` markers clear modules with many unbounded routes (README Known Gaps 2).
2. Noise: `FRONTEND_FETCHING` and `QUERY_EXECUTION` count definitions and calls indiscriminately; the signal-to-noise ratio will fall as modules grow (Known Gaps 4, 5).
3. Staleness: the report was regenerated on 2026-10-03T11:31:20 UTC, but the tree keeps changing and nothing enforces regeneration before sign-off (Known Gaps 10).
4. Regression: re-running `scripts/P057.ps1` reinstates the regex N+1 rule (Known Gaps 9).
5. Open: should list endpoints converge on `limit`/`offset` or `page`/`page_size`, and should a shared envelope (`items`, `total`, `limit`, `offset`) be introduced in `backend/app/core/pagination.py`? Both conventions exist today.
6. Open: what default and maximum page sizes are acceptable for statutory registers and filing history, which must remain fully readable for retention purposes?

---

## 13. Definition of done

- [ ] All generator checks exit 0 on a clean tree (not executed in this review).
- [ ] `docs/audits/pr057-performance-query-hardening.{json,md}` regenerated with a `generated_at` later than the last change to `backend/` or `frontend/`, status `PASS_WITH_REVIEW` or better, zero `N_PLUS_ONE`.
- [ ] Each MEDIUM finding either remediated in its owning module or recorded as accepted with a reason in the sign-off notes.
- [ ] `role_permissions.permission_id` indexed by migration (`team_members.membership_id` already is, via `0052_access_team_fields`) and both models mark the indexes, or the acceptance reason recorded.
- [ ] Shared pagination convention decided and documented in `docs/api/pagination.md`.
- [ ] `ACCEPTANCE.md` sign-off table completed by a human reviewer.
