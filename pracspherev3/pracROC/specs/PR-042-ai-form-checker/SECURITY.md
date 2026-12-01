# PR-042-ai-form-checker — SECURITY.md

## 1. Purpose

Security posture of the AI Form Checker module: how callers are authenticated, how every query is tenant-scoped, which roles may do what, what data the module holds, how decisions are audited, and the module-specific rule that AI findings are advisory until a human reviews them. Statements marked "as built" were verified in `backend/app/api/v1/ai_form_checker.py` on 2026-10-03; target items are marked `Planned`. This document stays consistent with the root `SECURITY.md`.

---

## 2. Authentication

- Every route depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`): a Bearer JWT is mandatory; a missing or invalid token yields `401 unauthorized`.
- Token issuance, refresh, throttling and algorithm allow-listing are PR-002 concerns (`backend/app/core/security.py`, `backend/app/services/auth.py`, `backend/app/core/rate_limit.py`); this module adds nothing.
- Frontend: tokens come from `frontend/src/store/authStore.ts` via the shared axios client; the root `SECURITY.md` known gap (tokens in browser storage) applies.

---

## 3. Tenant isolation (as built)

| Query / write | Scoping |
| --- | --- |
| `list_jobs` | `AiFormCheckJob.tenant_id == context.tenant.id` plus optional filters |
| `create_job` | row created with `tenant_id=context.tenant.id`; `entity_id` verified with `Entity.tenant_id == context.tenant.id` → `400 Invalid entity` |
| `get_job` / `update_job` | `get_job_or_404(db, context.tenant.id, job_id)` → `404` for another tenant's job (no existence leak beyond 404) |
| `list_issues` / `create_issue` / `list_history` / `create_history` | job resolved through `get_job_or_404` first; child rows filtered / written with both `tenant_id` and `job_id` |
| `update_issue` | `AiFormCheckIssue.id == issue_id AND tenant_id == context.tenant.id` → `404` |

Cross-tenant reference validation: only `entity_id` is a validated reference. `form_instance_reference` and `source_document_reference` are strings and are not checked against any table, so a caller can store a reference to another tenant's instance id as text; nothing resolves it, so no data is disclosed, but it is not referential integrity.

Superuser: `get_tenant_context` grants `membership_role="superuser"` without membership; all queries still filter by the requested tenant.

---

## 4. Authorization matrix

| Action | Required as built | Target (`Planned`) |
| --- | --- | --- |
| List / read jobs, issues, history | any tenant member (or superuser) | `ai_form_check.read` |
| Create job | `owner` / `admin` / `superuser` (`require_admin`) | `ai_form_check.manage` |
| Update job (status, review_status, counts, metadata) | `require_admin` | `ai_form_check.manage`; status transitions server-controlled |
| Create issue | `require_admin` | system / `ai_form_check.manage` (issues produced by the adapter, not by hand) |
| Decide issue (`status` → `ACCEPTED` / `FIXED` / `OVERRIDDEN` / `DISMISSED`) | `require_admin` | `ai_form_check.review`, distinct from `manage`; author ≠ reviewer check |
| Append history | `require_admin` | system only; manual notes via a separate `notes` action |
| Re-run / send for review | not available | `ai_form_check.manage` / `ai_form_check.review` |

The permission codes above are a proposal; none exists in `backend/scripts/seed_permissions.py`, `backend/app/core/permissions.py` or `backend/app/core/rbac.py` today. The frontend has no permission-aware rendering (`frontend/src/app/permissions.ts` is a placeholder): the review page shows Accept / Mark Resolved / Override / Complete Review to every member, and a `member` receives `403` shown as a generic error message.

---

## 5. Sensitive data and PII

| Data | Where | Sensitivity |
| --- | --- | --- |
| Form field values (`current_value`, `suggested_correction`, `expected_rule`) | `ai_form_check_issues` | may contain DINs, PANs, addresses, capital figures, allottee names — the same classification as the form instance itself |
| Reviewer identity (`reviewer_reference`) | jobs, issues | personal name / email as free text |
| Provider / model / prompt versions | jobs | not sensitive; must not include API keys (none are stored — correct) |
| `error_message` | jobs | must never carry provider stack traces or request payloads when the adapter is built |

No encryption at rest beyond the database's; no field-level masking in responses; no retention / purge policy. When a provider is integrated, the outbound payload must be minimised to the fields under check and must never include another tenant's data (guardrail, `Planned`).

---

## 6. Audit requirements

As built: module-local `ai_form_check_history` rows for job creation, job status change and issue decision (see `BACKEND.md` section 8). The issue-decision row carries the issue id and the reason, and `reviewer_reference` is filled from the authenticated user when blank — asserted by `backend/tests/test_mca_slice_endpoints.py::test_ai_issue_review_decision_is_audited`.

Gaps: no `user_id` on history; `reviewer_reference` on jobs and on issues (when supplied) is client-controlled free text — the root `SECURITY.md` lists "free-text `*_reference` actor fields (… AI review) are still supplied by the client" as a known gap; issue creation, severity edits and `review_status` changes are not audited; there is no central audit log (`backend/app/audit/*` placeholders). Target: actor `user_id` FK, audit of every mutation, history UPDATE/DELETE blocked at the database.

---

## 7. Input validation

- Pydantic bounds: lengths on every string column, `ge=0` on counts, UUID parsing for `entity_id` and path ids (`422` otherwise).
- Upper-casing normalises codes but does not validate them; any `status`, `severity`, `review_status`, `event_type` string of ≤ 40 / 80 characters is accepted (`Planned`: `Literal` sets + CHECK constraints).
- Free-text fields (`issue_message`, `notes`, `override_reason`, …) are stored verbatim; the frontend renders them through React text nodes (escaped). No HTML is rendered.
- `q` search is parameterised through SQLAlchemy `ilike`; `%` and `_` in user input act as wildcards (acceptable for search; not an injection).

---

## 8. Module-specific rules

**AI human-review rule (same as PR-041).** An AI finding is advisory. Before it influences a statutory record it must be reviewed by a human, the decision must be recorded with a reason, and the deterministic validation engine (PR-018) remains the authority for whether a form may proceed.

| Element | As built | Target |
| --- | --- | --- |
| Finding stored separately from form data | yes — issues never touch `mca_form_instances.data_json` | keep; "Accept" creates a correction task in the form module, never a silent write |
| Reviewer decision and reason recorded | `status`, `reviewer_notes`, `override_reason`, `ISSUE_REVIEWED` history; the review page requires ≥ 5 characters of reason before Override, but the API does not | `override_reason` mandatory for `OVERRIDDEN` / `DISMISSED`, enforced server-side; job `review_status` change (Complete Review) audited |
| Reviewer identity from the session | partial — only when `reviewer_reference` is blank on an issue status change | always from `context.user`; request-body value ignored |
| Human-review reminder in UI | partial — page subtitles state that findings are advisory until a reviewer accepts, resolves or overrides them, and the suggestion is labelled "AI suggestion (not applied)" | explicit banner; AI Assistant Home mock shows "human-review reminders" |
| Deterministic engine authoritative | by absence — nothing reads AI findings | reconciliation view; AI cannot override a PR-018 `ERROR` |
| Provider neutrality | metadata strings only; no SDK imported | adapter interface; prompt and provider versions recorded on every job |

**Evidence immutability.** The module stores no filing evidence and must not; `source_document_reference` points at a document owned by PR-013 / PR-034.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap / target |
| --- | --- | --- |
| Cross-tenant read of findings | `tenant_id` filter on every statement; `404` on miss | none |
| Cross-tenant write (issue under another tenant's job) | job resolved in the caller's tenant before any child write | none |
| Privilege escalation by a `member` | `require_admin` on all five mutations → `403` | role set is coarse; no reviewer separation |
| Forged reviewer identity | auto-fill from session on issue decision when blank | client may still set `reviewer_reference` on create / update |
| Status tampering / vocabulary drift | upper-casing only | enum + transition checks |
| Dashboard misinformation via counts | — | derive counts server-side |
| Unbounded list causing resource exhaustion | — | `limit` / `offset` (PR-057 MEDIUM) |
| Prompt injection / data exfiltration via provider | not applicable yet (no provider call) | guardrails: field allow-list, tenant-only context, output schema validation |
| History tampering | no update / delete route | database-level immutability |
| Information leak in errors | generic 500 body; `detail` strings are static | none |

---

## 10. Security gaps (summary)

1. Role-based `require_admin` instead of permission codes; no maker-checker separation between issue author and reviewer.
2. Client-supplied `reviewer_reference` on jobs and (optionally) issues; no `user_id` on history.
3. Unvalidated status / severity vocabularies.
4. Unbounded list endpoints.
5. No provider guardrails, prompt storage or data-minimisation design yet (nothing to guard today, but the adapter must not ship without them).
6. No tenant-isolation or authorization tests over HTTP for this module (`TESTING.md`).
