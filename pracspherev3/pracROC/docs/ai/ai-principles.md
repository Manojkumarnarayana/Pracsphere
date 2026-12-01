# AI Principles

This document sets the rules every AI-assisted feature in PracROC must follow: what AI may and may not do, how its output is held apart from statutory data until a person reviews it, and who is responsible for each control. It is written for engineers building or reviewing the AI modules (PR-041 to PR-044), for reviewers signing off those batches, and for practice owners deciding whether to enable AI for their organisation. The detail of each module lives in the sibling documents listed under [Related](#related).

---

## 1. The platform rule

`CLAUDE.md` states the rule this whole area is built around (`AGENTS.md` adds "Treat statutory data as reviewable, auditable data"):

> Require human review for AI-derived statutory data.

The master plan (`PracROC Project Structure and Implementation Batches.md`, final rules) phrases it as "Never allow AI output to become statutory data without explicit review." In practice this means:

- AI output is a **suggestion record**, stored in the AI module's own tables, never written straight into an entity master, form instance, statutory register or filing record.
- Every suggestion carries **provenance** (provider, model, prompt version, schema version, source document or record) and, where the output is a value, a **confidence score** and **source location**.
- A named, authenticated person accepts, corrects or rejects each suggestion. Only an accepted or corrected value may then be copied into statutory data, through a controlled, audited write-back.

`DESIGN.md` section 9 turns this into a UI rule: AI output is shown with its confidence and source reference, stays in a "Review Required" state until a user accepts, edits or rejects it, and is never presented as final.

---

## 2. Principles

| # | Principle | What it requires |
|---|-----------|------------------|
| 1 | Human review | No AI output becomes statutory data, a finalised document or advice sent to a client without an explicit human decision recorded against the reviewer's user identity. |
| 2 | Provenance | Store provider, model, prompt version, schema/ruleset version, source document or record reference, and the original AI output unchanged. Corrections are stored beside the original, never over it. |
| 3 | Tenant isolation of prompts and context | Prompt context is assembled only from records of the caller's tenant (`X-Tenant-ID` resolved by `backend/app/core/tenancy.py:get_tenant_context`). No cross-tenant retrieval, caching or few-shot examples. |
| 4 | No training on client data without agreement | Client documents, prompts and outputs are not used to train or fine-tune any model, and are not retained by a provider beyond processing, unless the tenant has agreed in writing. Provider contracts and adapter settings must enforce this. |
| 5 | Least data | Send the minimum fields and pages a task needs. Mask identifiers (PAN, Aadhaar, bank details, DSC data) that the task does not need. Never send credentials or secrets. |
| 6 | Explainability | Each suggestion points to its source: a page and excerpt for extraction, a field path and rule reference for checks, source records for drafts and answers. An answer with no source is shown as unsupported. |
| 7 | Auditability | Job creation, status changes and every review decision are written to the module's history table with actor, time, old and new status. Target: also to the central audit log (PR-048). |
| 8 | Fail-safe behaviour | On provider error, timeout, malformed output or low confidence the job fails or routes to review; it never fills a statutory field by default. Deterministic engines stay authoritative (for example the validation engine, PR-018). |
| 9 | Cost and latency controls | Per-tenant quotas, request size limits, timeouts, retry caps and usage metering; long jobs run asynchronously as queued jobs rather than blocking a request. |

---

## 3. What AI may and may not do

| AI may | AI may not |
|--------|------------|
| Propose field values extracted from a document, with confidence and source location | Write to entity, director, shareholder, capital, register or filing tables |
| Flag possible errors, gaps and inconsistencies in a form instance | Mark a form ready to file or override a blocking validation result |
| Produce a first draft of a notice, resolution, minutes or letter from a template and entity context | Finalise, sign, send or file a document |
| Answer questions about the tenant's own records, citing those records | Give free-form legal advice, or state statutory due dates, fees or thresholds as authoritative |
| Summarise history and suggest next actions for a person to choose | Approve its own output, act as reviewer or approver, or bypass maker-checker |
| Explain why it produced a suggestion | Use another tenant's data, or client data for training without agreement |

Statutory values (due dates, fees, thresholds, form versions) must come from versioned compliance rules (PR-014) and form definitions (PR-017), not from model output.

---

## 4. Responsibilities

| Role | Responsibility |
|------|----------------|
| Platform engineering | Provider adapter, prompt and schema versioning, tenant-scoped context assembly, masking, timeouts, quotas, history and audit writes, blocking unreviewed data from write-back. |
| Tenant administrator (owner / admin) | Decide whether AI is enabled for the organisation, record the data-processing agreement, assign who may run jobs and who may review. |
| Preparer (maker) | Runs AI jobs, reviews each suggestion, accepts / corrects / rejects with notes. |
| Reviewer / approver (checker) | Approves the reviewed result before it is written to statutory data or a document is finalised; must not be the same person as the maker for critical workflows (PR-016). |
| Compliance owner | Owns the versioned rules and templates the AI is grounded on; reviews AI quality metrics. |

---

## 5. Current implementation

As of this review the AI area is **data models, CRUD APIs and mostly read-only pages**. No AI provider is called anywhere.

- `backend/app/ai/{client,extraction,form_checker,drafting,compliance_review,guardrails}.py` are one-line placeholder comments; `backend/app/ai/prompts/` holds only `.gitkeep` and an empty `__init__.py`. The unregistered `backend/app/api/v1/ai.py` is also a placeholder.
- Four registered routers under `/api/v1` (see `backend/app/api/router.py`): `ai_extraction.py` (`/ai-extraction/...`), `ai_form_checker.py` (`/ai-form-check/...`), `ai_drafting.py` (`/ai-drafting/...`), `ai_compliance.py` (`/ai-compliance/...`).
- Twelve tables from migrations `0041_ai_extraction` to `0044_ai_compliance`: a job/session table, a child table (fields, issues, versions, messages) and a `*_history` table per module. Every table has an indexed `tenant_id` with `ON DELETE CASCADE`.
- Provenance columns exist on jobs and sessions (`provider_name`, `model_name`, `prompt_version`, and `schema_version` / `ruleset_version` where relevant) but are filled by whoever calls the API.
- Authorization: each router defines a local `require_admin(context)` that allows `membership_role` in `{owner, admin, superuser}` for every mutation; reads need tenant membership only. No RBAC permission codes exist for AI.
- Review decisions on child records (field, issue, version, message) write a history row and default the reviewer to the session user; job-level `review_status` changes do not write history. See [human-review.md](human-review.md).
- Original AI output is protected from edits: `extracted_value`, `generated_text` and `message_text` are absent from the update schemas.
- Frontend: eight pages under `frontend/src/pages/ai-*` are wired to the API. Only the form-checker review page (`AiFormCheckReviewPage.tsx`) has review actions (accept, resolve, override a finding; complete the job review); the other seven are read-only and none offers bulk actions. Hash routes `#ai-extraction`, `#ai-form-checker`, `#ai-drafting`, `#ai-compliance` and `#<route>/<uuid>` detail pages, in `frontend/src/App.tsx`.
- Nothing reads the AI tables outside the AI routers, so there is no write-back path to statutory data, controlled or otherwise.

Nothing in this document was executed; it is a static reading of the working tree.

---

## 6. Target design

```text
            +------------------------- tenant boundary -------------------------+
 request -> | context builder (tenant-scoped, least data, masking)              |
            |        |                                                         |
            |        v                                                         |
            | AI provider adapter (provider-neutral interface; timeouts,       |
            |   quotas, no-retention settings, usage metering)                 |
            |        |                                                         |
            |        v                                                         |
            | guardrails: schema validation, citation check, refusal rules     |
            |        |                                                         |
            |        v                                                         |
            | suggestion records (job + fields/issues/versions/messages)       |
            |   provenance + confidence + source location, original kept       |
            |        |                                                         |
            |        v                                                         |
            | human review (maker) -> approval (checker, PR-016)               |
            |        |                                                         |
            |        v                                                         |
            | controlled write-back service -> masters / forms / documents     |
            |   + module history + central audit log (PR-048)                  |
            +------------------------------------------------------------------+
```

Planned components (none exist yet): an AI provider adapter behind `backend/app/ai/client.py`; versioned prompt templates in `backend/app/ai/prompts/`; output guardrails in `backend/app/ai/guardrails.py`; queued execution through the workers package; server-side status enums with allowed transitions; reviewer identity taken only from the session; per-tenant AI enablement and data-processing consent settings; usage and cost metering.

---

## 7. Gaps

1. No AI provider adapter, prompts, guardrails or workers: every job, field, issue, version and message is created by an API client.
2. Status and review values are free text upper-cased by the router; no enum or transition check.
3. A client can create a job or child row already marked accepted / approved, with a `reviewer_reference` of its choosing (root `SECURITY.md`, "Known gaps").
4. No per-tenant AI enablement, consent record, masking, quota or metering.
5. No write-back service, so "block until approved" is not enforced in code; it holds only because nothing writes back.
6. No central audit log entries; history tables are module-local and `POST .../history` lets an admin append arbitrary events.

---

## Related

- [extraction.md](extraction.md), [form-checker.md](form-checker.md), [drafting.md](drafting.md), [compliance-review.md](compliance-review.md), [confidence-scoring.md](confidence-scoring.md), [human-review.md](human-review.md)
- [PR-041 AI extraction](../../specs/PR-041-ai-extraction/README.md), [PR-042 AI form checker](../../specs/PR-042-ai-form-checker/README.md), [PR-043 AI drafting](../../specs/PR-043-ai-drafting/README.md), [PR-044 AI compliance assistant](../../specs/PR-044-ai-compliance-assistant/README.md)
- [PR-016 workflow and tasks](../../specs/PR-016-workflow-tasks/README.md), [PR-018 validation engine](../../specs/PR-018-validation-engine/README.md), [PR-048 audit and security](../../specs/PR-048-audit-security/README.md)
- Root [DESIGN.md](../../DESIGN.md) section 9 and [SECURITY.md](../../SECURITY.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
