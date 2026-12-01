# PracSupport design screens

## PracWorkOS job card (gap1 P1-05, 2026-11-04)

- Agent request workspace (`/support/requests/:number`), right column under Engineering: "PracWorkOS job" card. Each linked job
  shows its reference, title, status (`StatusTag`), "Checklist n / total done", "as of" time, Open in PracWorkOS and
  Remove link (incidents.update, with confirmation). A job id field + Link job (validated as a uuid) for agents with
  incidents.update when PracWorkOS is configured. Empty state "No PracWorkOS job is linked to this request."; when
  PracWorkOS is not configured or does not answer the card says so in orange (`text-pr-orange-fg`) and keeps the last known
  status. Tokens only, no raw colours.

Screenshots of the main screens (`01-*.png` to `23-*.png` in this folder; `qa-2026-11-01/` holds a QA round).
Every screen follows `../../../pracappsdesign/DESIGN.md` (AppShell, `--pr-*` tokens, `StatusTag`, checklist pattern).

## Not available yet (gap1 P2-11, 2026-11-04)

- Shown in the normal shell when a hidden module is opened directly: page header with the module name, an empty state
  ("Not available yet", clock icon, one sentence why) and a "Go to dashboard" button.
  Component `frontend/src/components/NotAvailableYetPage.tsx`; screenshot
  `docs/gap-implementation-1/P2-11/uat/screenshots/03-not-available-yet.png` (repo root).
- Which screens are hidden: `frontend/src/config/moduleClassification.json` (later and drop tiers). Sidebars, the
  Operations and Delivery tab bars and the dashboard cards leave them out. Build with `VITE_PRACSUPPORT_LATER_MODULES=on`
  to show them.
- Change detail: the Approve button is disabled for the change's preparer, with the tooltip "You prepared this change,
  so someone else must approve it (maker-checker)".

## Top bar (2026-11-12)

Follows pracappsdesign DESIGN.md §4.3 (top-bar rules of 2026-11-12): top-bar actions 10px apart; the user menu shows the name in 13.5px / 600 over the role.

## Account menu (2026-11-20, pracappsdesign v1.17)

`/account/settings` Account settings (staff): the design system's `AccountSettings`. The Account menu: name, e-mail, persona tag,
My profile (`/profile`), Account settings, Sign out in red. No dark mode yet (one theme provider for the whole app is still to wire,
and a few raw Tailwind colours remain).
