# PR-044-ai-compliance-assistant — FRONTEND.md

## 1. Purpose

Describes the two AI Compliance Assistant screens as they exist in `frontend/src/pages/ai-compliance/`, how
they are routed and reached from the sidebar, which API functions they call, and what the target design (mock
`21.1 ai-assistant-home`) still requires. Both pages were opened for this review; neither renders the
`PendingScreen` placeholder — both are wired to the API.

---

## 2. Routes and navigation

From `frontend/src/App.tsx`:

| Hash | Resolution | Component | Props |
|---|---|---|---|
| `#ai-compliance` | `staticRoutes['#ai-compliance']` (line 252) | `AiComplianceDashboardPage` | — |
| `#ai-compliance/<id>` | `patternRoutes` entry with pattern `^#ai-compliance\/${ID}$` (template literal, `ID = '([0-9a-fA-F-]+)'` at line 274; entry at lines 439–440) | `AiComplianceSessionPage` | `sessionId={id}` |

Unknown hashes fall back to `DashboardPage`; the id pattern accepts any hex-and-dash string, so a malformed id
reaches the page and produces a 422 from the API.

From `frontend/src/app/navigation.ts`, group key `ai`, label **AI Assistant**, icon `Bot` (lucide), group hash
`#ai-compliance`, children:

| Label | Hash | Owning batch |
|---|---|---|
| AI Assistant Home | `#ai-compliance` | PR-044 |
| AI Document Extraction | `#ai-extraction` | PR-041 |
| AI Drafting Assistant | `#ai-drafting` | PR-043 |
| AI Form Checker | `#ai-form-checker` | PR-042 |

There is no sidebar entry for a session detail; it is reached from the dashboard table.

---

## 3. API client

`frontend/src/api/aiCompliance.ts` (92 lines) over the shared axios `apiClient` (`frontend/src/api/client.ts`),
which injects `Authorization: Bearer` and `X-Tenant-ID` from `authStore` / `tenantStore` and retries once after
a 401 refresh.

| Function | Request | Returns |
|---|---|---|
| `listAiComplianceSessions(params?)` | `GET /api/v1/ai-compliance/sessions` with `q`, `entity_id`, `module_code`, `status`, `review_status` | `AiComplianceSession[]` |
| `getAiComplianceSession(sessionId)` | `GET /api/v1/ai-compliance/sessions/{id}` | `AiComplianceSession` |
| `listAiComplianceMessages(sessionId)` | `GET /api/v1/ai-compliance/sessions/{id}/messages` | `AiComplianceMessage[]` |
| `listAiComplianceHistory(sessionId)` | `GET /api/v1/ai-compliance/sessions/{id}/history` | `AiComplianceHistory[]` |

Types `AiComplianceSession`, `AiComplianceMessage`, `AiComplianceHistory` mirror the `*Read` schemas except
that they omit `created_at` (`confidence_score` is typed `string | null` because the API serialises `Decimal` as a string). There are no
`POST` / `PATCH` functions: the client cannot create sessions, post questions or review answers.

---

## 4. Screens

### 4.1 `AiComplianceDashboardPage.tsx` — `#ai-compliance` (wired)

- State: `rows` (`useState<AiComplianceSession[]>`), `query` (`useState('')`). `load()` calls
  `listAiComplianceSessions({ q: query || undefined })`; invoked once on mount (`useEffect` with `[]`) and on
  `Input.Search` submit. No TanStack Query, no `useTenantQuery`: switching organisation does not refetch until
  the page remounts.
- Renders (antd only): breadcrumb-style `Text` "AI Assistant", `Title` "AI Compliance Assistant"; four
  `Card`/`Statistic` counters — Sessions (`rows.length`), Open (`status === 'OPEN'`), Review Required
  (`status === 'REVIEW_REQUIRED'`), Resolved (`status === 'RESOLVED'`) computed client-side with `useMemo`;
  a `Card` with `Input.Search` (placeholder "Search title, topic or linked reference", width 430) and a
  `Table` (`pageSize 12`, client-side pagination over the full unpaginated response).
- Table columns: Session (title button + `topic || module_code || 'General'`; click sets
  `window.location.hash = '#ai-compliance/<id>'`), Entity (`entity_id` raw UUID), Module, Owner
  (`owner_reference` raw), Last Message (`last_message_at` raw ISO string), Review (`Tag`), Status (`Tag`
  green `RESOLVED`, gold `REVIEW_REQUIRED`, blue otherwise).
- Loading / empty / error: none. A rejected promise is unhandled; the table shows antd's default empty state
  until data arrives. Layout `maxWidth: 1450`, `padding: 24`.
- No create action, no filters other than `q`, no permission-aware rendering.

### 4.2 `AiComplianceSessionPage.tsx` — `#ai-compliance/<id>` (wired)

- Props `{ sessionId: string }`. One `useEffect` on `[sessionId]` fires three independent requests:
  `getAiComplianceSession`, `listAiComplianceMessages`, `listAiComplianceHistory`, each into its own `useState`.
- Until `session` resolves it renders `<main>` with the text "Loading compliance session..." (the only
  loading state in the module). Messages and history may populate before or after; no error handling.
- Header: `Text` "AI Assistant / Compliance Session", `Title` = `session.title`, tags `module_code || 'GENERAL'`
  (blue), `status`, `review_status`.
- Card "Session Context": `Descriptions` (3 columns) — Entity (`entity_id` raw or `-`), Topic, Linked
  Reference (`linked_reference_id`), Provider, Model, Owner, Reviewer, Avg. Confidence (mean of numeric
  `confidence_score` × 100, rounded, `%`; `-` when none).
- Card "Conversation": one small `Card` per message in `created_at` order, title tags `role` (blue when
  `ASSISTANT`) and `review_status`; body `corrected_message_text || message_text` in a pre-wrapped
  `Paragraph`; "Reviewer: <reviewer_feedback>" when present. `source_references_json` and
  `recommended_actions_json` are not rendered.
- Card "Activity History": `Table` (`pageSize 8`) columns Event, From, To, Event At, Reference Type,
  Reference, Notes — raw values.
- No actions: no reply composer, no Accept / Correct / Reject, no status change.

---

## 5. State and caching

Local component state only. No query keys, no cache invalidation, no optimistic updates. The tenant switcher
(`tenantStore`) affects only the header the axios interceptor sends; stale rows from a previous tenant remain
visible until the next `load()`.

---

## 6. Permission-aware UI

None. `frontend/src/app/permissions.ts` is a placeholder; the pages do not read `membership_role`, so a
`member` sees the same read-only screens as an `owner` (and the backend would reject any mutation anyway).

---

## 7. Mapping to mock screens and prompts

Mock: `specs/mockscreens/21-ai/21.1 ai-assistant-home.png`; prompt `specs/mockscreens/prompts/21-ai/ai-assistant-home.md`.

| Mock element | Built? | Notes |
|---|---|---|
| Header actions Ask AI, Open Form Checker, Extract Document, Draft Document, Run Compliance Review | No | no actions on the dashboard |
| Summary cards Recent AI Actions, Review Required, Source / Evidence | Partial | four session-status counters instead; no evidence counts |
| AI Compliance Search bar with "All Sources" and "Search across" checkboxes (Clients, Entities, MCA Filings, Documents, Registers, Compliance Tasks, Guidelines & Rules) | No | only a title / topic / reference text search |
| Suggested Questions row | No | — |
| Tool cards (Form Checker, Document Extraction, Drafting Assistant, Compliance Review, Financial Mapping) | No | sibling tools reachable only via sidebar |
| Recent AI Activity table | Partial | sessions table instead of cross-tool activity |
| Needs Human Review panel | No | `GET /ai-compliance/messages?review_status=PENDING` exists but no UI consumes it |
| Evidence Insights donut | No | — |
| Human-review reminders / source indicators | No | — |

No mock exists for the session detail screen; the closest references are the review-centric mocks
`21.2 ai-document-extraction.png` and `21.3 ai-drafting-assistant.png` (per-item Accept / Edit / Reject, source
references, reviewer notes).

---

## 8. Design-system usage

Neither page uses the shared primitives in `frontend/src/components/ui/` (`Page`, `StatCard`, `SectionCard`,
`StatusTag`, `FilterBar`, `KeyValueGrid`, `ActivityList`, `QueryState`) nor the `pr-*` classes from
`frontend/src/styles/global.css`; they use raw antd `Card`, `Statistic`, `Table`, `Tag`, `Descriptions` with
inline styles. Status colours are hard-coded (`green` / `gold` / `blue`) instead of the `DESIGN.md` §3.2 status
mapping. See root `DESIGN.md` §5 (page anatomy), §6 (components) and §9 ("AI output needs human review").

---

## 9. Accessibility and responsive notes

- Row navigation uses a real `<button type="button">`, so it is keyboard-reachable; it has no `aria-label`
  beyond its visible text.
- Tables rely on antd defaults; no `scroll={{ x }}`, so narrow viewports overflow horizontally
  (PR-058 `RESPONSIVE`, `maxWidth: 1450`).
- Raw UUIDs and ISO timestamps are shown without formatting (PR-058 `RAW_IDENTIFIER`; `utils/format.ts` not used).
- No live region or status text for loading / error on the dashboard (PR-058 `LOADING_STATE`, `ERROR_STATE`).

---

## 10. Gaps against target

1. No composer: a user cannot ask a question from the UI (`REQ-AIC-FE-006`).
2. No review actions and no rendering of citations / recommended actions / confidence per message (`REQ-AIC-FE-007`).
3. No create-session form; no status / review filters; no entity name lookup (`REQ-AIC-FE-008`).
4. No `useTenantQuery` / `QueryState`: no loading, empty, error states; tenant switch does not refetch (`REQ-AIC-FE-005`).
5. No use of `Page` / `StatCard` / `SectionCard` / `StatusTag`; inline styling diverges from `DESIGN.md` (`REQ-AIC-FE-009`).
6. No disclaimer text that answers are assistive and not legal / MCA guidance (`REQ-AIC-DOC-003`).
7. No frontend unit test; only the PR-053 Playwright smoke that `#ai-compliance` loads without "Application error".
