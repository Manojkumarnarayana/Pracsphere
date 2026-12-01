# PR-037-communications — FRONTEND.md

## 1. Purpose

What the communications screens do today, how they reach the API, how they map to mock screens 18.1 and 18.2, and
what the target screens still need. Look-and-feel rules are in the root `DESIGN.md`; this document does not restate
tokens.

---

## 2. Routes and navigation

Routing is hash-based (`frontend/src/App.tsx`, `resolvePage`): static routes are checked first, then pattern routes.

| Hash | Component | Source | Kind |
| --- | --- | --- | --- |
| `#communications` | `CommunicationsInboxPage` | `staticRoutes` (`'#communications': () => <CommunicationsInboxPage />`) | wired, read-only |
| `#communications/bulk-email` | `BulkEmailPage` | `staticRoutes` | `PendingScreen` placeholder |
| `#communications/<id>` | `CommunicationThreadPage threadId={id}` | `patternRoutes` entry ``new RegExp(`^#communications\/${ID}$`)`` with `ID = '([0-9a-fA-F-]+)'` | wired, read-only |

`bulk-email` contains non-hex characters, so the pattern route cannot capture it; the static route wins anyway
because static routes are resolved first.

Sidebar (`frontend/src/app/navigation.ts`): group `key: 'communications'`, label "Communications", icon
`MessageSquare` (lucide-react), `hash: '#communications'`, children "Communications Dashboard" (`#communications`)
and "Bulk Email" (`#communications/bulk-email`). The dashboard mock's sidebar additionally shows Email Templates,
SMS Templates, Reminders and Campaigns; none is defined.

---

## 3. API client — `frontend/src/api/communications.ts`

Types: `CommunicationThread`, `CommunicationMessage`, `CommunicationRecipient`, `CommunicationHistory` (field
names mirror the backend read schemas; all nullable backend fields are `string | null`).

| Function | Call | Used by |
| --- | --- | --- |
| `listCommunicationThreads(params?)` | `GET /api/v1/communications/threads` with `q`, `entity_id`, `channel`, `status`, `priority` | Inbox (only `q`) |
| `getCommunicationThread(threadId)` | `GET /api/v1/communications/threads/{id}` | Thread page |
| `listCommunicationMessages(threadId)` | `GET /api/v1/communications/threads/{id}/messages` | Thread page |
| `listCommunicationRecipients(messageId)` | `GET /api/v1/communications/messages/{id}/recipients` | nobody |
| `listCommunicationHistory(threadId)` | `GET /api/v1/communications/threads/{id}/history` | Thread page |

Missing against the router: no function for `POST /threads`, `PATCH /threads/{id}`, `POST .../messages`,
`POST .../recipients`, `POST .../history`, `GET /messages`, `GET /recipient-directory`, `GET` / `POST /campaigns`.
No types for `CommunicationMessageListItem`, `CommunicationDirectoryEntry`, `CommunicationCampaignRead`.

All calls go through `apiClient` (`frontend/src/api/client.ts`), whose request interceptor adds
`Authorization: Bearer` from the auth store and `X-Tenant-ID` from the active tenant, and whose response
interceptor refreshes on 401.

---

## 4. Screens

### 4.1 Communications Inbox — `CommunicationsInboxPage.tsx` (`#communications`)

- **Wired.** On mount calls `listCommunicationThreads({ q })`; `Input.Search` re-runs it on submit.
- Renders a header ("Communications" / "Communications Inbox"), four antd `Card` + `Statistic` counters computed
  client-side from the loaded rows (`Threads` = length, `Open` = `status === 'OPEN'`, `Waiting` =
  `status === 'WAITING'`, `High Priority` = `priority in ['HIGH','URGENT']`), and a `Table` (page size 12) with
  columns Thread (subject + `linked_reference_type || 'General'`, click sets `window.location.hash` to
  `#communications/<id>`), Channel, Entity (raw `entity_id`), Owner (`owner_reference`), Last Message (raw ISO
  string), Priority (`Tag` red for HIGH / URGENT), Status (`Tag`).
- No channel / status / priority / entity filter controls although the API supports them; no create action.
- State: `useState` for rows and query; `useEffect(() => { load() }, [])`. Not `useTenantQuery`; switching tenant
  does not refetch unless the page remounts.
- Loading: none (table shows empty until data arrives). Empty: antd `Table` default. Error: none (a rejected
  promise is unhandled).
- Layout: `<main style={{ padding: 24, maxWidth: 1450 }}>` with raw antd; not `Page` / `StatCard` / `SectionCard`.

### 4.2 Thread Details — `CommunicationThreadPage.tsx` (`#communications/<id>`)

- **Wired.** `useEffect([threadId])` fires `getCommunicationThread`, `listCommunicationMessages`,
  `listCommunicationHistory` in parallel and stores each result.
- Renders the subject with `Tag`s for channel / priority / status; a "Thread Details" `Descriptions` (Entity by
  UUID, Linked Type, Linked Reference, Provider, External Thread, Owner, Last Message, Closed At); a "Messages"
  `Table` (page size 10: subject + sender, Direction, Channel, Sent, Received, Delivered, Read, Status); an
  "Activity History" `Table` (page size 8: Event, From, To, Event At, Reference Type, Reference, Notes).
- Does not render `body_text` / `body_html`, recipients (`listCommunicationRecipients` is unused), error fields or
  `document_reference`; no reply, close, add-recipient or edit action.
- Loading: a single `Text` "Loading communication thread..." until the thread arrives. Error: none; a 404 leaves
  the loading text forever.
- Layout: raw antd, `maxWidth: 1350`.

### 4.3 Bulk Email — `BulkEmailPage.tsx` (`#communications/bulk-email`)

- **Placeholder.** `return <PendingScreen title="Bulk Email" />` — `PendingScreen` renders `Page` + `SectionCard`
  + antd `Empty` with "This screen is not available yet." No API call.
- The backend side of this screen exists (`GET /recipient-directory`, `POST /campaigns`); only the client functions
  and the page are missing.

---

## 5. State and caching

No TanStack Query usage in this module; no Zustand slice. Data lives in component state and is refetched on mount
only. Target: `useTenantQuery(['communications','threads', params], …)` so the cache key includes the tenant id, with
`QueryState` for loading / error / empty and `useMutation` + invalidation for compose / patch / campaign.

---

## 6. Permission-aware UI

None. `frontend/src/app/permissions.ts` is a placeholder; the pages do not know the membership role. Target: hide
compose / reply / close / send actions unless the caller is owner / admin (or, after PR-047, holds the relevant
permission code), and show a read-only banner otherwise.

---

## 7. Mock screens and prompts

| Mock | Prompt requires | As built |
| --- | --- | --- |
| `specs/mockscreens/18-communications/18.2 communications-dashboard.png` (`prompts/18-communications/communications-dashboard.md`) | cards Emails Sent / SMS Sent / Failed / Reminders Due; filters Channel / Client / Entity / Date / Status; volume-by-channel chart; status donut; recent client communications; recent bulk campaigns; pending document-request reminders; failed messages; actions Compose Email / Send SMS / Create Bulk Campaign / Send Reminder | thread table with subject search and four thread counters; nothing else. Data for "Recent Bulk Campaigns" (`GET /campaigns`) and "Recent Client Communications" (`GET /messages`) exists server-side; "Reminders Due", "Pending Document Request Reminders" and the counts by channel do not. |
| `specs/mockscreens/18-communications/18.1 bulk-email.png` (`prompts/18-communications/bulk-email.md`) | filters Client / Entity Type / Compliance Status / Due Date; Selected and Excluded recipient cards with reasons (missing email, opted out, duplicate, inapplicable); recipients table with include toggles; compose with template, subject, editor, `{{variables}}`, attachments; preview; status Draft / Ready / Scheduled; actions Preview Recipients / Preview Email / Schedule / Send Bulk Email | `PendingScreen`. The directory returns name, type, email, status, client, entity, entity type, `compliance_status`, `next_due_date` — enough for the filters, the include toggles and the "Missing Email" exclusion. "Opted Out" has no data; templates and attachments have no backend; "Send" can only record `DRAFT` / `QUEUED` / `SCHEDULED`. |

`DESIGN.md` section 8: `bulk-email` W (workspace), `communications-dashboard` D (dashboard). There is no mock for
the thread page; a record (R) archetype with a message timeline is the natural fit.

---

## 8. Design-system usage

Neither wired page uses the shared primitives in `frontend/src/components/ui/` (`Page`, `StatCard` / `StatGrid`,
`SectionCard`, `StatusTag`, `FilterBar`, `KeyValueGrid`, `ActivityList`, `DonutChart`, `QueryState`). Both use raw
antd `Card`, `Statistic`, `Table`, `Tag`, `Descriptions`, `Typography` with inline `style` objects. The placeholder
page is the only one on the design system (through `PendingScreen`). Target: rebuild the inbox as a D-archetype
page (`StatGrid` of four `StatCard`s, `FilterBar` with Channel / Client / Entity / Date / Status, `DonutChart` for
status, `SectionCard`s for recent lists) and the thread page as an R-archetype record with an `ActivityList`
timeline.

---

## 9. Accessibility and responsive notes

- Thread row navigation is a `<button type="button">` styled as text — keyboard reachable, but without a visible
  focus ring beyond the browser default.
- Timestamps are raw ISO strings; no `<time>` element, no locale formatting (`frontend/src/utils/format.ts` exists).
- Fixed `maxWidth` 1450 / 1350 with antd `Table` and no horizontal-overflow handling; eight-column tables will
  overflow on narrow screens (`docs/audits/pr058-frontend-ux-accessibility.md`: `LOADING_STATE`, `ERROR_STATE`,
  `RAW_IDENTIFIER` and `RESPONSIVE` on the inbox page; `ERROR_STATE` and `RESPONSIVE` on the thread page).
- `body_html` is not rendered today; when it is, sanitise before `dangerouslySetInnerHTML`.

---

## 10. Gaps against target

1. Bulk Email page and its client functions (`listRecipientDirectory`, `listCampaigns`, `createCampaign` — names
   proposed) are missing.
2. Dashboard aggregates, charts and the four prompt cards are missing; a summary endpoint is needed first.
3. No compose / reply / close / add-recipient UI; no mutation functions in the client.
4. Filters beyond `q` are not exposed although the API accepts them.
5. No loading / error / empty handling through `QueryState`; no tenant-keyed caching.
6. Entity and owner shown by UUID / free text; no link to `#entities/<id>`.
7. Message bodies, recipients and error details are not shown on the thread page.
8. No frontend tests for this module (`frontend/src/App.test.tsx` does not reference it; no Playwright spec).
