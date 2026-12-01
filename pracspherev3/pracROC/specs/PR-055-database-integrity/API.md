# PR-055-database-integrity — API.md

## 1. Purpose

Record the API surface of **PR-055 — Database Integrity & Migration Hardening**. The batch adds **no API**: no router is registered in `backend/app/api/router.py`, no module is added under `backend/app/api/v1/`, and no Pydantic schema is created. This document explains why, lists the API-adjacent checks the batch runs, and names the planned endpoint that would expose audit results if the team decides to surface them.

Nothing in this document was executed; the review was static (2026-10-03).

---

## 2. Why there is no API

The audit is a repository-level tool. It reads `backend/migrations/versions/*.py` and `backend/app/models/*.py` from disk with `pathlib`, needs no database session, and writes files under `docs/audits/`. Its consumer is another script (`scripts/audit/final_release_gate.py`) and the release board, not the application's tenants. Exposing it through the tenant-scoped API would require a tenant context (`X-Tenant-ID`) that has no meaning for a schema audit, and would ship audit tooling inside the production image.

---

## 3. Base path and headers (for context)

All application routes are mounted under `settings.api_prefix` = `/api/v1` (see `backend/app/api/router.py`) and require:

```http
Authorization: Bearer <access token>
X-Tenant-ID: <tenant uuid>
```

PR-055 adds nothing under this prefix.

---

## 4. Endpoint summary

| Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- |
| — | — | No endpoint declared by this batch | — | — |

---

## 5. API-adjacent checks the batch performs

| Check | Where | What it proves | Executed in this review |
| --- | --- | --- | --- |
| `python -c "import app.main"` | `scripts/P055.ps1`, check "Backend import" | The FastAPI application, including every registered router, imports after the batch | No |
| `python -m alembic heads` / `upgrade head` | `scripts/P055.ps1` | The schema the API depends on migrates to one head | No |
| OpenAPI generation (`paths=374` in the committed PR-060 report) | `scripts/audit/final_release_gate.py` | The route table still renders; indirectly protects against a model/schema import error | No |

The `import app.main` check is the only point where PR-055 touches the API layer. A model file that fails to import (for example a bad `ForeignKey` target) would fail this check before the audit runs.

---

## 6. Error behaviour

Not applicable to this batch. For reference, every application error body keeps FastAPI's `detail` and adds `error: {code, message, request_id}` (`backend/app/core/exceptions.py`). The audit runner itself signals failure only through a non-zero exit code when it raises; it does not catch parse errors, so a syntactically broken migration file aborts the run with a Python traceback (see `BACKEND.md` §7).

---

## 7. Planned endpoints (not implemented)

If audit results are to be visible inside the product (for example on the PR-048 "Audit & Security" area reached from `#security` in `frontend/src/app/navigation.ts`), the following is proposed. Nothing below exists.

| Method | Path | Purpose | Authorization | Status |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/platform/audits/database-integrity` | Return the latest committed `pr055-database-integrity.json` summary (`generated_at`, `summary`, counts by category) | Platform administrator only (`is_superuser`); not tenant-scoped | Planned |

Design constraints for the planned route:

- Read-only; the runner must not be triggered from a request handler.
- Served from the committed report file or an object-storage copy, never by re-scanning source at request time.
- Not registered under a tenant router; `X-Tenant-ID` must not be required.
- Response shape mirrors the JSON `summary` block:

```json
{
  "generated_at": "2026-10-03T03:07:14.791348+00:00",
  "summary": {
    "severity_counts": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 12, "LOW": 33, "INFO": 0},
    "blocking_findings": 0,
    "status": "PASS_WITH_REVIEW"
  },
  "categories": {"TENANT_SCOPE": 12, "INDEX_COVERAGE": 33}
}
```

Until a product decision is taken, the report is consumed only by `scripts/audit/final_release_gate.py` and by people reading `docs/audits/pr055-database-integrity.md`.
