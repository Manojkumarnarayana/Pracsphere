# AI Drafting

This document covers AI-assisted drafting of secretarial and compliance documents (PR-043): notices, resolutions, minutes, directors' reports, explanatory statements and compliance correspondence. It records the job, version and history records as built and sets out the target flow from template and entity context to a human-edited, approved document. The governing rule is that a draft is never finalised by the system. It is for engineers on PR-043 and the meetings / resolutions modules (PR-024, PR-025), and for reviewers. General rules are in [ai-principles.md](ai-principles.md).

---

## 1. Why drafting needs controls

Drafted documents become board and shareholder records, are attached to MCA forms, and are sent to clients. A wrong date, a resolution under the wrong section or a missing quorum statement is a compliance defect even if no data field is touched. Drafting is therefore subject to the same review rule as extracted data: the AI output is a starting point; the approved text is a person's decision.

---

## 2. Current implementation

No text is generated. `backend/app/ai/drafting.py` is a placeholder comment and no template engine exists (`templates/` holds only `.gitkeep` files in subfolders such as `notices/`, `resolutions/`, `minutes/` and `reports/`). Jobs and versions are created through the API.

### 2.1 Files

| Layer | Path |
|-------|------|
| Models | `backend/app/models/ai_drafting_job.py`, `ai_drafting_version.py`, `ai_drafting_history.py` |
| Migration | `backend/migrations/versions/0043_ai_drafting.py` (revision `0043_ai_drafting`, down `0042_ai_form_checker`) |
| Schemas | `backend/app/schemas/ai_drafting.py` |
| Router | `backend/app/api/v1/ai_drafting.py` (tag `ai-drafting`, paths under `/api/v1/ai-drafting/`) |
| Frontend API | `frontend/src/api/aiDrafting.ts` (`listAiDraftingJobs`, `getAiDraftingJob`, `listAiDraftingVersions`, `listAiDraftingHistory`) |
| Pages | `frontend/src/pages/ai-drafting/AiDraftingDashboardPage.tsx` (`#ai-drafting`), `AiDraftingReviewPage.tsx` (`#ai-drafting/<uuid>`) |
| Tests | `backend/tests/test_ai_drafting_models.py`, `test_approving_a_draft_version_records_reviewer_and_history` in `backend/tests/test_access_ai_review_and_secrets.py` |

### 2.2 Data

`ai_drafting_jobs`: `entity_id` (FK `entities`, `SET NULL`), `drafting_type` (upper-cased), `title`, `template_reference`, `source_reference_type`, `source_reference_id`, `instruction_text`, `context_json`, `variables_json` (both `Text`, not JSON columns), provenance `provider_name`, `model_name`, `prompt_version`, `schema_version`, `status` (default `QUEUED`), `review_status` (default `PENDING`), `started_at`, `completed_at`, `reviewed_at`, `reviewer_reference`, `output_document_reference` (free string), `error_message`, `notes`.

`ai_drafting_versions`: `version_number` (integer >= 1, unique per job via `uq_ai_drafting_version_job_number`), `status` (default `GENERATED`), three text layers `generated_text`, `edited_text`, `final_text`, `change_summary`, `editor_reference`, `reviewer_reference`, `document_reference`, `export_reference`, `notes`.

`ai_drafting_history`: the standard AI event shape.

### 2.3 Endpoints

| Method | Path | Behaviour as built |
|--------|------|--------------------|
| GET | `/ai-drafting/jobs` | Filters `q` (title, template, source id, model), `entity_id`, `drafting_type`, `status`, `review_status` |
| POST | `/ai-drafting/jobs` | Admin only; entity tenant check; `DRAFTING_JOB_CREATED` history |
| GET | `/ai-drafting/jobs/{job_id}` | 404 outside tenant |
| PATCH | `/ai-drafting/jobs/{job_id}` | Admin only; `DRAFTING_STATUS_CHANGED` on `status` change only |
| GET | `/ai-drafting/jobs/{job_id}/versions` | Ordered by `version_number` |
| POST | `/ai-drafting/jobs/{job_id}/versions` | Admin only; 409 `Draft version number already exists for job`; client chooses the number; no history |
| PATCH | `/ai-drafting/versions/{version_id}` | Admin only; the review / edit action |
| GET / POST | `/ai-drafting/jobs/{job_id}/history` | List newest first / admin append |

### 2.4 Statuses and the edit rule

Free text, upper-cased. Backend defaults: job `QUEUED`, review `PENDING`, version `GENERATED`. The dashboard counts job `status` values `GENERATED`, `REVIEW_REQUIRED`, `APPROVED`, `FAILED`; the test moves a version `GENERATED` to `APPROVED`.

`AiDraftingVersionUpdate` has no `generated_text`, so the AI text cannot be overwritten. `edited_text`, `final_text`, `change_summary`, `editor_reference`, `reviewer_reference`, `document_reference`, `export_reference` and `notes` remain editable in every status, including after approval. When `status` changes, the handler fills `reviewer_reference` with the session user id unless supplied and writes `DRAFT_VERSION_STATUS_CHANGED` with `related_reference_type` for the version and `notes` `Version <n>`. Text edits without a status change are not recorded.

### 2.5 Frontend

Both pages are wired and read-only. The review page shows job details, a "Latest Draft" card that displays `final_text`, else `edited_text`, else `generated_text` (whatever the version's status), the versions table and the history. There is no editor, regenerate, send-for-review or save-to-documents action. Mock: `specs/mockscreens/21-ai/21.3 ai-drafting-assistant.png`, prompt `specs/mockscreens/prompts/21-ai/ai-drafting-assistant.md` (statuses Draft, Review Required, Approved).

---

## 3. Target design

```text
template (versioned, owned by compliance team)    entity context (tenant-scoped records:
   placeholders + fixed statutory wording            entity, directors, meeting, resolution,
            |                                         financial year, prior documents)
            +-------------------+--------------------+
                                v
         AI provider adapter: fills variables, drafts free-text sections only
                                |   records template version, prompt version, sources used
                                v
         version 1: generated_text (immutable)        status GENERATED
                                |
                                v
         preparer edits -> new version with edited_text, change_summary
                                |                     status REVIEW_REQUIRED
                                v
         checker approves (maker-checker, PR-016; approver != editor)
                                |                     status APPROVED, text locked
                                v
         document created in PR-013 as a new immutable document version;
         document_reference set; signing and filing happen in their own modules
```

Rules:

1. Templates are versioned data, not page code. Statutory wording (section references, quorum and notice-period statements) comes from the template and compliance rules; the model fills variables and drafts narrative only.
2. Every figure, name and date in the draft must trace to a source record listed on the version; untraceable values are highlighted for review.
3. Each edit creates a new version or at least a history entry; an approved version is read-only, and further changes start a new version.
4. The system never auto-finalises: no path sets `APPROVED`, writes `final_text` or creates the document without an authenticated approver action, and the approver must differ from the last editor for critical document types.
5. The output document is stored through the documents module as a new version, never replacing an existing one.

---

## 4. Gaps

1. No template engine, context builder or model call.
2. Version text stays editable after approval; text edits write no history.
3. Version numbers are client-chosen; creation writes no history.
4. No maker-checker link and no editor-versus-approver check.
5. `output_document_reference` and `document_reference` are free strings, not links to PR-013 document versions.
6. Pages are read-only, and the latest-draft card can show `final_text` on a version that is not approved.

---

## Related

- [ai-principles.md](ai-principles.md), [human-review.md](human-review.md)
- [PR-043 AI drafting](../../specs/PR-043-ai-drafting/README.md), [PR-024 meetings](../../specs/PR-024-meetings/README.md), [PR-025 resolutions and minutes](../../specs/PR-025-resolutions-minutes/README.md), [PR-013 documents](../../specs/PR-013-documents/README.md), [PR-016 workflow and tasks](../../specs/PR-016-workflow-tasks/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
