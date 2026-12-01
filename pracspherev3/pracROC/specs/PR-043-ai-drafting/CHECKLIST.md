# PR-043-ai-drafting — CHECKLIST.md

## 1. Purpose

Implementation checklist for PR-043 AI Drafting. Items are ticked only when the source file was opened and the item verified statically on 2026-10-03. Runtime items (migrations, tests, builds, smoke, sign-off) stay unticked until someone runs them and records evidence in [ACCEPTANCE.md](ACCEPTANCE.md).

---

## 2. Data model and migration

- [x] `backend/app/models/ai_drafting_job.py` defines `AiDraftingJob` → `ai_drafting_jobs` with `tenant_id` (CASCADE) and `entity_id` (SET NULL)
- [x] `backend/app/models/ai_drafting_version.py` defines `AiDraftingVersion` with `uq_ai_drafting_version_job_number`
- [x] `backend/app/models/ai_drafting_history.py` defines `AiDraftingHistory`
- [x] All three imported in `backend/app/models/__init__.py`
- [x] `backend/migrations/versions/0043_ai_drafting.py` — `revision = "0043_ai_drafting"`, `down_revision = "0042_ai_form_checker"`, three tables, eight indexes, one unique constraint, downgrade drops in child-first order
- [x] `0044_ai_compliance.py` revises `0043_ai_drafting`
- [ ] Model and migration index sets reconciled (`ix_ai_drafting_jobs_type`, `ix_ai_drafting_jobs_status` are migration-only)
- [ ] `alembic upgrade head` applied and `alembic heads` shows one head
- [ ] Follow-up migration for actor columns, FK references, vocabularies, approved-version lock

---

## 3. Schemas and API

- [x] `backend/app/schemas/ai_drafting.py` — 8 schemas (`AiDraftingJobCreate/Update/Read`, `AiDraftingVersionCreate/Update/Read`, `AiDraftingHistoryCreate/Read`)
- [x] `generated_text` excluded from `AiDraftingVersionUpdate`
- [x] `backend/app/api/v1/ai_drafting.py` declares the nine routes listed in [API.md](API.md), tag `ai-drafting`
- [x] Router registered in `backend/app/api/router.py` (`ai_drafting_router`, prefix `settings.api_prefix`)
- [x] Every handler depends on `get_tenant_context`; every select filters `tenant_id`
- [x] `require_admin` on `create_job`, `update_job`, `create_version`, `update_version`, `create_history`
- [x] `create_job` validates `entity_id` in-tenant (400) and writes `DRAFTING_JOB_CREATED`
- [x] `update_job` writes `DRAFTING_STATUS_CHANGED` on status change
- [x] `create_version` maps `IntegrityError` to 409
- [x] `update_version` drops null status, defaults `reviewer_reference` to the acting user, writes `DRAFT_VERSION_STATUS_CHANGED` with `event_at` and version reference
- [x] `list_jobs` supports `q`, `entity_id`, `drafting_type`, `status`, `review_status`, newest first
- [ ] Null `status` / `review_status` on job PATCH rejected (422) instead of reaching the database
- [ ] Create schema no longer accepts `status`, `review_status`, `reviewed_at`, `reviewer_reference`, timestamps
- [ ] Version create rejects `status = APPROVED` / `final_text`
- [ ] Lifecycle transition validation (job and version) with 409 on illegal moves
- [ ] Maker-checker: approver ≠ requester / editor; actor stored server-side
- [ ] Approved and superseded versions immutable; supersession automatic; checksum stored
- [ ] Pagination (`limit` / `offset`) on the three list endpoints
- [ ] Planned endpoints: `generate`, `cancel`, `submit-review`, `approve`, `reject`, `export`, `clauses`
- [ ] Dedicated permission codes (`ai_drafting.read` / `manage` / `review`) seeded and enforced

---

## 4. Generation pipeline (provider-neutral)

- [x] Placeholders confirmed: `backend/app/ai/drafting.py`, `client.py`, `guardrails.py` are one-line comments; `backend/app/ai/prompts/` holds only `.gitkeep` and `__init__.py`; `backend/app/workers/*` two-line placeholders
- [ ] `DraftingProvider` adapter interface + fake provider for tests
- [ ] Prompt registry with `prompt_version`; server writes `provider_name`, `model_name`, `prompt_version`, `schema_version`
- [ ] Drafting service: template body + merge fields (`backend/app/services/documents/merge_fields.py`) + source records + instructions
- [ ] Guardrails: redaction, injection detection, size caps, output schema check
- [ ] Worker task with retry / timeout / per-tenant quota; `QUEUED → GENERATING → GENERATED | FAILED`
- [ ] Provider settings in `backend/app/core/config.py` with fail-closed defaults outside local
- [ ] Hand-off to PR-025 / PR-013 / PR-037 creates new records only

---

## 5. Frontend

- [x] `frontend/src/api/aiDrafting.ts` — `listAiDraftingJobs`, `getAiDraftingJob`, `listAiDraftingVersions`, `listAiDraftingHistory` and the three types
- [x] `frontend/src/pages/ai-drafting/AiDraftingDashboardPage.tsx` wired to `listAiDraftingJobs` (read-only)
- [x] `frontend/src/pages/ai-drafting/AiDraftingReviewPage.tsx` wired to job / versions / history (read-only)
- [x] `frontend/src/App.tsx` — `#ai-drafting` in `staticRoutes`, `#ai-drafting/<id>` in `patternRoutes`
- [x] `frontend/src/app/navigation.ts` — `AI Drafting Assistant` → `#ai-drafting` under `AI Assistant`
- [ ] Mutation functions (`createAiDraftingJob`, `updateAiDraftingJob`, `createAiDraftingVersion`, `updateAiDraftingVersion`, generate / approve / reject / export)
- [ ] Drafting workspace per mock `21.3 ai-drafting-assistant.png`: details, sources, instructions, editor, variables, clauses, source references, review comments, actions
- [ ] Loading / empty / error / not-found states (`QueryState`); `useTenantQuery`; shared `ui` primitives; `DESIGN.md` formatting
- [ ] Entity and user names instead of UUIDs; "AI-generated — review required" indicator with source references
- [ ] Permission-aware actions; self-approval disabled
- [ ] Responsive tables (`scroll.x`), accessible editor and status tags
- [ ] `npx tsc --noEmit` and `npm run build` clean

---

## 6. Security and audit

- [x] Tenant scoping on all nine handlers verified in source
- [x] Cross-tenant `entity_id` rejected on create
- [x] Error bodies follow `core/exceptions.py` (`detail` + `error{code,message,request_id}`)
- [ ] Actor recorded on every history row; `review_status` and text edits audited
- [ ] Manual history endpoint restricted to allow-listed events or removed
- [ ] Provider allow-list, residency and data-minimisation documented and enforced before any adapter ships
- [ ] Root `SECURITY.md` known gap on client-supplied AI review references closed for this module

---

## 7. Tests

- [x] `backend/tests/test_ai_drafting_models.py` — three constructor tests present
- [x] `backend/tests/test_access_ai_review_and_secrets.py::test_approving_a_draft_version_records_reviewer_and_history` present
- [x] `#ai-drafting` listed in `frontend/e2e/pr053-critical-navigation.spec.ts`
- [ ] `tests/test_ai_drafting_api.py` (HTTP paths incl. 400 / 403 / 404 / 409)
- [ ] `tests/test_ai_drafting_tenant_isolation.py`
- [ ] Lifecycle / maker-checker / immutability tests
- [ ] Vitest for both pages; Playwright create → generate (fake) → approve flow
- [ ] `python -m pytest tests/test_ai_drafting_models.py -q` executed with recorded result
- [ ] Full backend suite executed with recorded result

---

## 8. Documentation

- [x] Twelve spec documents present in `specs/PR-043-ai-drafting/`
- [x] Mock screen and prompt referenced (`specs/mockscreens/21-ai/21.3 ai-drafting-assistant.png`, `prompts/21-ai/ai-drafting-assistant.md`)
- [ ] `docs/ai/drafting.md` and `docs/ai/human-review.md` completed and consistent with this spec
- [ ] `CHANGELOG.md` entry when generation ships
- [ ] [ACCEPTANCE.md](ACCEPTANCE.md) signed

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
