# PR-058-frontend-ux-accessibility — SECURITY.md

## 1. Purpose

Describe the security aspects of a batch that adds a source audit and no runtime feature: what the audit's `SOURCE_HYGIENE` and `RAW_IDENTIFIER` rules mean as security signals, what the audit must not leak, how the frontend it audits handles authentication and tenancy, and what remains open. Read against the working tree on 2026-10-03; consistent with root `SECURITY.md`; nothing executed.

---

## 2. Authentication

The audit runner has no authentication: it is a local script with filesystem access that reads `frontend/src` and writes `docs/audits/`. Whoever can run Python in the checkout can run it. No credential, token or `.env` value is read by the runner. The generator's verification steps that need the backend (`import app.main`, `alembic upgrade head`) read the backend `.env` through `backend/app/core/config.py`, as any backend run does.

The frontend the audit inspects authenticates with Bearer JWTs stored by `frontend/src/store/authStore.ts` under `pracroc-auth` in `localStorage` or `sessionStorage` ("remember me"); the axios client in `frontend/src/api/client.ts` attaches `Authorization: Bearer <token>` and `X-Tenant-ID`, and refreshes once on 401 (`/api/v1/auth/refresh`, shared in-flight promise). Root `SECURITY.md` records the known gap that script running in the page can read those tokens. The audit has no rule about token handling.

---

## 3. Tenant isolation

- The report contains no tenant data: only repository-relative paths and source snippets of at most 200 characters.
- The audit does not verify tenant scoping in the frontend. The convention it would check is `frontend/src/hooks/useTenantQuery.ts`: query keys are `['tenant', tenantId, ...key]` and queries are disabled until an organisation is selected, so switching organisation cannot serve another tenant's cached rows. Pages that use `useQuery` directly, or the legacy `useEffect` + `useState` pattern (which keeps rows in component state across an organisation switch until the component remounts), bypass that protection. A rule for this is `Planned` (REQ-FUX-TEN-001).
- `AuthBootstrap` selects the first tenant from `listTenants()` when none is active; the server still verifies membership on every request through `X-Tenant-ID` (`backend/app/core/tenancy.py`), so a stale client-side tenant cannot read another tenant's data, but it can produce confusing 403s. Not an audit concern; noted for completeness.

---

## 4. Authorization matrix

| Action | Required role / permission as built | Target |
| --- | --- | --- |
| Run the audit | filesystem access to the checkout | CI service account; developers locally |
| Regenerate and commit the reports | Git write access | release engineer; reports attached to a release record |
| Read the reports | repository read access | same; a read-only release-evidence endpoint is `Planned` (API.md 6) |
| Sign off the PR-058 line in `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` | human reviewer | frontend lead + accessibility reviewer (ACCEPTANCE.md 7) |
| Change a rule or threshold | edit the runner | code review; the generator's embedded copy must be updated too |

No frontend action is permission-gated in the UI today (`frontend/src/app/permissions.ts` is a placeholder); authorization is enforced server-side (`require_admin` in most routers, `require_permission` / `require_permission_code` where wired). The audit does not check for unguarded destructive buttons; `Planned`.

---

## 5. Sensitive data and PII

| Concern | As built |
| --- | --- |
| Secrets in the report | Evidence strings are source snippets. A hard-coded secret inside a `.tsx` file within the first 180/200 characters of a matched element would be copied into both reports. There is no secret filter; PR-052's `scan_source()` covers secret patterns for the backend, not for `frontend/src` |
| PII in the report | None; the audit never reads data, only code |
| Raw identifiers on screen (`RAW_IDENTIFIER`, 65 findings in the latest report; 10 are rendered text, 55 are template-literal navigation hashes) | UUIDs are not secrets, but a primary key displayed as the main identifier invites copy-paste into URLs and support tickets, and leaks table structure. Lower risk than a security flaw; a UX and support-hygiene issue |
| Tokens in browser storage | Known gap in root `SECURITY.md`; unchanged by PR-058 |
| `dangerouslySetInnerHTML` | 0 occurrences under `frontend/src` at review time; the audit has no rule for it (`Planned`) |

---

## 6. Audit requirements

- The runner records `generated_at` only. It does not record the operator, the host, the Git revision or the Python version. For release evidence the sign-off should capture the revision alongside the report (ACCEPTANCE.md 6).
- Reports are overwritten in place; prior generations exist only in Git history. Treat the pair cited in a sign-off as frozen by recording its `generated_at`.
- No application audit log entry is produced (there is no central audit-log service in the backend; the `backend/app/audit/*` package is a placeholder).

---

## 7. Input validation

- The runner's only inputs are files under `frontend/src`. Regular expressions are applied to untrusted file content; none is catastrophic-backtracking-prone on normal source (the broadest, `<button\b([^>]*)>(.*?)</button>` with `re.S`, is non-greedy and bounded by file size). A pathological file could slow the run but not escape it.
- `read()` swallows `UnicodeDecodeError`, which also means a file deliberately saved in another encoding is not scanned. Noted as an integrity gap in DATABASE.md 8.

---

## 8. Module-specific rules

### 8.1 `SOURCE_HYGIENE` as a security control

The three signatures — a line starting with `/api/`, `https?:/` with a single slash, `=\s*#` — are the ones PR-052's `scan_frontend()` in `scripts/audit/enterprise_audit.py` applies to the frontend tree. In `App.tsx` they would indicate a mangled route table or URL, which can silently send requests to the wrong origin or path. They are rated HIGH and therefore block the PR-060 gate. `test_app_has_no_basic_corruption_markers` pins the URL case independently of the audit. The generator applies the same three patterns to every `.ts`/`.tsx` file (PowerShell block); the Python runner applies them to `App.tsx` only.

### 8.2 Accessible names as a phishing / confusion control

Unlabeled icon buttons and unlabeled inputs are primarily accessibility defects, but in a filing platform they are also mistake vectors: a user who cannot tell "Submit to MCA" from "Save draft" by its accessible name, or a screen-reader user who cannot identify a DSC PIN field, can trigger an irreversible action. This is why rule 3 is HIGH while the layout rules are LOW.

### 8.3 Frontend security headers (context, not audited)

`backend/app/main.py` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`, `Permissions-Policy: camera=(), geolocation=(), microphone=()` on API responses. `frontend/index.html` carries no `Content-Security-Policy` meta tag; a CSP for the served frontend would be a deployment (reverse proxy) concern and is `Planned` outside this batch.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap |
| --- | --- | --- |
| Corrupted route table or API URL shipped to users | `SOURCE_HYGIENE` HIGH + generator corruption scan + route-hygiene test | Python runner checks `App.tsx` only; PowerShell scan is Windows-only |
| Release passes with an untrusted report | PR-060 gate reports `INCOMPLETE` on a missing JSON, a CRITICAL `REPORT_PARSE` on an unparseable one, and normalises unknown severities to HIGH | No signature or revision binding of the report to the tree |
| Secret copied into evidence | 180/200-character evidence truncation | No pattern filter; add PR-052 secret patterns to the frontend scan (`Planned`) |
| Stale cached rows after organisation switch | `useTenantQuery` key includes `tenantId` | Legacy pages keep rows in component state; no audit rule |
| User misfires an action because a control is unlabeled | HIGH `ACCESSIBLE_NAME` for raw `<button>` | antd `Button` not inspected |
| Token theft via XSS | React escaping; no `dangerouslySetInnerHTML` | Tokens readable from storage (root `SECURITY.md`); no CSP |
| Report tampering before sign-off | Git history | No archived copy; `generated_at` churn hides edits in diffs |

---

## 10. Security gaps

1. No secret-pattern filter on evidence written from `frontend/src`.
2. No provenance (revision, operator) in the report; sign-off must record it manually.
3. No rule for `dangerouslySetInnerHTML`, `target="_blank"` without `rel="noopener"`, or raw `href` built from user input.
4. No rule that a page uses `useTenantQuery` rather than `useQuery`.
5. Corruption signatures are applied to `App.tsx` only in the portable runner.
6. The frontend has no permission-aware UI and the audit does not look for unguarded destructive actions.
7. No CSP for the served frontend; outside this batch but relevant to the audited surface.
