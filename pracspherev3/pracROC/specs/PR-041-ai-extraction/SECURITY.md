# PR-041-ai-extraction — SECURITY.md

## 1. Purpose

Security posture of the AI extraction module as built on 2026-10-03 and the controls the target state
requires. The module stores values proposed by an AI process about companies, directors and
shareholders; its central security property is that none of those values becomes statutory data
without an authenticated, authorized and recorded human decision. Stay consistent with root
`SECURITY.md`, which lists "free-text `*_reference` actor fields (… AI review) supplied by the client"
as a platform known gap.

---

## 2. Authentication

Every handler depends on `get_tenant_context`, which depends on `get_current_user`
(`backend/app/api/deps.py`): a Bearer JWT is required and validated per `backend/app/core/security.py`.
There is no anonymous or API-key path into this module. Missing / invalid token → 401.

---

## 3. Tenant Isolation

| Query | Scoping as built |
| --- | --- |
| `list_jobs` | `AiExtractionJob.tenant_id == context.tenant.id` |
| `get_job_or_404` (used by read, update, and all child handlers) | id **and** tenant |
| `create_job` entity check | `Entity.id == payload.entity_id and Entity.tenant_id == context.tenant.id` → else 400 |
| `list_fields`, `list_history` | parent check plus `tenant_id` and `job_id` on the child table |
| `create_field`, `create_history` | parent check; `tenant_id` taken from context, never from the body |
| `update_field` | `AiExtractionField.id == field_id and tenant_id == context.tenant.id` |

`tenant_id` is never accepted from a request body. The `X-Tenant-ID` header is validated server-side
(membership or superuser). Gap: no automated two-tenant test; `test_field_review_is_tenant_scoped_and_admin_only`
asserts the tenant id appears in the compiled statement parameters only.

---

## 4. Authorization Matrix

| Action | Required as built | Target |
| --- | --- | --- |
| List / read jobs, fields, history | tenant membership (any role) or superuser | `ai.extraction.read` |
| Create job | `owner` / `admin` / `superuser` (`require_admin`) | `ai.extraction.manage` |
| Update job (status, provenance, review status, reviewer, timestamps) | `require_admin` | `ai.extraction.manage` for status / provenance; `ai.extraction.review` for `review_status`, server-set `reviewed_at` / reviewer |
| Create field | `require_admin` | `ai.extraction.manage` (or worker identity) |
| Review / correct field | `require_admin` | `ai.extraction.review`; reviewer ≠ job creator unless tenant policy allows |
| Append history | `require_admin` | `ai.extraction.manage`; actor recorded server-side |
| Apply accepted values to masters | not available | `ai.extraction.apply` plus the owning module's manage permission; maker-checker |
| Run extraction | not available | `ai.extraction.manage`; rate-limited per tenant |

Permission codes are proposals; `backend/scripts/seed_permissions.py` seeds none for AI. The module
does not use `require_permission` (PR-004) or `require_permission_code` (PR-047).

---

## 5. Sensitive Data and PII

- `extracted_value`, `corrected_value`, `source_text_excerpt`, `field_label` and `notes` can contain
  names, DIN, PAN, Aadhaar fragments, addresses, bank details and shareholding — whatever the source
  document holds. Treat the three tables as personal-data stores.
- `error_message` may echo provider or parser output; must never include document content or secrets.
- `source_document_reference` / `source_reference_id` may be internal ids or external URLs; they are
  returned to any tenant member.
- Responses are `Cache-Control: no-store` platform-wide (root `SECURITY.md`).
- No field-level encryption, masking or export control exists; retention follows nothing yet.

---

## 6. Audit Requirements

As built: module-local `ai_extraction_history` rows on job create, job `status` change and field
review (`BACKEND.md` §8). Not recorded: who created the job, who changed a job's `review_status`, who
posted a history row, who created fields. No central audit log (`backend/app/audit/*` placeholders).

Target: every mutation emits an audit event with actor user id, tenant, resource ids, before / after
for `status` / `review_status` / `corrected_value`, and request id; history rows carry
`actor_user_id`; history and audit are not deleted with the job.

---

## 7. Input Validation

Pydantic enforces lengths, UUID shape and the confidence range; the router upper-cases enum-like
strings. Free-text values are stored as given (no HTML rendering on the server; the frontend renders
them as React text, so no injection on display). Gaps: no vocabulary validation, no size cap on
`source_text_excerpt` / `extracted_value` / `notes` (text columns), no check that `queued_at ≤ started_at
≤ completed_at`, no idempotency on `POST /fields` beyond the unique key.

---

## 8. Module-Specific Rule: AI Human Review

Platform rule 5: "Require human review before AI-derived data becomes statutory data."

How the module models it as built:

| Aspect | Implementation |
| --- | --- |
| Review state | `ai_extraction_fields.review_status` (`PENDING` default; `ACCEPTED`, `CORRECTED`, `REJECTED` intended) and `ai_extraction_jobs.review_status` (`PENDING` default; `APPROVED` used by the dashboard; `REJECTED` proposed) |
| Confidence | `ai_extraction_fields.confidence_score` numeric 0–1, required by the API to be in range, optional |
| Provenance | job: `provider_name`, `model_name`, `schema_version`, `prompt_version`; field: `source_page_reference`, `source_text_excerpt`; all free text |
| Original value preserved | `extracted_value` cannot be modified through the API; corrections go to `corrected_value` |
| Reviewer | `reviewer_reference` on the field, defaulted to the acting user's id when the review status changes and the client did not send one |
| Trail | `FIELD_REVIEWED` history row with from / to, UTC time, field id and key |
| Write-back | none: nothing in `backend/app` reads `ai_extraction_fields` outside the module, so no AI value reaches master data automatically |

Where the rule is not yet fully met:

1. A client may send `reviewer_reference` with any string, overriding the server default (root
   `SECURITY.md` known gap). Target: ignore client-supplied reviewer on review and store a user FK.
2. Job-level approval has no gate, no actor and no history; a job can read `APPROVED` while fields are
   `PENDING`.
3. There is no apply step, so when one is built it must be a separate endpoint, separately
   authorized, maker-checker where the target module requires it, and must copy the field id and
   confidence into the audit event.
4. No separation between the principal that creates / loads fields (future worker or admin) and the
   reviewer.
5. The frontend cannot review, so today every review decision is an API call by an admin; a UI that
   shows confidence banding and a human-review reminder (mock screen) is Planned.

---

## 9. Threats and Mitigations

| Threat | As built | Target |
| --- | --- | --- |
| Cross-tenant read of extracted PII | tenant filter on every query; 404 on foreign ids | add two-tenant tests |
| Member elevating a review decision | `require_admin` blocks non-admin roles | dedicated review permission |
| Forged reviewer identity | server default only when absent | server-only reviewer FK |
| Poisoned extraction output (prompt injection in a document producing misleading values) | human review before use; no auto-apply | `guardrails.py` schema and plausibility checks; show source excerpt beside value |
| Replay / duplicate field load | unique `(job_id, field_key)` → 409 | idempotency key per run |
| Unbounded listing (DoS / data exfiltration volume) | none | pagination, max page size |
| Provider lock-in / leaking documents to a provider | no provider called | adapter boundary, per-tenant provider config, data-processing terms recorded, no vendor name in code paths |
| Loss of review trail | history cascades with job | RESTRICT or soft delete |

---

## 10. Security Gaps (summary)

1. Role set instead of permission codes; no reviewer / creator separation.
2. Client-controlled `reviewer_reference`, `reviewed_at`, `review_status` on jobs; no job-review history.
3. No central audit events; history rows lack actor.
4. Unbounded list endpoints (PR-057).
5. No PII classification, masking or retention for excerpt / value columns.
6. No guardrails module; `backend/app/ai/guardrails.py` is a comment.
7. No test proves isolation across two real tenants or the 403 path over HTTP.
