# PR-043-ai-drafting — SECURITY.md

## 1. Purpose

Security review of PR-043 AI Drafting as built on 2026-10-03 and the controls the target design requires. It covers authentication, tenant isolation, authorization, the data that flows into and out of a language model, audit, input validation, the platform rule that AI output needs human review, threats and known gaps. Platform-wide behaviour (JWT, throttling, headers) is described in root `SECURITY.md` and not repeated.

---

## 2. Authentication

Every handler depends on `get_tenant_context`, which depends on `get_current_user` (Bearer JWT, `backend/app/api/deps.py`). An unauthenticated call fails with 401 before reaching the router. The router itself performs no authentication logic.

---

## 3. Tenant isolation

| Query | Scope as built |
|---|---|
| `list_jobs` | `AiDraftingJob.tenant_id == context.tenant.id` plus filters |
| `get_job_or_404` (used by get, patch, all child routes) | `id == job_id AND tenant_id == context.tenant.id` → 404 otherwise |
| `list_versions`, `list_history` | parent job resolved in-tenant first, then `tenant_id == … AND job_id == …` |
| `update_version` | `id == version_id AND tenant_id == context.tenant.id` (does not re-check the parent job's tenant; both carry the same `tenant_id` at insert) |
| `create_job` entity check | `Entity.id == payload.entity_id AND Entity.tenant_id == context.tenant.id` → 400 `Invalid entity` |

Cross-tenant ids for a job or version yield 404 (no existence leak beyond that). `tenant_id` is never taken from the payload. Cross-tenant references that are not validated because they are strings: `template_reference`, `source_reference_id`, `output_document_reference`, `document_reference`, `export_reference` — a client may store another tenant's document id as text, which is harmless for access control today but breaks provenance once these become links. Target: foreign keys with same-tenant validation, as `create_job` already does for `entity_id`.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read jobs, versions, history | Tenant membership (any role) | `ai_drafting.read` permission or tenant member |
| Create job | `owner` / `admin` / `superuser` (`require_admin`) | `ai_drafting.manage` |
| Update job (incl. `status`, `review_status`, `reviewer_reference`) | `require_admin` | Status via lifecycle endpoints only; `review_status` only through approve / reject |
| Create version (any status incl. `APPROVED`, with `final_text`) | `require_admin` | Pipeline only for `GENERATED`; editor for `EDITED`; never `APPROVED` on create |
| Update version (any field on any status) | `require_admin` | Editor while `GENERATED` / `EDITED`; locked after approval |
| Approve / reject | `require_admin` via PATCH status | `ai_drafting.review`; approver ≠ job creator and ≠ last editor; superuser override audited |
| Trigger generation | — (not built) | `ai_drafting.manage`; per-tenant rate limit |
| Append manual history | `require_admin` | `ai_drafting.manage`; allow-listed `event_type`; actor stamped |
| Export to documents / resolutions | — (not built) | `ai_drafting.review` + target module's write permission |

No permission code exists for this module in `backend/scripts/seed_permissions.py`; `backend/app/core/rbac.py` (PR-047) is not used here. PR-056 logged the role guard as Info "privileged membership-role bypass/guard present; confirm this is intentional".

---

## 5. Sensitive data and PII

- Inputs: `instruction_text`, `context_json`, `variables_json` and the referenced source records can contain director PAN / DIN, addresses, financial figures and client correspondence. Today they are stored in plain `text` and never leave the database because no provider is called.
- Outputs: `generated_text`, `edited_text`, `final_text` are draft statutory documents; once approved and exported they become company records.
- Target controls before any provider call: data-minimisation (send only the fields the template needs), redaction hook in `backend/app/ai/guardrails.py`, provider allow-list per tenant with region / residency, no training-use of tenant data in provider terms, token-usage logging without content, encryption at rest for the text columns if the platform adopts column encryption (`docs/security/encryption.md`).
- Never include in a prompt: credentials, DSC passwords or tokens (PR-023), MCA portal credentials (PR-033), API keys (PR-046).
- Error bodies never echo submitted values (`validation_exception_handler` strips `input`).

---

## 6. Audit requirements

As built: `ai_drafting_history` rows for job create, job `status` change and version `status` change; no actor column; `reviewer_reference` on the version defaults to the acting user id only when the client omits it. Required: every mutation (including `review_status`, text edits, provenance edits, exports, generation start / finish / failure) recorded with actor user id, timestamp, request id and before / after status; manual history restricted and stamped; mirrored into the central audit log when `backend/app/audit/*` is implemented. Root `SECURITY.md` already lists "free-text `*_reference` actor fields (… AI review) are still supplied by the client" as a known gap.

---

## 7. Input validation

- Pydantic enforces types and lengths (`title` 2–320, `drafting_type` 2–100, references ≤ 180 / 220, statuses ≤ 40) and `version_number ≥ 1`.
- Free-text statuses and types are upper-cased, not validated; `context_json` / `variables_json` are not parsed.
- Search `q` is bound as an `ilike` parameter (no SQL injection); `%` and `_` in `q` act as wildcards (acceptable, but note for rate-limiting).
- Large bodies: no size cap on the `Text` fields, and the application sets no general request-body limit (the only 413 in the backend is the document-upload check in `backend/app/api/v1/documents.py`); any limit would come from the reverse proxy. Target caps prompt and draft size.
- Null `status` on job PATCH is not rejected (see [API.md](API.md) §4.4).

---

## 8. Module-specific rules

### 8.1 AI output requires human review (platform rule 5)

The target behaviour: a draft is created `QUEUED`, generated into `REVIEW_REQUIRED`, and only an explicit reviewer action — by someone other than the requester or editor — moves it to `APPROVED`; only an `APPROVED` version may be exported, and the export creates a new record in the target module. As built the data model can represent this (statuses, reviewer, timestamps, history) but the API does not enforce it: one `POST` can create an approved job and an approved version with final text and no review event. Until the lifecycle is enforced server-side, no downstream module may read `ai_drafting_versions.final_text` as authoritative.

### 8.2 Provenance and reproducibility

`provider_name`, `model_name`, `prompt_version`, `schema_version` must be written by the server at generation time, not accepted from the client, so that an approved draft can always be traced to the exact prompt and model that produced it.

### 8.3 Immutability

`generated_text` is already excluded from the update schema. Target: `APPROVED` and `SUPERSEDED` versions are read-only (409 on PATCH), a checksum is stored at approval, and exported documents follow PR-013's never-overwrite rule.

### 8.4 Prompt injection and model misuse

Source documents and client-supplied instructions are untrusted input to the model. Target: guardrails isolate instructions from data in the prompt structure, strip control sequences, limit the model to text generation (no tools, no retrieval outside allow-listed sources), and validate output against the expected document skeleton (`schema_version`).

---

## 9. Threats and mitigations

| Threat | As built | Mitigation (target) |
|---|---|---|
| Auto-finalised AI text treated as statutory record | Possible via direct `APPROVED` create | Lifecycle enforcement, maker-checker, export only from approved + reviewed versions |
| Reviewer spoofing (`reviewer_reference` supplied by client) | Possible | Server-side actor only; FK to `users.id` |
| Tampering with approved text | Possible via PATCH | Lock after approval; checksum; history with actor |
| Cross-tenant data access | Mitigated (tenant filter on every query, 404 on foreign ids) | Keep; add FK validation for new links |
| Privilege: any tenant admin approves own draft | Possible | `ai_drafting.review` permission; self-approval check |
| Data exfiltration to a provider | Not possible today (no provider) | Allow-listed providers, redaction, residency, DPA |
| Prompt injection via source document | Not applicable today | Guardrails stage; instruction / data separation |
| Resource exhaustion (unbounded lists, large texts, generation storms) | Lists unbounded (PR-057 Medium ×2) | Pagination; prompt / output caps; per-tenant generation quota and queue |
| Audit-trail forgery via `POST .../history` | Possible for admins | Allow-list event types; stamp actor; or remove manual endpoint |
| Information leak in errors | Mitigated (generic 500, validation input stripped) | Keep |

---

## 10. Security gaps (summary)

1. Lifecycle, vocabularies and maker-checker not enforced; direct `APPROVED` create allowed.
2. Client-supplied `reviewer_reference`, `editor_reference`, provider / model / prompt provenance.
3. No actor on history; `review_status` and text edits unaudited; manual history unrestricted.
4. Approved versions mutable; no checksum; no supersession.
5. No dedicated permission codes; role guard only.
6. No guardrails, redaction, provider allow-list or data-residency control (nothing to guard yet, but the design must exist before an adapter ships).
7. Unbounded list endpoints.
8. Null `status` on job PATCH reaches the database.
