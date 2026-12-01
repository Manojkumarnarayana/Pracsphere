# PR-056-security-auth-hardening — BACKEND.md

## 1. Purpose

Describe the backend side of the batch as it exists in the working tree: the audit runner function by function, the shared syntax-tree rules it imports, how severities and the overall status are derived, how to run it, what the generator verifies, and the hardened modules under `backend/app` that the first audit run and the follow-up fixes touched. Everything here was read from source on 2026-10-03; nothing was executed.

---

## 2. Module layout

```text
scripts/
├── P056.ps1                               generator: writes files below, runs verification checks
└── audit/
    ├── audit_rules.py                     shared AST rules (PR-052/054/055/056/057)
    ├── security_auth_audit.py             PR-056 runner (495 lines)
    └── final_release_gate.py              PR-060 consumer of the JSON report
docs/audits/
├── pr056-security-auth-hardening.json     report (inventories + findings + summary)
├── pr056-security-auth-hardening.md       report (human form)
├── PR056-README.md                        evidence note
└── README.md                              shared rules, exemptions
backend/tests/
├── test_security_auth_hardening.py        batch test (static)
├── test_privileged_route_guards.py        batch test (static)
├── test_security_hardening.py             behavioural tests for the fixes
└── test_audit_rules.py                    rule tests (shared)
backend/app/                               audited and hardened code
├── main.py                                headers, CORS, docs gating
├── core/{config,security,rate_limit,tenancy,permissions,rbac,exceptions,middleware,logging}.py
├── api/deps.py                            get_db, get_current_user
├── api/v1/auth.py                         identity routes (exempt module)
├── api/v1/tenants.py                      tenant directory (exempt module)
└── api/v1/*.py                            50–53 mutating modules with require_* guards
```

---

## 3. The runner — `scripts/audit/security_auth_audit.py`

Constants: `ROOT = parents[2]` of the script, `BACKEND`, `APP = backend/app`, `API = app/api/v1`, `CORE = app/core`, `OUTPUT = docs/audits`. Imports `tenant_context_exemption`, `tenant_context_violations` from `audit_rules` (same directory, found through `sys.path[0]`).

| Function | Reads | Produces | Findings |
|---|---|---|---|
| `add(findings, severity, category, path, message, evidence=None)` | — | appends a finding dict | — |
| `read_text(path)` | file as `utf-8-sig` | text, or `""` on `UnicodeDecodeError` | — |
| `scan_auth_files` | `core/*.py`, `api/v1/*.py` whose lower-cased text contains any of `auth token password membership permission security session jwt` | rows `{file, tenant_context, membership_marker, token_marker, password_marker}` | `HIGH AUTHENTICATION` only if no file qualifies |
| `scan_route_guards` | `api/v1/*.py` with ≥1 `@router.(post|put|patch|delete)(` | rows `{file, mutating_routes, guard_marker, tenant_context, tenant_context_exemption}` | exempt + violations → `HIGH PRIVILEGED_ROUTE` each; exempt + clean → `INFO TENANT_IDENTITY`; else no marker → `HIGH PRIVILEGED_ROUTE`; no `get_tenant_context` → `HIGH TENANT_IDENTITY` |
| `scan_security_patterns` | `app/**/*.py` | rows `{file, hits}` for files with ≥1 hit | `CRITICAL SECRET_HANDLING` (private key, credential literal), `HIGH CRYPTO` (`md5(`, `sha1(`), `HIGH DEBUG_EXPOSURE` (`debug=True`), `HIGH CORS` (wildcard origins/methods); evidence = first match, 160 chars |
| `scan_token_expiry` | `app/**/*.py` mentioning token/jwt | list of files | `HIGH TOKEN` when `encode(`/`create_access_token`/`jwt.encode` present and none of `exp expires expiration timedelta` |
| `scan_password_hashing` | `app/**/*.py` mentioning password | list of files | `CRITICAL PASSWORD` for `hashlib.md5`/`hashlib.sha1`; `LOW PASSWORD` for non-`schema` paths without `password_hash hash_password verify_password bcrypt argon2 passlib` |
| `scan_privileged_bypasses` | `app/**/*.py` with a quoted `owner`/`admin`/`superuser` | list of files | `INFO AUTHORIZATION` when `membership_role` also present |
| `summary(findings)` | findings | `{severity_counts, blocking_findings, status}` | — |
| `markdown(report)` | report | Markdown text: header, severity summary, inventory counts, one `### SEVERITY - CATEGORY` block per finding with path, message, evidence; "Interpretation" footer | — |
| `main()` | — | writes JSON (indent 2) and Markdown; prints paths, status, counts | — |

Order of execution in `main()`: auth files → route guards → patterns → token expiry → password hashing → privileged bypasses, so findings in the report appear in that order (the 2026-10-03T11:31:19 report starts with the route-guard findings in module order — `INFO TENANT_IDENTITY` for `auth.py`, `HIGH PRIVILEGED_ROUTE` for `notifications.py`, `INFO TENANT_IDENTITY` for `tenants.py` — then seven `LOW PASSWORD`, then 53 `INFO AUTHORIZATION`).

### 3.1 Severity and status logic

```python
severity_counts = {CRITICAL, HIGH, MEDIUM, LOW, INFO}   # MEDIUM is never emitted
blocking_findings = CRITICAL + HIGH
status = "BLOCKED" if blocking_findings else "PASS_WITH_REVIEW"
```

The process exit code is 0 regardless of status. `final_release_gate.py` reads `summary.severity_counts` and `findings`, treats `CRITICAL`/`HIGH` as blocking and a malformed or inconsistent report as `CRITICAL` (`REPORT_PARSE`).

### 3.2 Differences from the generator's embedded copy

`scripts/P056.ps1` embeds the original runner. The working-tree runner differs: it imports `audit_rules`, records `tenant_context_exemption` per row, and evaluates `auth.py`/`tenants.py` through `tenant_context_violations` instead of reporting them `HIGH`. Re-running `P056.ps1` would overwrite the runner with the original and reintroduce two false `HIGH` findings per exempt module (`docs/audits/README.md`, "Regenerating the runners").

---

## 4. Shared rules — `scripts/audit/audit_rules.py`

- `TENANT_CONTEXT_EXEMPTIONS`: `health.py` (`NO_TENANT_DATA`), `auth.py` (`USER_SCOPED`, five `public_routes`), `tenants.py` (`USER_SCOPED`, `membership_path_param="tenant_id"`).
- `route_functions(tree)`: yields `(FunctionDef, method)` for decorators on `router` or any `*_router` with method in `get post put patch delete`.
- `tenant_context_violations(module_name, text)`: parses the module with `ast`; for `NO_TENANT_DATA` checks imports against `app.models`, `app.repositories`, `app.services` and the text against `select(`, `.query(`, `.scalars(`; for `USER_SCOPED` checks each route's `Depends(...)` names for `get_current_user` and, when the route takes the membership parameter, that it calls `get_membership`.
- `loop_queries`, `migration_operations`: used by PR-057 and PR-055, not by this runner.

---

## 5. Running the audit

```bash
# From the repository root (what the generator does, with the backend venv when present)
backend/.venv/Scripts/python.exe scripts/audit/security_auth_audit.py
python scripts/audit/security_auth_audit.py
```

Output: `Security audit JSON: …/docs/audits/pr056-security-auth-hardening.json`, `Security audit Markdown: …`, `Status: …`, `Severity counts: {...}`. No arguments, no environment variables, no database.

Generator verification sequence (`scripts/P056.ps1`, all gated, exit 1 on any FAIL): `npx tsc --noEmit` → frontend corruption scan → `python -c "import app.main"` → `python -m alembic upgrade head` → `python -m pytest tests/test_security_auth_hardening.py tests/test_privileged_route_guards.py` → runner → report existence. Python is `backend/.venv/Scripts/python.exe` when it exists, else `python`.

---

## 6. Hardened modules as built

### 6.1 `core/config.py`

`Settings` (pydantic-settings, `env_file="../.env"`). `LOCAL_ENVIRONMENTS = {development, dev, local, test, testing}`; `ALLOWED_JWT_ALGORITHMS = {HS256, HS384, HS512}`; `INSECURE_JWT_SECRETS` (two placeholders); `MIN_JWT_SECRET_LENGTH = 32`. `_validate_security_settings` (model validator) always enforces the algorithm; outside local environments it raises `ValueError("Insecure configuration for APP_ENV=…")` listing every problem. Throttle settings: `login_max_attempts=5`, `login_ip_max_attempts=50`, `login_attempt_window_seconds=900`, `password_reset_max_requests=5`, `password_reset_window_seconds=900`. Token lifetimes: `access_token_minutes=15`, `refresh_token_days=30`, `password_reset_minutes=30`.

### 6.2 `core/security.py`

`pwd_context = CryptContext(schemes=["bcrypt"])`; `hash_password`, `verify_password`; `_DUMMY_PASSWORD_HASH` and `burn_password_verification` for constant-time unknown-account handling; `create_access_token(user_id)` with `sub, iat, exp, type="access"`; `decode_access_token` with `options={"require": ["exp","iat","sub"]}` and a `type` check; `generate_opaque_token` (`secrets.token_urlsafe(48)`); `hash_opaque_token` (SHA-256 hex — the only `hashlib` use in the auth path, not a password hash).

### 6.3 `core/rate_limit.py`

`AttemptLimiter(max_attempts, window_seconds)`: per-key `deque` of monotonic timestamps under a lock; `is_blocked`, `retry_after`, `record`, `reset`, `clear`; `MAX_TRACKED_KEYS = 50_000` with a sweep that drops the oldest half. In-process only.

### 6.4 `api/deps.py`, `core/tenancy.py`

`get_current_user`: Bearer parsing, `decode_access_token`, active-user lookup; 401 on every failure. `get_tenant_context`: header → UUID → active tenant → active membership (superuser bypass) → `TenantContext(tenant, membership_role, user, membership)`.

### 6.5 `core/permissions.py`, `core/rbac.py`

`require_permission(code)` returns a dependency that short-circuits for `owner`/`superuser`, denies when the membership has no `role_id`, and otherwise selects `Permission.code` joined through `RolePermission` and `Role` filtered by the caller's single `role_id` and tenant. `effective_permission_codes` / `require_permission_code` do the same over the PR-047 `rbac_*` tables for one membership. Neither is currently used as a route dependency by any `api/v1` router.

### 6.6 `api/v1/auth.py`

Five module-level limiters (`login_account_limiter`, `login_client_limiter`, `password_reset_limiter`, `password_reset_confirm_limiter`, `password_change_limiter`); helpers `_client_address`, `_reject_if_throttled` (429 + `Retry-After`), `_as_utc`, `_session_read`, `_record_account_event` (fan-out `SecurityAuditEvent` per active membership, caller commits). Handlers: `login`, `refresh`, `logout`, `me`, `update_me`, `change_password`, `list_sessions`, `current_session`, `revoke_session`, `password_reset_request`, `password_reset_confirm`. Business rules enforced: same 401 for unknown and wrong password; account counter reset on success; refresh rotation before the active-user check; new password must differ from the current one; other sessions revoked on change (caller's kept only via its own refresh token, filtered by `user_id`); reset links consumed on change and on confirm; reset confirm locks the token row and uses one message for every unusable link.

### 6.7 `main.py`, `core/exceptions.py`, `core/middleware.py`, `core/logging.py`

Security headers middleware (`SECURITY_HEADERS`, `Cache-Control: no-store` under the API prefix, HSTS outside local), explicit `CORSMiddleware` lists, docs URLs gated by `is_local_environment`. Exception handlers produce `detail` + `error{code,message,request_id}`; 422 drops `input`; 500 is fixed text. `RequestContextMiddleware` assigns/echoes `X-Request-ID`, logs method, path (no query string), status, duration, client, and converts escaped exceptions into the standard 500 inside the header middlewares. `logging.py` redacts keys matching `SENSITIVE_KEY_MARKERS`.

---

## 7. Error handling in the runner

- Undecodable files are treated as empty (no finding, silently excluded from inventories).
- A syntax error in an exempt module would raise from `ast.parse` inside `tenant_context_violations` and abort the run with a traceback (no report written). Non-exempt modules are never parsed.
- Missing `core/` or `api/v1/` directories are skipped in `scan_auth_files` and produce the single `HIGH AUTHENTICATION` finding.

---

## 8. Target-state items not built (`Planned`)

| Item | Note |
|---|---|
| Per-route guard evaluation (`route_functions` + `Depends` inspection) in `scan_route_guards` | Would remove whole-file marker false positives/negatives |
| Owner-scoped resolution for `notifications.py` (an audited exemption in `audit_rules.py`, or another control) | Open team security decision; the 2026-10-03T11:31:19 run reports it `HIGH PRIVILEGED_ROUTE` and the PR-056 status is `BLOCKED` until it is resolved |
| Quoted-claim expiry markers (`"exp"`) or AST payload inspection in `scan_token_expiry` | Current `exp` substring also matches `exception`/`expected`, so the rule is unlikely to fire |
| Redis-backed `AttemptLimiter` store | `core/redis.py` placeholder |
| Enforcement of tenant `SecuritySettings` in login/refresh | `settings.py:get_effective_security_controls` reports all `False` |
| Login / refresh / logout / failed-login security events | Not written by `auth.py` |
| Central audit service, workers, mail delivery for reset links | `backend/app/audit/*`, `workers/*`, `integrations/**` are placeholders |
| Runner test against a fixture tree asserting on the JSON summary | No such test |
