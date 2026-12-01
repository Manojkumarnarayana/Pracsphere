# PR-052-enterprise-audit — SECURITY.md

## 1. Purpose

PR-052 is itself a security control: a static scan that enforces, at source level, the tenant-isolation rule, an authorization-guard convention and a ban on embedded secrets and dangerous constructs. This document states what the control checks and how, who may change it, what it does not detect, and the security properties of its own outputs. It stays consistent with root `SECURITY.md` ("Authorization and tenant isolation", "Release gate", "Known gaps"). Nothing was executed in this review (2026-10-03).

---

## 2. Authentication

The runner has no authentication: it is a local script reading the repository. It does not call the API, read `.env`, or hold credentials. The exempt-module controls it verifies are about the audited API's authentication: every non-public `auth.py` route and every `tenants.py` route must depend on `backend/app/api/deps.py:get_current_user` (Bearer JWT).

---

## 3. Tenant isolation

### 3.1 Rule enforced

A module in `backend/app/api/v1/` that declares at least one `@router.` route must contain `get_tenant_context` (`backend/app/core/tenancy.py`), the dependency that resolves `X-Tenant-ID` and verifies membership server-side (400 missing header, 404 unknown or inactive tenant, 403 non-member; superuser bypasses membership). Absence is HIGH `TENANT_ISOLATION` and blocks.

A second, weaker rule reports MEDIUM when the string `context.tenant.id` is absent, which is the marker every tenant-scoped query is expected to carry (`Model.tenant_id == context.tenant.id`).

### 3.2 Governed exemptions

Only `health.py`, `auth.py` and `tenants.py` may lack tenant context. Each exemption names a replacement control that `audit_rules.tenant_context_violations()` verifies from the syntax tree:

| Module | Replacement control | Failure → HIGH |
| --- | --- | --- |
| `health.py` | reaches no tenant data: no `app.models` / `app.repositories` / `app.services` import; no `select(`, `.query(`, `.scalars(` | any such import or marker |
| `auth.py` | only `login`, `refresh`, `logout`, `password_reset_request`, `password_reset_confirm` are public; all others depend on `get_current_user` | an undeclared unauthenticated route |
| `tenants.py` | every route depends on `get_current_user`; a route with a `tenant_id` parameter calls `get_membership` | an unauthenticated route, or a tenant-addressed route without a membership check |

`docs/audits/README.md`: "Adding a module to `TENANT_CONTEXT_EXEMPTIONS` is a security decision and needs review." `test_only_pre_tenant_modules_are_exempt` pins the set to the three names, so adding one fails the test until the test is changed in the same review.

### 3.3 What the rule does not prove

- Presence of `get_tenant_context` in a file does not prove every route in that file depends on it, nor that every query filters by `context.tenant.id`. A route-level check exists only for the exempt modules.
- Cross-tenant reference validation (a `client_id` in a body belonging to another tenant) is not inspected. That is the module batches' responsibility and PR-055's integrity scope.
- The committed INFO findings confirm the exemptions held on 2026-10-02; the working tree's `auth.py` (11 routes) and `tenants.py` (4 routes) were re-read on 2026-10-03 and still meet their controls by inspection.

---

## 4. Authorization matrix

### 4.1 Rule enforced on the audited API

A module with at least one mutating `@router.` route (`post`, `put`, `patch`, `delete`) must contain one of: `require_admin(`, `require_rbac_admin(`, `require_security_admin(`, `require_observability_admin(`, `require_permission`, `membership_role`. Absence is MEDIUM `AUTHORIZATION` (non-blocking). These correspond to the local `require_admin(context)` helpers most routers define (owner / admin / superuser), the PR-047/048/049 admin helpers, and `backend/app/core/permissions.py:require_permission` / `backend/app/core/rbac.py:require_permission_code`.

### 4.2 Matrix for the audit tooling itself

| Action | Required role / permission as built | Target |
| --- | --- | --- |
| Run `scripts/audit/enterprise_audit.py` | anyone with a checkout; no permission | CI service account plus release manager before sign-off |
| Run `scripts/P052.ps1` (writes files, runs Alembic against the configured DB) | anyone with a checkout and DB access | developers on local databases only; never against shared or production databases |
| Change `TENANT_CONTEXT_EXEMPTIONS` | code review (convention); test pins the set | security reviewer approval recorded in the PR |
| Change severities, patterns or the blocking rule | code review | security reviewer approval |
| Accept a MEDIUM finding without fixing | none recorded | disposition noted in `ACCEPTANCE.md` sign-off |
| Commit regenerated reports | anyone | same commit as the code they describe |

---

## 5. Sensitive data and PII

- The runner reads source only. It writes no user data.
- Findings quote up to 120 characters of a matched secret pattern as `evidence` (`match.group(0)[:120]`) into committed reports. If a real credential were ever present, the report would copy part of it into `docs/audits/`. Target: redact the value and keep only the pattern label, file and line.
- Reports embed the absolute local path (`"root": "D:\\pracspherev3\\pracROC"`) and Windows-style relative paths; this discloses the developer's directory layout but no secret.

---

## 6. Audit requirements

- The run is the audit event; `generated_at` (UTC) and `root` are its provenance. No actor identity is recorded. Target: add the git commit hash and, when available, the CI run identifier.
- Reports are overwritten per run; history exists only through version control. Compare committed reports across commits to see change.
- `scripts/audit/final_release_gate.py` fails closed on a missing, malformed or inconsistent PR-052 JSON (root `SECURITY.md`, "Release gate").

---

## 7. Input validation

- All inputs are repository files. Python files are parsed with `ast`, never imported or executed, so a malicious migration or router cannot run code through the audit.
- Text matching uses fixed regular expressions with no user input; no `eval`, no shell.
- `scripts/P052.ps1` executes `npx`, `python`, `alembic` and `pytest` from the repository; it should be run only from a trusted checkout.

---

## 8. Module-specific rules

### 8.1 Secrets and dangerous constructs (`scan_source`)

| Pattern | Severity | Rationale |
| --- | --- | --- |
| PEM private-key header | CRITICAL | a committed private key compromises JWT signing or TLS |
| `AKIA` + 16 chars | CRITICAL | AWS access-key ID |
| `password \| api_key \| secret \| token = "<12+ chars>"` | CRITICAL | embedded credential; 12-character floor avoids placeholders such as `"changeme"` |
| `eval(` | HIGH | code injection |
| `subprocess ... shell=True` | HIGH | command injection |
| `debug=True` | MEDIUM | debug mode; `backend/app/core/config.py` already refuses to start with `DEBUG=true` outside local environments |

Scope: `backend/app/**/*.py`, `frontend/src/**/*.{ts,tsx}`. Not scanned: `.env*` (`.env` is git-ignored and is not present in the working tree; `.env.example` is present at the root), `docker-compose*.yml`, `scripts/`, `backend/migrations/`, `backend/scripts/`, `backend/tests/`, `frontend/e2e/`. The committed report found no `SECRETS` or `SECURITY_PATTERN` finding in 683 files.

### 8.2 Frontend integrity

Three corruption signatures are HIGH because each would leave a non-compiling or broken frontend tree; they are integrity, not confidentiality, controls (see `FRONTEND.md` §3).

### 8.3 Evidence immutability, AI review, DSC secrets, portal separation

Not inspected by this batch. Those platform rules are checked, where at all, by the owning module's tests and by PR-055/PR-056.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap |
| --- | --- | --- |
| A new tenant-data router ships without tenant context | HIGH finding; `test_every_other_route_module_resolves_tenant_context` | test and audit run only on demand; no CI |
| A route is added to an exempt module without authentication | route-level control check → HIGH; synthetic tests prove detection | — |
| Someone widens the exemption list to silence a finding | test pins the set; README declares review | no tooling-enforced approval |
| Mutating router without any guard | MEDIUM marker check | file-level heuristic; a stray `membership_role` string satisfies it; self-service routes are false positives |
| Secret committed in source | CRITICAL patterns | limited scope and patterns; first match only; evidence may copy part of the secret |
| Report tampered or stale | gate validates structure, severities and summary-versus-findings counts (`REPORT_PARSE`, `REPORT_SUMMARY_MISMATCH`) | no freshness or signature check; `generated_at` is self-reported |
| Generator re-run reverts the runner | documented in `docs/audits/README.md` | not prevented |

---

## 10. Security gaps (remediation backlog)

1. Authorization rule is a text heuristic (false positives on `auth.py`, `tenants.py`, `notifications.py`; false negatives on any file containing a marker string). Needs per-route evaluation.
2. Tenant-context rule is file-level outside the three exempt modules; a mixed module with one unscoped route passes.
3. Secret scan scope excludes configuration, compose, scripts, migrations and tests; evidence may embed part of a matched secret.
4. No non-zero exit on `BLOCKED`; the generator's check passes as long as the script does not crash.
5. No CI execution (`.github/workflows/security.yml` is a placeholder) and no freshness check; the committed `BASELINE_PASS` describes a tree ten migrations and three API modules older than the current one.
6. Merge migration misread would surface as CRITICAL on re-run (a false alarm that still blocks the final gate).
