# PR-041-ai-extraction — SPEC.md

## 1. Specification

| Item | Value |
| --- | --- |
| ID | `PR-041-ai-extraction` |
| Name | AI Extraction |
| Product | PracROC |
| Status | Partial — storage, review API and read-only screens built; no extraction run, no write-back |
| Priority | Medium (first of the four AI batches; PR-042 … PR-044 build on its pattern) |
| Type | Feature batch with migration (`0041_ai_extraction`) |
| Dependencies | PR-001-foundation, PR-002-authentication, PR-003-tenancy, PR-006-entity-master, PR-013-documents |

---

## 2. Purpose

Store, review and trace structured data that an AI or OCR process proposes from a compliance document,
so that a human can accept, correct or reject each value before any part of PracROC treats it as fact.
The batch defines the record of an extraction (job), its output (fields) and its trail (history), and
the review contract every later AI batch follows.

---

## 3. Objectives

1. One tenant-scoped job per extraction attempt, linked to an entity and a source document reference.
2. Provenance on every job: provider, model, schema version, prompt version; on every field: source page
   and text excerpt. Provider-neutral: these are strings, not an integration.
3. A confidence score in the range 0–1 on every extracted field.
4. A human review decision per field, recorded with the reviewer and a history row.
5. A job lifecycle (`QUEUED` → `PROCESSING` → `EXTRACTED` → `REVIEW_REQUIRED` → `APPROVED`, or
   `FAILED` / `CANCELLED`) and a job-level review status.
6. No automatic filing, submission or master-data update.

---

## 4. Scope

**In:** tables and migration; nine REST endpoints; dashboard and review screens; model and router tests;
this specification.

**Out:** provider calls, OCR, prompt management, queue / worker, field-to-master mapping and write-back,
document preview, PR-042 … PR-044 features. These are listed as target items below, not delivered here.

---

## 5. Domain Model and Business Rules

### 5.1 Concepts

- **Extraction job** (`ai_extraction_jobs`): one attempt to extract a given `extraction_type` from one
  `source_document_reference` for a tenant and optional `entity_id`. Carries provenance
  (`provider_name`, `model_name`, `schema_version`, `prompt_version`), lifecycle timestamps
  (`queued_at`, `started_at`, `completed_at`, `reviewed_at`), `status`, `review_status`,
  `reviewer_reference`, `error_code`, `error_message`, `notes`.
- **Extracted field** (`ai_extraction_fields`): one key/value proposed by the run, unique per job on
  `field_key`. Holds `extracted_value` (never edited by review), `corrected_value` (the human's value),
  `confidence_score`, `source_page_reference`, `source_text_excerpt`, `review_status`,
  `reviewer_reference`, `reviewer_notes`.
- **History** (`ai_extraction_history`): append-only events per job with `event_type`, `from_status`,
  `to_status`, `event_at`, `related_reference_type` / `related_reference_id`, `notes`.

### 5.2 Vocabularies

None of these is enforced by a database enum, check constraint or Pydantic `Literal`; the router
upper-cases incoming values and stores them. The values below are the intended vocabulary (from the
original batch specification) plus what the built frontend tests for.

| Attribute | Intended values | Enforced as built |
| --- | --- | --- |
| `extraction_type` | `COMPANY_MASTER_DATA`, `DIRECTOR_DETAILS`, `SHAREHOLDER_DETAILS`, `FINANCIAL_STATEMENT`, `AUDITOR_REPORT`, `BOARD_RESOLUTION`, `MCA_FORM`, `LLP_DOCUMENT`, `CERTIFICATE`, `OTHER` | free text, 2–100 chars, upper-cased |
| job `status` | `QUEUED`, `PROCESSING`, `EXTRACTED`, `REVIEW_REQUIRED`, `APPROVED`, `FAILED`, `CANCELLED` | free text, default `QUEUED`; dashboard counts `EXTRACTED`, `REVIEW_REQUIRED`, `FAILED`, colours `APPROVED` |
| job `review_status` | `PENDING`, `APPROVED` (from the default and the dashboard); `REJECTED` proposed — the original batch specification lists no job review vocabulary | free text, default `PENDING`; dashboard counts `PENDING` and `APPROVED` |
| field `review_status` | `PENDING`, `ACCEPTED`, `CORRECTED`, `REJECTED` | free text, default `PENDING`; review page colours `ACCEPTED`, `REJECTED`, `CORRECTED` |
| history `event_type` | `EXTRACTION_JOB_CREATED`, `EXTRACTION_STATUS_CHANGED`, `FIELD_REVIEWED` (written by the router) plus any client value | free text, upper-cased |

### 5.3 Rules enforced as built

1. Every row carries `tenant_id`; every query filters on the caller's tenant.
2. `entity_id` on job create must belong to the tenant, otherwise 400 `Invalid entity`.
3. `(job_id, field_key)` is unique; a duplicate create returns 409.
4. `confidence_score` must be between 0 and 1 inclusive (Pydantic), stored as `Numeric(8, 6)`.
5. Creating a job writes history `EXTRACTION_JOB_CREATED`; changing a job's `status` writes
   `EXTRACTION_STATUS_CHANGED` with from / to.
6. Changing a field's `review_status` sets `reviewer_reference` to the acting user's id when the
   client did not supply one, and writes `FIELD_REVIEWED` history with the field id and key.
7. A field PATCH with `review_status: null` changes nothing about the review (the column is NOT NULL).
8. Mutations require membership role `owner`, `admin` or `superuser`; reads require membership.

### 5.4 Rules required by the target but not built

- Status transitions are not validated (a job can go from `APPROVED` back to `QUEUED`).
- Job `review_status` may not be set to `APPROVED` while any field is `PENDING` — not checked.
- `extracted_value` must be immutable after creation. Satisfied as built: `AiExtractionFieldUpdate`
  omits `extracted_value`, so `PATCH /fields/{id}` cannot change it, and there is no delete endpoint.
  A database-level guard (trigger or application check) is still a target item.
- The reviewer may not be the same principal that created the job — not checked.
- Accepted values are written into master data only by an explicit, audited "apply" action — not built.

---

## 6. Architecture and Flow

```text
Target flow (provider-neutral)

  Document (PR-013)  ──►  POST /ai-extraction/jobs  ──►  [worker: app/ai/extraction.py  ─►  app/ai/client.py]
                                  │                                  │  Planned
                                  │ history EXTRACTION_JOB_CREATED   ▼
                                  │                       POST /jobs/{id}/fields  (value, confidence, page, excerpt)
                                  │                       PATCH /jobs/{id}  status=EXTRACTED | REVIEW_REQUIRED | FAILED
                                  ▼
  Reviewer (owner/admin) ──► PATCH /fields/{id}  review_status=ACCEPTED|CORRECTED|REJECTED, corrected_value
                                  │ history FIELD_REVIEWED, reviewer_reference = user id
                                  ▼
                         PATCH /jobs/{id}  review_status=APPROVED, reviewed_at     (no history row as built)
                                  ▼
                         [apply to master data — Planned, must be a separate audited action]

As built: only the boxes without "Planned" exist. The worker step is performed, if at all, by a client
calling the same endpoints.
```

Backend layers as built: router → SQLAlchemy models directly. No service, repository, event bus or
worker. Frontend: hash route → page component → axios client → API.

---

## 7. Data Model Summary

| Table | Key columns | Keys / constraints |
| --- | --- | --- |
| `ai_extraction_jobs` | `tenant_id`, `entity_id`, `extraction_type`, `source_document_reference`, provenance, `status`, `review_status`, timestamps | PK `id`; FK `tenant_id → tenants.id` CASCADE; FK `entity_id → entities.id` SET NULL; indexes on `tenant_id`, `entity_id`, `status`, `review_status` |
| `ai_extraction_fields` | `tenant_id`, `job_id`, `field_key`, `extracted_value`, `corrected_value`, `confidence_score`, `review_status` | PK `id`; FK `job_id → ai_extraction_jobs.id` CASCADE; `uq_ai_extraction_field_job_key (job_id, field_key)`; indexes on `tenant_id`, `job_id`, `review_status` |
| `ai_extraction_history` | `tenant_id`, `job_id`, `event_type`, `from_status`, `to_status`, `event_at` | PK `id`; FK `job_id` CASCADE; indexes on `tenant_id`, `job_id` |

Full column tables are in `DATABASE.md`.

---

## 8. API Summary

Base `/api/v1`, tag `ai-extraction`, headers `Authorization: Bearer` and `X-Tenant-ID`.

| Method | Path | Role |
| --- | --- | --- |
| GET | `/ai-extraction/jobs` | member |
| POST | `/ai-extraction/jobs` | owner / admin / superuser |
| GET | `/ai-extraction/jobs/{job_id}` | member |
| PATCH | `/ai-extraction/jobs/{job_id}` | owner / admin / superuser |
| GET | `/ai-extraction/jobs/{job_id}/fields` | member |
| POST | `/ai-extraction/jobs/{job_id}/fields` | owner / admin / superuser |
| PATCH | `/ai-extraction/fields/{field_id}` | owner / admin / superuser |
| GET | `/ai-extraction/jobs/{job_id}/history` | member |
| POST | `/ai-extraction/jobs/{job_id}/history` | owner / admin / superuser |

Details in `API.md`.

---

## 9. Frontend Summary

- `#ai-extraction` → `AiExtractionDashboardPage` (wired, read-only): five statistic cards, search box,
  jobs table; row click navigates to `#ai-extraction/<job id>`.
- `#ai-extraction/<id>` → `AiExtractionReviewPage` (wired, read-only): job descriptions, average
  confidence progress bar, fields table, history table.
- Sidebar: `AI Assistant` → `AI Document Extraction`.
- No create, review or filter controls; no document preview. Details and gaps in `FRONTEND.md`.

---

## 10. Platform-Rule Compliance

| Rule | As built | Gap |
| --- | --- | --- |
| 1 No MCA form logic in UI | Not applicable; pages contain no form logic | — |
| 2 Configurable rules, no hard-coded due dates | Not applicable | — |
| 3 Tenant isolation | Every table has indexed `tenant_id`; every query filters on it; entity cross-checked | No two-tenant test |
| 4 Audit sensitive mutations | Module-local `ai_extraction_history` on create, status change, field review | No central audit log; job review-status change and history-POST are not themselves audited; history rows cascade-delete with the job |
| 5 Human review before AI data becomes statutory | `extracted_value` is never promoted; review decision + reviewer + history exist; nothing writes to masters | Positive side of the rule (an audited apply step) is not built; job approval not gated on field review |
| 6 Never overwrite filing evidence | No evidence stored here | Source document should be an immutable `document_versions` reference (Planned) |
| 7 Migrations | `0041_ai_extraction` creates all three tables | Model omits `index=True` on `status` / `review_status` columns the migration indexes |
| 8 Integration adapters | No provider coupling anywhere | Adapter interface not defined |
| 9 Preserve versions, store provenance | `schema_version`, `prompt_version`, `provider_name`, `model_name`, page, excerpt | Free text; no registry of versions |
| 10 Maker-checker | Field review is a checker step; creator / reviewer separation not enforced | Planned |
| 11 Acceptance checklist | `ACCEPTANCE.md` — not accepted | — |

---

## 11. Non-Functional Requirements

- Confidence stored to six decimal places; UI shows whole percentages.
- List endpoints must paginate (target: `limit` / `offset` or cursor per `docs/api/pagination.md`);
  as built they return every row of the tenant.
- Text excerpts (`source_text_excerpt`) may contain PII from source documents; treat the table as
  sensitive data at rest and in logs.
- Provider-neutral: no model identifier, SDK or endpoint is referenced in code or spec.

---

## 12. Risks and Open Questions

1. Without an "apply" step, users may copy accepted values into masters by hand, losing provenance.
   Decision needed: a mapping table (`field_key` → master table / attribute) and an audited apply action.
2. `reviewer_reference` is a string. Should it become `reviewer_user_id` FK to `users`? (Root
   `SECURITY.md` lists client-supplied actor references as a known gap.)
3. Should `extraction_type` be driven by a versioned extraction-schema definition, analogous to
   `form-definitions/`? The `schema_version` column suggests yes.
4. Where does the worker live (PR-045 automation vs. this module) and how are failures surfaced
   (`error_code` vocabulary)?
5. Retention: history and fields cascade on job delete; is job deletion ever permitted once a value has
   been accepted?

---

## 13. Definition of Done

- [x] Tables, migration, schemas and router exist and are registered (static check).
- [x] Field review records reviewer and history (static check, unit-tested with a fake session).
- [ ] Vocabularies and status transitions enforced; job review gated on field review.
- [ ] Source document FK and field-to-master mapping; audited apply action.
- [ ] Provider-neutral extraction adapter interface and worker; `app/ai/extraction.py` has logic.
- [ ] Permission codes replace `require_admin`; reviewer separation.
- [ ] Pagination on list endpoints.
- [ ] Frontend: create job, accept / correct / reject, filters, loading and error states, no raw UUIDs.
- [ ] HTTP, tenant-isolation and frontend tests; acceptance signed in `ACCEPTANCE.md`.
