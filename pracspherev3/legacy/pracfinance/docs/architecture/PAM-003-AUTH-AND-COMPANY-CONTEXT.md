# PAM-003 Authentication and company context

Status: **Done** 2026-10-10 · Part 03 · Requirements: PAM-TEN-02, PAM-TEN-03, PAM-TEN-04 (scope part), PAM-TEN-05, PAM-OVW-03, PAM-SEC-01, PAM-SEC-02, PAM-AUD-05, PAM-UIX-07 · Decisions applied: D2, D11

## Backend
| Piece | What it does |
|---|---|
| `core/authorization_enforcement.py` (shared, additive) | `automate` added to `MODULE_PERMISSIONS` (`automate.view` / `automate.manage`); `ACTION_OVERRIDES` for the unambiguous action segments (`post`, `approve`, `sync`, `reconcile`, `rules`, `settings`, `mate`); an empty `AUTOMATE_RESOURCES` registry that the entity-scope resolver reads (each batch that adds a path-ID resource registers its model, and the route-guard test fails on a path-ID route that is not registered); `AUTHENTICATED_ONLY_PATHS` holding the single exemption `GET /api/v1/automate/companies` |
| `api/finance_home.py` (shared, one line) | `"automate": "automate.view"` in `module_permissions`, so the Finance Home card appears only for `automate.view` holders |
| `modules/automate/errors.py` | `AutomateError` base with stable codes (`context_required`, `entity_not_found`, `actor_scope_mismatch`, `permission_denied`, `authentication_required`, `validation_failed`) mapped to the platform envelope; handler registered in `main.py` |
| `modules/automate/financial_year.py` | pure `fiscal_year_for(date)`, `parse_fiscal_year`, `require_company_context` (missing company or year raises `ContextRequiredError` naming what is missing) |
| `modules/automate/scope.py` | dependencies `CompanyScope` (year optional) and `FinancialScope` (year mandatory). They re-check, inside the request, that the company exists (404), matches the organisation header, belongs to the caller's organisation, and that the caller holds the route's permission in that company, so the services never run on the middleware's word alone |
| `modules/automate/service.py`, `api/automate.py` | `GET /automate/companies` (only the caller's organisation, only companies where the caller holds `automate.view`; 403 when none) and `GET /automate/context` (user, company, financial years from the books or the derived current year, the 13 permission flags) |
| `migrations/095_pam_permissions.sql` | seeds the 13 `automate.*` codes plus `accounting.reverse`, `tax.approve`, `audit.view` (none existed in the database); `ON CONFLICT (code) DO UPDATE`; grants nothing to any role |
| `spec/05` section 3 | catalogue row added |

## Frontend
Sign-in form (React Hook Form + Zod), session provider (TanStack Query) resolving organisations, companies, context and the selected financial year, a context bar in the header (organisation when more than one, company, financial year, user, sign out), and a gate that shows sign-in, loading, no-access or error states. Selections persist in `localStorage` under the suite keys; every data query will key on `scopeKey` so a change of company or year refetches. An unknown subject returns to the form with the server's reason, as in billing.

## Finding fixed on the way: `check_route_permissions.py` was vacuous
With the installed FastAPI (0.142), `app.routes` holds `_IncludedRouter` objects without a `path`, so the repository gate `scripts/check_route_permissions.py` iterated nothing and always printed "passed". The PAM-001 and PAM-002 regression runs therefore passed it without checking anything. The script now enumerates `app.openapi()["paths"]` (549 paths, 20 modules) and fails if it finds no `/api/v1` route; with the real list it still passes (no unmapped module). The same trap would have made the first draft of `TT-PAM-003-01` vacuous: it caught itself because the static half asserts the route list is non-empty. Recorded in the GAP-SEC-04 row of spec/11.

## Decided autonomously, review in the morning
1. **Company picker exemption.** The middleware allows an entity-scoped user through only when they send an entity header, and a user cannot know their entity ids without a list. `GET /automate/companies` therefore authenticates but is not permission-checked by the middleware; the handler returns only companies where the caller holds `automate.view` and answers 403 otherwise. It is the only exemption, it is GET-only, and a test pins the set.
2. **Unknown or foreign company status codes.** A company id that does not exist is `404 entity_not_found`. A company of another organisation is refused by the platform middleware (`403 actor_scope_mismatch`, or `401 invalid_actor` when the organisation header names the other tenant), which is the existing platform behaviour; the "other tenant's resource is 404" rule (PAM-TEN-04) applies to path-ID resources and is first testable in PAM-006/007 (`TT-PAM-007-01`).
3. **Financial year header.** `X-Financial-Year` (also `financial_year` in the query) carries labels such as `2026-27`; the year is derived from the date range 1 April to 31 March and is not required to exist as an accounting `financial_years` row, because documents can arrive before the books for a year are opened. The selector lists the company's books' years, or the derived current year when there are none.
4. The error envelope's `request_id` is not always equal to the `X-Request-Id` response header (two middlewares each generate one). That is existing platform behaviour; the test asserts the id is present only.
5. Entity-scoped users whose role is assigned to one company can use the app by choosing that company; users who exist in two organisations and send no organisation header remain ambiguous (existing `resolve_user_by_subject` behaviour).

## Tests
UT-PAM-003-01 (backend and frontend), UT-PAM-003-02 (route to permission mapping), UT-PAM-003-11 (session and sign-in), TT-PAM-003-01 (route guard, six checks), TT-PAM-003-02 (tenant isolation), TT-PAM-003-11 (denied is audited), TT-PAM-003-12 (scope conflicts), TT-PAM-003-13 (Finance Home), TT-PAM-003-14..16 (migration, context, derived year), FT-PAM-003-01, FT-PAM-003-02. The tenant factory `backend/tests/pam/fixtures/tenants.py` and the e2e seed `fixtures/e2e_seed.py` are born here.
