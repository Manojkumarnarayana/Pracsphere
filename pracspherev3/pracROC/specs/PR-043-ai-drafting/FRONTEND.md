# PR-043-ai-drafting — FRONTEND.md

## 1. Purpose

Describes the two AI Drafting screens as they exist in `frontend/src/pages/ai-drafting/`, how they are routed and reached, which API functions they call, how they compare with the approved mock `specs/mockscreens/21-ai/21.3 ai-drafting-assistant.png`, and what the target workspace must add. Look and feel is governed by root `DESIGN.md`; this document does not restate tokens.

---

## 2. Routes and navigation

Routing is hash-based (`frontend/src/App.tsx`, `resolvePage(hash)`); there is no React Router table.

| Hash | Source | Component | File |
|---|---|---|---|
| `#ai-drafting` | `staticRoutes` entry `'#ai-drafting'` | `AiDraftingDashboardPage` | `frontend/src/pages/ai-drafting/AiDraftingDashboardPage.tsx` |
| `#ai-drafting/<id>` | `patternRoutes` — `new RegExp(\`^#ai-drafting\/${ID}$\`)` with `ID = '([0-9a-fA-F-]+)'` | `AiDraftingReviewPage jobId={id}` | `frontend/src/pages/ai-drafting/AiDraftingReviewPage.tsx` |

Both render inside `ProtectedRoute → AuthBootstrap → AppLayout`. Sidebar (`frontend/src/app/navigation.ts`): group `ai`, label `AI Assistant`, icon `Bot`, group hash `#ai-compliance`; children `AI Assistant Home` (`#ai-compliance`), `AI Document Extraction` (`#ai-extraction`), **`AI Drafting Assistant` (`#ai-drafting`)**, `AI Form Checker` (`#ai-form-checker`). The review page is reached only by clicking a row on the dashboard; no other module links to it.

---

## 3. API client

`frontend/src/api/aiDrafting.ts` over the shared axios instance `frontend/src/api/client.ts` (adds `Authorization` and `X-Tenant-ID`, refreshes on 401):

| Function | Call | Used by |
|---|---|---|
| `listAiDraftingJobs(params?)` | `GET /api/v1/ai-drafting/jobs` with `q`, `entity_id`, `drafting_type`, `status`, `review_status` | Dashboard (only `q` is passed) |
| `getAiDraftingJob(jobId)` | `GET /api/v1/ai-drafting/jobs/{id}` | Review |
| `listAiDraftingVersions(jobId)` | `GET /api/v1/ai-drafting/jobs/{id}/versions` | Review |
| `listAiDraftingHistory(jobId)` | `GET /api/v1/ai-drafting/jobs/{id}/history` | Review |

Types `AiDraftingJob`, `AiDraftingVersion`, `AiDraftingHistory` mirror the read schemas (without `created_at`). There is no function for `POST` / `PATCH`; the UI cannot create, edit, generate, approve or reject.

---

## 4. Screens as built

### 4.1 `AiDraftingDashboardPage` — wired, read-only

- State: `useState` for `rows` and `query`; `load()` called once from `useEffect(() => { load() }, [])` and again on `Input.Search` submit. Not TanStack Query; there is no cache key and the tenant is not an effect dependency, so switching organisation does not refetch until the next search.
- Header: eyebrow text "AI Assistant", `Title level={2}` "AI Drafting".
- Five antd `Card > Statistic`: Draft Jobs (`rows.length`), Generated, Review Required, Approved, Failed — computed client-side from exact `status` values `GENERATED`, `REVIEW_REQUIRED`, `APPROVED`, `FAILED`.
- `Input.Search` placeholder "Search title, template, source or model" (430 px) → `listAiDraftingJobs({ q })`.
- antd `Table` (`pageSize 12`) columns: Draft (title button → `window.location.hash = '#ai-drafting/<id>'`, with `drafting_type` beneath), Entity (`entity_id` raw UUID), Template, Provider, Model, Review (`Tag`), Status (`Tag` green for `APPROVED`, red for `FAILED`, blue otherwise).
- No loading, empty or error state; a failed request rejects an unhandled promise. Fixed `maxWidth: 1450`. Four Low findings in `docs/audits/pr058-frontend-ux-accessibility.md` (`LOADING_STATE`, `ERROR_STATE`, `RAW_IDENTIFIER`, `RESPONSIVE`).

### 4.2 `AiDraftingReviewPage` — wired, read-only

- Props `{ jobId }`. `useEffect` fires three parallel requests (`getAiDraftingJob`, `listAiDraftingVersions`, `listAiDraftingHistory`) and stores them with `useState`.
- While `job` is null it renders `<Text>Loading drafting job...</Text>`; a 404 or network error leaves that text forever (no error branch).
- Header: eyebrow "AI Assistant / Drafting Review", `Title` = `job.title`, tags `drafting_type` (blue), `status`, `review_status`.
- Card "Drafting Job": antd `Descriptions` (3 columns) — Entity, Template, Source, Provider, Model, Reviewer, Output Document, Error (raw values or `-`).
- Card "Latest Draft - Version N" (only when versions exist): `Paragraph` with `whiteSpace: pre-wrap`, `maxHeight 520`, showing `final_text || edited_text || generated_text || 'No draft text available.'`. Latest = highest `version_number`.
- Card "Versions": table (`pageSize 10`) — Version, Status tag, Editor, Reviewer, Change Summary, Document, Export.
- Card "Activity History": table (`pageSize 8`) — Event, From, To, Event At (raw ISO string), Reference Type, Reference, Notes.
- No action buttons, no editor, no diff between versions, no source references, no comments.

---

## 5. State, caching, loading / empty / error

As built: component-local `useState`; no TanStack Query, no `useTenantQuery`, no `QueryState`; empty tables show antd's default "No data"; errors are unhandled. Target: `useTenantQuery(['ai-drafting', 'jobs', filters], …)` and per-job keys so the tenant id is part of the cache key; mutations through `useMutation` invalidating those keys; `QueryState` around each section; explicit not-found state for the review page; optimistic status tags disabled until the server confirms.

---

## 6. Permission-aware UI

None. `frontend/src/app/permissions.ts` is a placeholder and the pages read nothing from `authStore` / `tenantStore`. Target: hide or disable Generate, Edit, Send for Review, Approve, Reject, Save to Documents unless the membership role (today) or permission code (PR-047 target, proposed `ai_drafting.manage` / `ai_drafting.review`) allows it, and disable Approve for the job's requester and the version's editor.

---

## 7. Mapping to mock screens and prompts

Mock `specs/mockscreens/21-ai/21.3 ai-drafting-assistant.png`, prompt `specs/mockscreens/prompts/21-ai/ai-drafting-assistant.md` (archetype W — workspace, per `DESIGN.md` §8):

| Mock region | Prompt requirement | As built |
|---|---|---|
| Summary cards: Sources Used, Open Review Comments, Current Version Status, AI Confidence | Sources Used, Open Review Comments (the other two appear in the mock only) | Not built (dashboard has job-count cards instead) |
| 1. Document Details: Document Type, Entity, Meeting / Event Context + date, Purpose | document type, entity, meeting/event context | Read-only `Descriptions` on the review page; no form |
| 2. Source Records: checklist of Company Master, Directors & KMP, Previous Board Resolutions, Financial Data, Statutory Templates | source records | `source_reference_id` shown as text only |
| 3. Drafting Instructions with Tone, "Include Act/Rule References", "Use Company Data" | drafting instructions | `instruction_text` is stored but not displayed |
| 4. Generated Draft rich-text editor, Regenerate Section, word / character count, version selector, Draft status | generated draft, version status | Plain `Paragraph` of latest text; no editor, no version selector |
| Template Variables panel (`{{company_name}}`, `{{cin}}`, …) grouped Company / Directors / Meeting / Compliance | template variables | Not built; `variables_json` not displayed. Backend catalogue exists in `backend/app/services/documents/merge_fields.py` (PR-013) |
| Clause Suggestions with Insert Clause | clause suggestions | Not built; no clause endpoint |
| Source References / Review Comments tabs | source references, reviewer notes | History table only |
| Actions Generate Draft, Send for Review, Save to Documents, Regenerate Section, Insert Clause, Edit Draft | all | None |
| Statuses Draft, Review Required, Approved | status types | `status` / `review_status` tags with raw values |

Mock `21.1 ai-assistant-home.png` (prompt `ai-assistant-home.md`) shows the "Draft Document" entry and a "Review Required" card on the AI home, which is PR-044's `#ai-compliance` page. There is no mock for the drafting list.

---

## 8. Design-system usage

As built both pages use raw antd (`Card`, `Statistic`, `Table`, `Tag`, `Descriptions`, `Input.Search`, `Typography`) with inline styles and none of the shared primitives in `frontend/src/components/ui/`. Target per `DESIGN.md`: `Page` (breadcrumbs AI Assistant › Drafting Assistant, title, actions), `StatCard` for the four summary cards, `SectionCard` for each numbered region, `StatusTag` (`statusTone` is an exact-key lookup: `APPROVED` green, `IN_REVIEW` / `PENDING_REVIEW` orange, `REVIEW_REQUIRED` red, unknown values slate), `FilterBar` for type / status / entity filters, `KeyValueGrid` for job metadata, `ActivityList` for history, `QueryState` for loading / error. Dates via `frontend/src/utils/format.ts` (`15 Oct 2026`, `12 Mar 2025, 11:24 AM`). DESIGN.md §9: AI output is shown with confidence and source reference and stays "Review Required" until a person accepts, edits or rejects it — the review page must make that state and those actions explicit.

---

## 9. Accessibility and responsive notes

- Row navigation uses a real `<button>` (keyboard reachable) but has no accessible name beyond the title text; the status `Tag`s carry colour only.
- Tables have no `scroll={{ x }}`, so at phone width the seven-column tables are expected to overflow horizontally (not rendered in this review). `maxWidth: 1450` with 24 px padding is the only layout rule.
- The latest-draft `Paragraph` is a 520 px scroll region without a label or focus ring.
- Target: editor with ARIA labels, version diff with text alternatives, focus management when switching versions, `scroll.x` on tables, 16 px gutters at small widths.

---

## 10. Gaps against target

1. No create / generate flow: the mock's workspace (details, sources, instructions, variables, clauses) does not exist; the UI can only display what an API client created.
2. No review actions (Edit, Send for Review, Approve, Reject, Save to Documents) and no mutation functions in `aiDrafting.ts`.
3. No loading / empty / error / not-found states; unhandled promise rejections.
4. Raw UUIDs and ISO timestamps rendered; no entity / user name resolution.
5. Local state instead of `useTenantQuery`; tenant switch does not refetch.
6. No use of shared `ui` primitives; inline styles; fixed width.
7. No source references, confidence or "AI-generated — review required" banner as DESIGN.md §9 requires.
8. No tests: `frontend/src/App.test.tsx` does not cover these routes; only the PR-053 Playwright smoke loads `#ai-drafting`.
