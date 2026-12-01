# PR-057-performance-query-hardening — SECURITY.md

## 1. Purpose

Security view of PR-057. The batch adds no authentication, authorization or data-handling code; its security relevance is that unbounded tenant listings and per-row queries are an availability risk (one tenant's data volume can exhaust API time and memory for every tenant on the same process) and an exposure amplifier (a single over-broad response carries the whole register), and that the audit's own evidence feeds a fail-closed release gate. This document states how the audit relates to the platform's security controls, what it covers, what it does not, and the remaining gaps. Nothing was executed in this review.

---

## 2. Authentication

Unchanged. The runner is a local script with no network surface. The routes it inspects require `Authorization: Bearer <JWT>` through `backend/app/api/deps.py:get_current_user`, resolved inside `backend/app/core/tenancy.py:get_tenant_context`. No route is added or re-exposed.

---

## 3. Tenant isolation

- Every list route the audit flags filters `tenant_id == context.tenant.id`; the five capped history routes do so explicitly (`select(<History>).where(<History>.tenant_id == context.tenant.id)`). The audit itself does not verify tenant filters; that rule belongs to PR-052's `enterprise_audit.py` and `audit_rules.tenant_context_violations`.
- Isolation at the storage level is supported by `tenant_id` indexes: the regression test requires `index=True` on five recent models, and by static grep all 189 models with a `tenant_id` column index it. Without the index a tenant filter still isolates rows, but at the cost of a scan whose duration leaks the size of the whole table.
- The two `INDEX_ALIGNMENT` tables (`role_permissions`, `team_members`) have no `tenant_id`; they are scoped through their parents (`roles.tenant_id`, `teams.tenant_id`). Any direct query on them must join through the parent to stay tenant-scoped.
- Cross-tenant reference validation is out of scope here (PR-052/PR-056).

---

## 4. Authorization matrix

| Action | Required role / permission as built | Target |
| --- | --- | --- |
| Run `performance_query_audit.py` | anyone with repository read access and Python; no application credentials | CI service identity; results published to a protected location |
| Read `docs/audits/pr057-*.{json,md}` | repository read | same |
| `GET /api/v1/rbac/history`, `/security/history`, `/observability/history`, `/production-readiness/history`, `/release-acceptance/history` | tenant membership (`get_tenant_context`); no admin check on reads | history reads limited to admin/compliance roles via `require_permission_code` (PR-047) — these ledgers reveal who changed what |
| `POST /api/v1/security/history` | `require_security_admin(context)` | unchanged |
| Mutations in the modules the audit scans | module-local `require_admin` / `_require_access_admin` (`membership_role in {owner, admin, superuser}`) | PR-047 permission codes |
| Change `TENANT_CONTEXT_EXEMPTIONS` or the loop-query rule in `audit_rules.py` | code review | security review, as `docs/audits/README.md` already requires for exemptions |

---

## 5. Sensitive data and PII

- The reports contain file paths, counts and table names only; no tenant data, credentials or PII. They are safe to commit.
- The unbounded listings themselves return PII in bulk: directors and KMP (`DIN`, `PAN`, passport number, email, phone, address in `directors_kmp.py`), shareholders, client contacts. A request with no bound returns every record of the tenant in one response and in one log line of body size; bounding them reduces the blast radius of a leaked token or a mis-scoped export.
- `backend/app/core/middleware.py` logs `method`, `path`, `status`, `duration_ms` and `client` per request (path only, "query strings can carry tokens"), not bodies; response size and row counts are not logged, so an oversized response is visible only as a slow request.

---

## 6. Audit requirements

- Each run overwrites `generated_at`; prior evidence exists only in git history. The report records neither the commit hash nor the operator (`Planned`).
- `scripts/audit/final_release_gate.py` lists the PR-057 JSON in `REQUIRED_AUDITS` and fails closed: a missing file makes the gate status `INCOMPLETE` (`determine_status()`); unparsable JSON, a non-object payload or a missing findings list becomes a CRITICAL `REPORT_PARSE` finding (`invalid_report()`); a finding with a missing or unrecognised severity is counted as HIGH; and a summary that claims more HIGH/CRITICAL findings than the list contains adds a `REPORT_SUMMARY_MISMATCH` finding at that severity (`aggregate_findings()`; root `SECURITY.md` "Release gate"). A tampered-but-well-formed report is not detected; signing or CI-only generation is `Planned`.
- `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` line 10 requires a human to tick "PR-057 performance/query audit reviewed".

---

## 7. Input validation

- Runner: reads files only; a file that is not UTF-8 is treated as empty (not reported), which can hide a module from every rule. A syntax error in an API module makes `ast.parse` raise inside `loop_queries`, aborting the run with a traceback rather than a finding.
- Routers: where `limit`/`offset` parameters exist they are bounded by `Query(ge=..., le=...)`; FastAPI returns 422 outside the range. Free-text filters (`q`, `status`, `subject_reference`) are parameterised through SQLAlchemy; the audit does not look for raw SQL (`text(...)`), which would be a PR-056 concern.

---

## 8. Module-specific rules

- **Availability as a tenancy property.** All tenants share one FastAPI process and one SQLAlchemy pool (`create_engine(..., pool_pre_ping=True)`, default pool). An unbounded listing for a large tenant holds a connection and worker for the duration of the full scan and serialisation, delaying every other tenant; the 35 unbounded modules (`API.md` section 7) are therefore a cross-tenant denial-of-service surface, not only a latency issue.
- **Statutory registers must stay complete.** Bounding must be by pagination, never truncation, for registers, filing history and evidence listings (`DATABASE.md` section 9). A silent cap (like the five `.limit(500)` history routes) on a statutory register would be a correctness and compliance defect.
- **Evidence immutability** is unaffected: the audit writes only under `docs/audits/`.
- **AI human review, DSC secrets, portal user separation**: not touched by this batch.

---

## 9. Threats and mitigations

| Threat | As built | Mitigation / target |
| --- | --- | --- |
| Large tenant exhausts API worker time and memory through an unbounded list route | 35 modules unbounded; no statement timeout; only `duration_ms` logged, no response size | shared `limit`/`offset` with caps (`REQ-PQH-API-004`); PostgreSQL `statement_timeout`; log response size |
| N+1 under load multiplies connection use | known cases fixed (`access.py:list_roles`; on 2026-10-03 the `company_master.py` review loop, the `mca_intelligence.py` sync-state lookup and the `share_capital.py` shareholder validation, now one query each); AST rule reports `N_PLUS_ONE` as HIGH and blocks the gate | keep `test_api_modules_issue_no_query_per_loop_iteration` in the suite; extend the rule to helper calls |
| Missing index turns a tenant-scoped lookup into a table scan whose duration leaks table size | all `tenant_id` columns indexed (static); `role_permissions.permission_id` unindexed (`team_members.membership_id` indexed since `0052_access_team_fields`) | migration for the `permission_id` index |
| Stale or hand-edited report passes the gate | gate validates shape, not freshness or origin | CI-generated reports; record commit hash; compare `generated_at` with last source change |
| Regenerating the runner weakens detection (regex N+1) | `docs/audits/README.md` warns; nothing prevents it | update `scripts/P057.ps1` to embed the AST rule or mark the runner as hand-maintained |
| History ledgers readable by any tenant member | `get_tenant_context` only | permission-gated reads |

---

## 10. Security gaps

1. Request `duration_ms` is logged by `RequestContextMiddleware`, but there is no response-size, row-count or SQL-level timing telemetry and no slow-query log; the audit's "confirm with EXPLAIN plans and timings" cannot be satisfied from the repository alone.
2. No per-request or per-tenant rate limiting on list endpoints (`backend/app/core/rate_limit.py:AttemptLimiter` is instantiated in `auth.py` for login, password-reset, password-reset-confirm and password-change attempts only).
3. History reads are not permission-gated beyond membership.
4. The report is unsigned and lacks provenance; the gate trusts any well-formed file.
5. Decoding failures and `ast.parse` errors are handled unevenly (silent skip vs. crash), so a malformed module can either vanish from or abort the audit.
