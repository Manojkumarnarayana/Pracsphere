# PR-058-frontend-ux-accessibility — API.md

## 1. Purpose

Record the API surface of PR-058. The batch declares **no HTTP endpoint**: it adds no router under `backend/app/api/v1/`, changes no entry in `backend/app/api/router.py`, no Pydantic schema and no dependency. What it exposes instead is a file contract — the JSON report that `scripts/audit/final_release_gate.py` reads — and that contract is documented here so that the gate, CI and reviewers depend on the same shape. The audit also reads, but does not call, the frontend API clients.

---

## 2. Why there is no API

The audit is a source review that runs on a developer or CI machine against a checkout. It must work with no backend running, no database and no tenant, so that a broken backend cannot hide a frontend finding. Serving the report through the application would also require deciding which tenant may read release evidence, which is a PR-047/PR-048 decision, not a PR-058 one. The verification block of `scripts/P058.ps1` does import the backend (`python -c "import app.main"`) and migrate it, but only as a guard that the batch did not break the application; it does not call any route.

---

## 3. Report contract (what stands in for an API)

Base location: `docs/audits/`. Written by `main()` in `scripts/audit/frontend_ux_accessibility_audit.py`; read by `load_prior_reports()` in `scripts/audit/final_release_gate.py`.

| Artefact | Path | Producer | Consumers | Status |
| --- | --- | --- | --- | --- |
| JSON report | `docs/audits/pr058-frontend-ux-accessibility.json` | runner | PR-060 gate, reviewers, this spec | Built |
| Markdown report | `docs/audits/pr058-frontend-ux-accessibility.md` | runner | reviewers, sign-off checklist | Built |
| Evidence note | `docs/audits/PR058-README.md` | generator | reviewers | Built |

### 3.1 JSON shape

```json
{
  "generated_at": "2026-10-03T08:44:37.445049+00:00",
  "tsx_files": [
    {
      "file": "frontend\\src\\App.tsx",
      "onclick": 0,
      "buttons": 0,
      "inputs": 0,
      "antd_inputs": 0,
      "tables": 0,
      "row_keys": 0,
      "loading_markers": 0,
      "error_markers": 0,
      "empty_markers": 0
    }
  ],
  "routing": {
    "hash_routes": ["#ai-compliance", "#ai-drafting", "#logout", "#xbrl/validation"],
    "count": 104
  },
  "findings": [
    {
      "severity": "LOW",
      "category": "RESPONSIVE",
      "path": "frontend\\src\\pages\\rbac\\RbacDashboardPage.tsx",
      "message": "Large fixed width detected without obvious overflow handling.",
      "evidence": "maxWidth: 1450"
    }
  ],
  "summary": {
    "severity_counts": { "CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 208, "INFO": 0 },
    "blocking_findings": 0,
    "status": "PASS_WITH_REVIEW"
  }
}
```

Field notes (from the code, not from the sample):

| Field | Type | Notes |
| --- | --- | --- |
| `generated_at` | string | `datetime.now(timezone.utc).isoformat()` |
| `tsx_files[].file` | string | `str(path.relative_to(ROOT))`; backslashes on Windows |
| `tsx_files[].*` counters | int | see SPEC.md 5.5 |
| `routing` | object | `{hash_routes, count}` or `{}` when `App.tsx` is missing |
| `findings[].severity` | string | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` as emitted; `INFO` never |
| `findings[].category` | string | one of the ten categories in SPEC.md 5.1 |
| `findings[].path` | string | relative path, or `frontend/src/App.tsx` literal for the missing-file case |
| `findings[].evidence` | string or null | truncated snippet; `null` for `LOADING_STATE`/`ERROR_STATE` |
| `summary.severity_counts` | object | always the five keys |
| `summary.blocking_findings` | int | CRITICAL + HIGH |
| `summary.status` | string | `BLOCKED` or `PASS_WITH_REVIEW` |

### 3.2 Gate expectations on this contract

From `scripts/audit/final_release_gate.py` (read in this review):

- The file must exist; a missing report is added to `missing_reports` and `determine_status()` returns `INCOMPLETE` for the whole gate (no synthetic finding is produced for a missing file).
- It must parse as a JSON object with a `findings` list; otherwise `invalid_report()` substitutes a CRITICAL.
- Each finding's `severity` is upper-cased and, if not one of the five canonical values, counted as HIGH.
- If `summary.severity_counts` reports more CRITICAL or HIGH than are listed in `findings`, the gate adds a finding about the mismatch.

### 3.3 Markdown shape

```text
# PracROC PR-058 Frontend UX & Accessibility Audit

Generated: <iso timestamp>

Overall status: **<status>**

## Severity Summary
- Critical: n / High: n / Medium: n / Low: n / Info: n
- TSX files scanned: n
- Hash routes inventoried: n

## Findings
### <SEVERITY> - <CATEGORY>
Path: `<path>`
<message>
Evidence: `<evidence>`          (only when present)
...

## Manual Verification Still Required
- keyboard-only navigation
- visible focus indicators
- screen-reader labels and announcements
- color contrast
- mobile/tablet responsive layouts
- zoom at 200%
- form validation messaging
```

---

## 4. Frontend API clients the audit touches

The audit reads `frontend/src/**/*.tsx` only; it does not open `frontend/src/api/*.ts`. The five pages its tests pin call these client functions (read from the page imports; endpoints are documented in the owning batches):

| Page | Client module | Functions |
| --- | --- | --- |
| `pages/rbac/RbacDashboardPage.tsx` | `frontend/src/api/rbac.ts` | `listRbacRoles`, `listRbacPermissions`, `listRbacPermissionSets` |
| `pages/security/SecurityDashboardPage.tsx` | `frontend/src/api/security.ts` | `listSecurityEvents`, `listSecurityAuditEvents`, `listAccessReviews` |
| `pages/observability/ObservabilityDashboardPage.tsx` | `frontend/src/api/observability.ts` | `listObservabilityServices`, `listObservabilityAlerts` |
| `pages/production-readiness/ProductionReadinessDashboardPage.tsx` | `frontend/src/api/productionReadiness.ts` | `listProductionReadinessAssessments` |
| `pages/release-acceptance/ReleaseAcceptanceDashboardPage.tsx` | `frontend/src/api/releaseAcceptance.ts` | `listReleaseAcceptances` |

All go through the shared axios client `frontend/src/api/client.ts`, which sends `Authorization: Bearer <token>` and `X-Tenant-ID` and refreshes on 401. None of this is changed by PR-058.

---

## 5. Error behaviour

Not applicable to an HTTP API. For reference, the frontend pages the audit flags under `ERROR_STATE` would, when wired, receive the platform error body from `backend/app/core/exceptions.py`:

```json
{
  "detail": "Tenant not found",
  "error": { "code": "not_found", "message": "Tenant not found", "request_id": "..." }
}
```

The audit's point is that 48 files in the current report (generated 2026-10-03T09:57:09 UTC; 56 in the 08:44:37 UTC generation) show no text that suggests such an error is rendered to the user. `QueryState` renders a retryable antd `Alert` for query errors in the 54 pages that use it at review time.

---

## 6. Planned endpoints (not built)

| Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/release-evidence/audits` | List committed audit reports (name, `generated_at`, status, counts) for the release-acceptance screen | superuser or `release.evidence.read` (code to be defined in PR-047 seed) | Planned |
| GET | `/api/v1/release-evidence/audits/{name}` | Return one report's `summary` and `findings` | same | Planned |

These are proposals. They would read the files under `docs/audits/` (or an object-store copy) and would not be tenant-scoped, since release evidence is platform-level. No router, schema or permission code for them exists in the tree.
