# Frontend (praclegal/frontend/web)

Vite 7 SPA with React Router 7 (`react-router-dom`), React 19, TypeScript, TanStack Query, Sonner toasts. Routes are file-based: `src/router.tsx` turns every `pages/**/page.tsx` into a route at the same URL (`[id]` -> `:id`, `[...slug]` -> `*`) and wraps it in the `pages/**/layout.tsx` layouts; pages are code-split. Routing helpers (`useRouter`, `usePathname`, `useSearchParams`, `useParams`, `Link`) come from `lib/router.tsx`; a page may `export const metadata = { title }` (typed `PageMetadata`) to set the tab title.

* **Shell:** `components/AppShell.tsx` (sidebar + `TopNavigation`). Every authenticated page wraps its content in `AppShell`; `pages/workspace/layout.tsx` applies `ProtectedRoute`, which uses `permissionRequirementForPath` in `lib/permissions.ts` and fails closed.
* **Network:** only `lib/api.ts` (`apiRequest`, `apiDownload`). Base URL from `VITE_API_BASE_URL` (build time, default `/api`).
* **Features:** `features/<name>/` with `components/`, `api.ts` or `service.ts`, `types.ts`. Prefer the new pattern (`features/support`, `features/jobs`): a thin `api.ts` over the server, TanStack Query for state, no local copy of business data.
* **Routes:** `pages/workspace/<group>/<page>/page.tsx`. Unmatched `/workspace/[...slug]` paths render the "not connected" state; a nav item without a dedicated page is therefore *disconnected* (see FEATURE-MATRIX.md).
* **Styles:** shell tokens in `pages/globals.css` (`--surface`, `--line`, `--primary`…); feature CSS files imported in `src/styles.ts`. Help/Support use `pages/help-support.css`.
* **Allowed browser storage:** UI preferences (theme, sidebar state, help checklist ticks). Do not store business records; the audit lists the `repository.ts` files that still do.

## Adding a feature

1. Add the API in the backend with tests (BACKEND.md rules).
2. Add `features/<name>/api.ts` and a page component; handle loading, empty, error, forbidden and not-found states.
3. Add the route, wrap in `AppShell`, add a rule to `permissionRequirementForPath`.
4. Add the nav entry only when the page works. Update FEATURE-MATRIX.md.
5. Tests: logic as real unit tests (Node 24 imports `.ts` directly, see `tests/help-support.test.mjs`); behaviour against the API via backend tests. Source-text assertions alone are not evidence.

## Help Centre

Content is plain data in `features/help/content.ts`, versioned by `HELP_CONTENT_VERSION`. Search (`features/help/search.ts`) is a local weighted token match: no external service. A guide must describe only behaviour that exists; unfinished parts go under `limits`. Changing a guide means bumping the version and adding a release note (a test enforces the note exists).
