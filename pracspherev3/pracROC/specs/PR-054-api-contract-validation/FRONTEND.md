# PR-054-api-contract-validation — FRONTEND.md

## 1. Purpose

PR-054 adds no page, hash route, sidebar entry, store or API-client module. This document records the two frontend checks the batch's generator runs over the whole application, describes how the existing frontend consumes the API contract the batch audits (headers, token refresh, error bodies), notes the absence of OpenAPI-derived types, and lists the frontend gaps against the target contract. Look and feel are governed by the root `DESIGN.md`; nothing here changes it.

---

## 2. Routes and sidebar entries

- `frontend/src/App.tsx` (`staticRoutes`, `patternRoutes`, `resolvePage`) contains no entry for this batch. Searching the file for `contract`, `audit` or `openapi` returns nothing.
- `frontend/src/app/navigation.ts` has no entry for this batch; the nearest items are `Auditors & Professionals` (`#professionals`) and `Audit & Security` (`#security`), which belong to PR-011 and PR-048.
- No screen is wired or pending for PR-054; the `PendingScreen` primitive is not involved. Audit results are read from `docs/audits/pr054-api-contract-validation.md` in the repository, not in the application.

---

## 3. Frontend checks run by `scripts/P054.ps1`

| Check | Command / rule | Scope | Failure effect |
| --- | --- | --- | --- |
| Frontend TypeScript | `npx tsc --noEmit` with cwd `frontend/` | whole project (`tsconfig`) | `$verificationOk = $false`; generator exits 1 |
| Frontend corruption scan | PowerShell `Get-ChildItem frontend/src -Recurse -Include *.ts,*.tsx`; a line fails if it matches `^\s*/api/` (a bare API path at line start), `=\s*#` (a hash assigned where a route string was expected) or `https?:/(?!/)` (a URL with one slash) | every `.ts` / `.tsx` under `frontend/src` | throws `Corrupted frontend patterns detected.`; generator exits 1 |

These scans catch mechanical damage from earlier generator runs (truncated route strings, broken URLs), not contract mismatches. `backend/tests/test_frontend_route_hygiene.py` (PR-053) keeps a pytest version of the URL check for `App.tsx` only. Neither was executed in this review.

---

## 4. How the frontend consumes the audited contract (as built)

### 4.1 Shared axios client — `frontend/src/api/client.ts`

- `baseURL = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8010'`, `timeout: 15000`.
- Request interceptor adds `Authorization: Bearer <accessToken>` from `useAuthStore` and `X-Tenant-ID: <activeTenant.id>` from `useTenantStore` when present — the two headers the audit's tenant and authorization rules assume.
- Response interceptor: on 401 (except for URLs containing `/api/v1/auth/`, and only once per request via `_retried`) it calls `POST ${baseURL}/api/v1/auth/refresh` with `{ refresh_token }`, stores the new pair, and replays the request; a failed refresh clears tokens. One refresh is shared across concurrent 401s (`refreshInFlight`).
- Every module client in `frontend/src/api/<module>.ts` (53 modules; 55 `.ts` files including `client.ts` and `errors.ts`) imports this instance; the paths are hand-written strings, so a backend path change is not caught by `tsc`.

### 4.2 Error-body handling

The backend body is `{ detail, error: { code, message, request_id } }` (`backend/app/core/exceptions.py`). The frontend reads only `detail`:

| Helper | File | Behaviour |
| --- | --- | --- |
| `apiErrorMessage(error, fallback)`, `apiErrorStatus(error)` | `frontend/src/utils/apiError.ts` (re-exported by `frontend/src/pages/settings/components/settingsShared.tsx`; also imported by `frontend/src/pages/xbrl/components/xbrlShared.tsx`, `XbrlMappingPage.tsx`, `XbrlValidationPage.tsx`) | string `detail` → message; list `detail` → first `{loc, msg}` humanised (`field: msg`) |
| `errorDetail(error, fallback)` | `frontend/src/pages/directors/components/directorHelpers.ts` | string `detail` or fallback |
| inline reads of `caught.response?.data?.detail` | `frontend/src/pages/shell/UserProfilePage.tsx`, `frontend/src/pages/entities/McaDataComparisonPage.tsx`, `frontend/src/pages/filings/ResubmissionWorkspacePage.tsx`, `frontend/src/pages/mca/FormPreparationPage.tsx`, `frontend/src/pages/resolutions/MeetingMinutesPage.tsx` | same pattern, duplicated |
| `QueryState` | `frontend/src/components/ui/QueryState.tsx` | generic `Could not load <resource>.` alert with Retry for any query error; does not show `detail`, `error.code` or `request_id` |
| `ApiError` | `frontend/src/api/errors.ts` | `export class ApiError extends Error {}` — one line, never thrown or caught anywhere |

No file reads `error.code` or `error.request_id`; a support engineer cannot correlate a user-reported failure with the backend access log by request ID from the UI.

### 4.3 Generated types

`frontend/src/api/generated/` exists and is empty. Response and request types are declared by hand in each `frontend/src/api/<module>.ts`. The OpenAPI document the audit generates is not consumed by the frontend build.

---

## 5. State and caching

Unchanged by this batch: TanStack Query via `frontend/src/hooks/useTenantQuery.ts`, Zustand stores `authStore.ts` (tokens under `pracroc-auth` in `localStorage` or `sessionStorage`), `tenantStore.ts`, `uiStore.ts`.

---

## 6. Loading / empty / error states

Unchanged. The shared pattern is `QueryState` (skeleton while loading, retryable alert on error). Form submissions in the wired pages surface `detail` through antd `message` / `Alert` using the helpers in §4.2.

---

## 7. Permission-aware UI

None added; `frontend/src/app/permissions.ts` remains a placeholder. The backend's `AUTHORIZATION` findings therefore have no UI counterpart (buttons for admin-only mutations are shown to every member and fail with 403).

---

## 8. Mock screens and prompts

No folder under `specs/mockscreens/` and no prompt under `specs/mockscreens/prompts/` belongs to PR-054.

---

## 9. Design-system usage

Not applicable — no component is added. Any future "audit results" screen must use the `Page`, `SectionCard`, `StatusTag` and `QueryState` primitives in `frontend/src/components/ui/` and the tokens in `DESIGN.md`.

---

## 10. Accessibility and responsive notes

Not applicable to this batch; PR-058 audits the frontend for UX and accessibility.

---

## 11. Gaps against target

| # | Gap | Status |
| --- | --- | --- |
| 1 | Generate TypeScript types (and ideally path constants) from the OpenAPI document into `frontend/src/api/generated/` so that `tsc` fails when a response model or path changes | Planned |
| 2 | Implement `ApiError` in `frontend/src/api/errors.ts` to carry `status`, `code`, `message`, `requestId` and `detail`, and have `client.ts` reject with it | Planned |
| 3 | Replace the duplicated `detail` readers (§4.2: `utils/apiError.ts`, `directorHelpers.ts` and the inline page reads) with one helper on `ApiError` | Planned |
| 4 | Show `request_id` in error alerts (or a "copy diagnostics" action) so UI failures can be correlated with `X-Request-ID` in the backend log | Planned |
| 5 | A vitest test asserting the request interceptor sets both headers and that the 401 path refreshes once | Planned (`frontend/src/App.test.tsx` covers only the unauthenticated login render) |
| 6 | Run `npx tsc --noEmit` and the corruption scan in CI rather than only inside the generator (`.github/workflows/*.yml` are manual-trigger placeholders) | Planned |
