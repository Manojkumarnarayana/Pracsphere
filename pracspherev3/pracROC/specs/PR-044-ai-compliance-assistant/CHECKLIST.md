# PR-044-ai-compliance-assistant — CHECKLIST.md

## 1. Purpose

Implementation checklist for the AI Compliance Assistant. Ticked items were verified by opening the named
source file in the working tree; runtime items (migrations, tests, builds, smoke, sign-off) stay unticked
because nothing was executed.

---

## 2. Database and migration

- [x] `backend/migrations/versions/0044_ai_compliance.py` exists; `revision = "0044_ai_compliance"`, `down_revision = "0043_ai_drafting"`.
- [x] `0045_automation.py` revises `0044_ai_compliance` (chain intact at this link).
- [x] `upgrade()` creates `ai_compliance_sessions` (22 columns), `ai_compliance_messages` (18), `ai_compliance_history` (12).
- [x] Six FKs with `ondelete` (`CASCADE` to tenants / sessions, `SET NULL` to entities) and eight named indexes.
- [x] `downgrade()` drops the three tables in child-first order.
- [ ] `alembic upgrade head` applied on a clean database.
- [ ] `alembic heads` shows a single head.
- [ ] `alembic downgrade 0043_ai_drafting` verified.
- [ ] Planned: `CHECK` constraints on status / role / confidence; composite indexes; `actor_user_id` on history; `JSONB` columns.

---

## 3. Models and schemas

- [x] `backend/app/models/ai_compliance_session.py` — `AiComplianceSession`, `__tablename__ = "ai_compliance_sessions"`.
- [x] `backend/app/models/ai_compliance_message.py` — `AiComplianceMessage`, `confidence_score Numeric(8, 6)`.
- [x] `backend/app/models/ai_compliance_history.py` — `AiComplianceHistory`.
- [x] All three imported in `backend/app/models/__init__.py`.
- [x] `backend/app/schemas/ai_compliance.py` — 8 schemas; `AiComplianceMessageUpdate` has no `message_text`; `confidence_score ge=0 le=1`.
- [ ] Planned: `Literal` types for `status`, `review_status`, `role`, `event_type`; structured models for source references and recommended actions.

---

## 4. Router and backend

- [x] `backend/app/api/v1/ai_compliance.py` declares 10 routes under `/ai-compliance` (sessions ×4, session messages ×2, tenant messages ×2, history ×2).
- [x] Included in `backend/app/api/router.py` with `settings.api_prefix` (`/api/v1`).
- [x] Every handler depends on `get_tenant_context`; every statement filters `tenant_id`.
- [x] `create_session` validates `entity_id` against the tenant (400 `Invalid entity`).
- [x] `require_admin` gates all five mutations (`owner` / `admin` / `superuser`).
- [x] History written on `SESSION_CREATED`, `SESSION_STATUS_CHANGED`, `MESSAGE_CREATED`, `MESSAGE_REVIEWED`.
- [x] `create_message` sets `session.last_message_at = datetime.now(timezone.utc)`.
- [x] `review_message` defaults `reviewer_reference` to the caller id when the review status changes.
- [x] `GET /ai-compliance/messages` bounded by `limit` 1–500.
- [x] `backend/app/ai/{client,compliance_review,guardrails}.py` confirmed as 1–2 line placeholder comments; `prompts/` holds only `.gitkeep` and `__init__.py`.
- [ ] Planned: provider-neutral adapter in `backend/app/ai/client.py`.
- [ ] Planned: guardrails (pre / post) in `backend/app/ai/guardrails.py`.
- [ ] Planned: tenant-scoped retrievers and `POST /sessions/{id}/ask`.
- [ ] Planned: `REVIEW_REQUIRED` transition on `ASSISTANT` message; history on session `review_status` change.
- [ ] Planned: server-only `ASSISTANT` / `SYSTEM` roles; reviewer ≠ owner check.
- [ ] Planned: pagination on `GET /sessions`, `/sessions/{id}/messages`, `/sessions/{id}/history` (PR-057 MEDIUM).
- [ ] Planned: permission codes `ai_compliance.read / ask / review / manage` (PR-047).
- [ ] Planned: provider settings in `backend/app/core/config.py` (none exist).

---

## 5. Frontend

- [x] `frontend/src/api/aiCompliance.ts` — 4 `GET` functions and 3 types.
- [x] `frontend/src/pages/ai-compliance/AiComplianceDashboardPage.tsx` wired to `listAiComplianceSessions` (not a `PendingScreen`).
- [x] `frontend/src/pages/ai-compliance/AiComplianceSessionPage.tsx` wired to session / messages / history (not a `PendingScreen`).
- [x] `frontend/src/App.tsx` — `staticRoutes['#ai-compliance']` and `patternRoutes` `^#ai-compliance\/<ID>$`.
- [x] `frontend/src/app/navigation.ts` — group `ai` "AI Assistant" (icon `Bot`), child "AI Assistant Home" → `#ai-compliance`.
- [x] Mock `specs/mockscreens/21-ai/21.1 ai-assistant-home.png` and prompt `specs/mockscreens/prompts/21-ai/ai-assistant-home.md` located and compared.
- [ ] `npx tsc --noEmit` clean.
- [ ] `npm run build` succeeds.
- [ ] Planned: "Ask AI" composer, source-scope checkboxes, suggested questions (mock 21.1).
- [ ] Planned: Accept / Correct / Reject actions and citation / action rendering on the session screen.
- [ ] Planned: `useTenantQuery` + `QueryState` loading / empty / error states; refetch on tenant switch.
- [ ] Planned: `Page` / `StatCard` / `SectionCard` / `StatusTag` primitives; entity names instead of UUIDs; date formatting; `scroll={{ x }}` on tables (PR-058 LOW ×6).
- [ ] Planned: on-screen disclaimer (assistive, not legal / MCA guidance).

---

## 6. Security and audit

- [x] Bearer + `X-Tenant-ID` required on all routes (via `get_tenant_context`).
- [x] Cross-tenant session / message access returns 404 (`get_session_or_404`, `review_message`).
- [x] Original `message_text` immutable through the API.
- [x] History append-only (no update / delete route).
- [ ] Planned: validate `linked_reference_id` / JSON-embedded ids against the tenant.
- [ ] Planned: central audit events with actor id (PR-048).
- [ ] Planned: prompt / completion logging, PII redaction before provider calls.

---

## 7. Tests

- [x] `backend/tests/test_ai_compliance_models.py` — 3 constructor tests present.
- [x] `backend/tests/test_access_ai_review_and_secrets.py` — 3 functions covering `review_message` and `list_tenant_messages` present (`tests/access_slice_fakes.py` helper exists).
- [x] `frontend/e2e/pr053-critical-navigation.spec.ts` includes `#ai-compliance`.
- [ ] `python -m pytest tests/test_ai_compliance_models.py tests/test_access_ai_review_and_secrets.py -q` run.
- [ ] Planned: T-AIC-01 … T-AIC-13 from `TESTING.md` §4 written and green.
- [ ] Planned: grounding / provider-neutrality tests T-AIC-14, T-AIC-15 after the pipeline exists.

---

## 8. Documentation

- [x] 12 spec files present in this folder with the house title line.
- [x] `README.md` Known Gaps aligned with PR-056 / PR-057 / PR-058 audit findings for this module.
- [x] `docs/ai/compliance-review.md`, `human-review.md`, `confidence-scoring.md` describe the PR-044 tables, review flow and confidence column (docs track).
- [ ] `CHANGELOG.md` entry for PR-044 (none found; team-maintained).

---

## 9. Acceptance

- [ ] Manual smoke script (`TESTING.md` §6) executed and evidence captured.
- [ ] `ACCEPTANCE.md` criteria §4.1–4.5 and §4.8 verified.
- [ ] `ACCEPTANCE.md` criteria §4.6–4.7 (grounded answering) implemented and verified.
- [ ] Sign-off table completed.

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
