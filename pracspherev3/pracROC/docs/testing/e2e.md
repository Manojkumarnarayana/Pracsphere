# End-to-end testing

This document covers browser end-to-end (E2E) testing of PracROC with Playwright: the two specs that exist, what the empty Playwright configuration means for running them, how they are meant to be run, the critical journeys the suite must cover (mapped to the use cases in `docs/product/use-cases.md`), and the test data and tenant strategy. It is for engineers who add journeys and for release reviewers who need E2E evidence. No Playwright run was performed for this review.

---

## 1. Current implementation

### Files

| Path | Content |
| --- | --- |
| `frontend/e2e/pr053-shell-smoke.spec.ts` | 1 test |
| `frontend/e2e/pr053-critical-navigation.spec.ts` | 16 tests generated from a route list |
| `frontend/playwright.config.ts` | `import { defineConfig } from '@playwright/test'; export default defineConfig({});` |
| `frontend/package.json` | devDependency `@playwright/test` `^1.0.0`; script `"test:e2e": "playwright test"` |
| `frontend/vitest.config.ts` | Excludes `e2e/**` and `tests/e2e/**` from Vitest |
| `frontend/tests/e2e/` | Empty |

### What each spec does

**`pr053-shell-smoke.spec.ts`** — `test('application shell renders')` opens `page.goto('/')`, asserts `body` is visible, and asserts `body` does not contain the text `Uncaught ReferenceError`.

**`pr053-critical-navigation.spec.ts`** — inside `test.describe('PR-053 critical navigation smoke')`, one ``test(`loads ${route}`)`` per hash in this list: `#clients`, `#entities`, `#compliance`, `#billing`, `#reports`, `#automation`, `#integrations`, `#ai-extraction`, `#ai-form-checker`, `#ai-drafting`, `#ai-compliance`, `#rbac`, `#security`, `#observability`, `#production-readiness`, `#release-acceptance`. Each test calls ``page.goto(`/${route}`)``, asserts `body` is visible and does not contain `Application error`. All 16 hashes are keys of `staticRoutes` in `frontend/src/App.tsx`.

### What the specs actually prove

- **No login.** Neither spec signs in. `ProtectedRoute` (`frontend/src/routes/ProtectedRoute.tsx`) renders `LoginPage` whenever `accessToken` is empty, so every navigation test would render the login screen, not the module page named in the test title.
- **Weak failure signal.** The text `Application error` does not appear anywhere in `frontend/src`, and an uncaught exception is reported in the browser console, not in page text. A crashed React tree leaves an empty but visible `body`, which passes both assertions. The specs detect only gross failures such as the dev server not serving the page.
- **No backend dependency.** Because nothing authenticated is rendered, the specs do not exercise the API.

### What the empty config implies

With `defineConfig({})`, Playwright falls back to its defaults:

| Setting | Default | Consequence |
| --- | --- | --- |
| `testDir` | Directory of the config file (`frontend/`) | Specs are discovered by the default `testMatch` across `frontend/`, not only in `e2e/`; files such as `src/App.test.tsx` match the default pattern and would likely be collected too (not verified by a run) |
| `use.baseURL` | Not set | `page.goto('/')` and `page.goto('/#clients')` are relative URLs and cannot resolve without a `baseURL` |
| `webServer` | Not set | The dev server (`npm run dev`, port 5190 from `frontend/vite.config.ts`) must be started by hand |
| `projects` | Single default project | Chromium only; no Firefox, WebKit or mobile viewport |
| `retries`, `reporter`, `trace` | 0, `list`, off | No trace or HTML report as release evidence |

The PR-053 audit (`docs/audits/pr053-integration-e2e.md`) is a static check of backend module files and flows; it does not run these specs, and states that it "does not replace live browser testing".

### How they are meant to be run

Intended sequence once the config is completed (not executed in this review):

```bash
docker compose up -d                                  # postgres 5436, redis 6390, minio 9010/9011
cd backend && python -m alembic upgrade head
cd backend && python -m uvicorn app.main:app --port 8010   # frontend default API base is http://127.0.0.1:8010
cd frontend && npm run dev                            # http://localhost:5190
cd frontend && npx playwright install chromium
cd frontend && npm run test:e2e
```

The API base URL comes from `VITE_API_BASE_URL` with a fallback of `http://127.0.0.1:8010` (`frontend/src/api/client.ts`).

---

## 2. Target design

### Configuration

`frontend/playwright.config.ts` should set `testDir: './e2e'`, `use.baseURL: 'http://localhost:5190'`, `use.trace: 'retain-on-failure'`, a `webServer` entry for `npm run dev`, an HTML reporter whose output is kept as release evidence, and a `setup` project that signs in once per role and saves `storageState` files (`e2e/.auth/<role>.json`, git-ignored). Assertions should use specific headings and roles, and a `page.on('pageerror')` / console-error listener should fail the test.

### Critical journeys

Each journey signs in, selects an organisation (`#organisations`, `SelectOrganisationPage`) and drives the real UI against a seeded backend. "Wired" means the page calls a `frontend/src/api/<module>.ts` client through `useTenantQuery` or a mutation; "placeholder" would mean the page renders `PendingScreen`. Every page in the table below was wired at the time of this review (re-check with `grep -l PendingScreen` before relying on it).

| Journey | Use case | Hash routes and page status | Must prove |
| --- | --- | --- | --- |
| Sign in, switch organisation, sign out | Cross-cutting | `#organisations` (wired), `#logout` | Tokens cleared on logout; switching tenant shows only that tenant's data |
| Onboard client and entity | UC-01 | `#clients/new` `AddClientPage` (wired), `#entities/new` `AddEntityPage` (wired) | Records created in the active tenant only; validation messages shown |
| Annual filing cycle | UC-02 | `#annual-filings` `AnnualFilingDashboardPage` (wired), `#mca/forms` `FormLibraryPage` (wired), `#filings` `FilingRegisterPage` (wired) | Form instance validates against its form version; filing reaches the register |
| Director appointment (DIR-12) | UC-03 | `#directors/appointments` `AppointmentWorkflowPage` (wired), `#event-filings` `EventFilingDashboardPage` (wired) | Event filing workspace created from the appointment |
| Share allotment (PAS-3) | UC-04 | `#share-capital/pas-3` `Pas3WorkspacePage` (wired) | Allotment recorded and filing workspace linked |
| Auditor appointment (ADT-1) | UC-06 | `#professionals` `ProfessionalsPage` (wired) | Appointment recorded with dates |
| Charge creation (CHG-1) | UC-07 | `#registers/chg-7` `Chg7RegisterPage` (wired, a configuration of the shared `RegisterView` over statutory register entries) | Charge entry recorded in the CHG-7 register; a CHG-1 filing step is blocked because no charge model or charge API exists (`backend/app/api/v1/charges.py` is an unregistered placeholder) |
| LLP annual compliance | UC-08 | `#llp-compliance/annual-filing` `LlpAnnualFilingPage` (wired) | Form 8 / Form 11 workspace tracked per LLP and financial year in the active tenant |
| DSC expiry tracking | UC-09 | `#dsc/register` `DscRegisterPage` (wired), `#dsc/usage-history` `DscUsageHistoryPage` (wired) | Expiring certificates are flagged; usage history lists only the active tenant's certificates |
| Board meeting to MGT-14 | UC-10 | `#meetings/board` `BoardMeetingsPage` (wired, through the shared `MeetingRegister` component), `#resolutions` `ResolutionsPage` (wired) | Meeting and resolution recorded and linked |
| Client document request | UC-11 | `#document-requests` `DocumentRequestsPage` (wired) | Request created and tracked (staff side; no client portal) |
| AI extraction with human review | UC-12 | `#ai-extraction` `AiExtractionDashboardPage` (wired) | Extracted value is not applied until a reviewer accepts it; reviewer recorded |
| Filing evidence is write-once | UC-02 | `#filings`, `#filings/resubmissions` `ResubmissionWorkspacePage` (wired) | A recorded SRN cannot be changed in the UI; resubmission adds a new reference |
| Role restrictions | Cross-cutting | `#users-access` `UsersAccessPage` (wired), `#rbac` `RbacDashboardPage` (wired) | A `member` cannot perform admin-only mutations; the API's 403 is shown as a message |

### Test data and tenant strategy

- **Isolated database.** E2E runs against a dedicated PostgreSQL database migrated with `alembic upgrade head`, never against a shared or production database.
- **Seeding.** `backend/scripts/create_admin.py` (`--email --name --password`, creates a superuser) and `backend/scripts/create_tenant.py` (`--user-email --name --slug`, adds that user as `owner`) and `backend/scripts/seed_permissions.py` exist. `backend/scripts/seed.py` is a placeholder and `seed-data/*` folders hold only `.gitkeep`. Target: an idempotent `e2e` seed that creates the fixture set below through the API or these scripts.
- **Two tenants, distinct names.** `E2E Firm A` and `E2E Firm B`, each with an owner, an admin and a member, one client, one company and one LLP entity, and a current financial year. Every journey that lists data asserts that a known tenant-B record is absent while signed in to tenant A.
- **Unique per run.** Records created by a test carry a run id suffix so parallel workers and reruns do not collide; tests never depend on records created by another test.
- **Form and rule data.** Journeys that prepare a form need a seeded form version with fields, attachment rules and signatory rules (see [form-regression.md](form-regression.md)); the seed must not assume the empty `form-definitions/**/definition.json` files.
- **No external providers.** MCA, AI and email integrations are not implemented; E2E must not call real providers when they are.
- **Evidence.** The HTML report, traces of failures and the seed log are attached to the PR-053 / PR-060 acceptance evidence.

---

## 3. Gaps

1. `playwright.config.ts` is empty: no `testDir`, `baseURL`, `webServer`, projects or reporter.
2. The 17 existing tests never sign in, so they render `LoginPage` and do not reach any module page.
3. Assertions (`Application error`, `Uncaught ReferenceError` in body text) cannot detect a crashed page.
4. No journey, tenant-isolation, role or evidence-immutability scenario exists in the browser.
5. No E2E seed data and no CI job (`.github/workflows/*.yml` are placeholders).
6. UC-07 (charge creation) cannot be automated end to end: the CHG-7 register page is wired, but there is no charge model, charge API or CHG-1 workspace.

---

## Related

- [strategy.md](strategy.md), [frontend.md](frontend.md), [backend.md](backend.md)
- [Use cases](../product/use-cases.md)
- [PR-053 integration and E2E hardening](../../specs/PR-053-integration-e2e-hardening/README.md)
- [PR-058 frontend UX and accessibility](../../specs/PR-058-frontend-ux-accessibility/README.md)
- [PR-060 final release gate](../../specs/PR-060-final-release-gate/README.md)
- [PR-003 tenancy](../../specs/PR-003-tenancy/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
