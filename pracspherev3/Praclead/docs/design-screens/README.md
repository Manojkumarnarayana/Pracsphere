# PracLead design screens

The full route list is `frontend/src/app/router.tsx` (one workspace page per backend module). This file records screens
added or changed since gap1, built to `../../../pracappsdesign/DESIGN.md` (tokens, `SectionCard`, `StatusTag`; on the shared AppShell since
2026-11-16). `qa-2026-11-01/` holds QA screenshots.

| Screen | Route | Change | Batch |
| --- | --- | --- | --- |
| Deal detail (`features/sales/pipeline/OpportunityDetailPage.tsx`) | `/sales/opportunities/:id` | New **PracHub engagement** card (`EngagementHandoffPanel.tsx`) in the main column above Activities: status tag (Engagement drafted green, Waiting to send blue, Needs party orange, Failed red, Not sent slate), engagement reference linking to the PracHub engagement, the failure or needs-party reason in red/orange text, last attempt and count, and a secondary **Send again** button (**Send to PracHub** before the first send) on won deals for `sales.manage`. Reloads when the deal status changes. | gap1 P1-02 |

## Top bar (2026-11-12)

Follows pracappsdesign DESIGN.md §4.3 (top-bar rules of 2026-11-12): the user block shows initials, then the name in 13.5px / 600 over the role (not the e-mail), 10px apart; the sign-out button has a label.

## Zoho CRM parity screens (2026-11-13)

Data tables on these screens use `components/ui/GridTable.tsx` (S.No, sort arrows, click-the-title filters, "Showing n
of m · Reset filters", Excel), the plain-HTML form of DESIGN.md section 6 "Every data table".

| Screen | Route | What it shows |
| --- | --- | --- |
| Dashboard (`features/dashboard/HomePanels.tsx`) | `/` | Four panels above the existing dashboard: My open tasks (overdue due date in red, Overdue tag), My meetings, Today's leads, My deals closing this month (with total). Each has "View all". |
| Meetings (`features/crm/meetings/MeetingsPage.tsx`) | `/crm/meetings` | Calendar / List toggle, My / All meetings, month navigation with Today. Calendar: Monday-first month grid, today circled in primary, meeting chips blue (scheduled), green (held), slate struck-through (cancelled); + on a day adds a meeting at 10:00. List: Title, From, To, Related to, Location, Host, Status, Held / Cancel. Form (`ScheduleForm.tsx`): title, related record (picker), from, to, all day, location or link, reminder, participants, status, agenda. |
| Calls (`features/crm/calls/CallsPage.tsx`) | `/crm/calls` | Stat row (calls, outbound done, inbound done, missed, scheduled overdue, talk time), My / All calls, month navigation; grid with Subject, Call type, Call time, Duration, Purpose, Result, Related to, Owner, Status (Overdue red, Missed red, Scheduled blue, Completed green), Mark done. "Schedule a call" (secondary) and "Log a call" (primary). |
| Documents (`features/crm/documents/DocumentsPage.tsx`) | `/crm/documents` | Folder rail with counts; grid with Title, File, Folder, Attached to, Size, Uploaded by, Uploaded on and view / download / edit / delete icon buttons. Upload dialog: several files, title, folder (with suggestions), attach to a record, description. |
| Record pages | lead, contact, organisation, deal | New **Documents (n)** section (`DocumentsPanel.tsx`) under Tasks: file list with folder, size, date, uploader; view / download / delete; Upload attaches to the record. |
| Visits (`features/crm/visits/VisitsPage.tsx`) | `/crm/visits` | Stat row (visitors, seen in the last 7 days, linked, page views); grid with Visitor, Lead / contact, Most recent visit, First visit, Visits, Page views, Time spent, Source, Campaign, Landing page, Device. Visitor dialog: summary, link / unlink to a lead or contact, each visit with its pages. Tracking code dialog: snippet with Copy and the hidden form field. |
| Reports (`features/reports/ReportsPage.tsx`, `ReportViewPage.tsx`) | `/reports`, `/reports/:key` | Folder rail + search + report cards; a report has Period (this month, last month, last 30 days, this quarter, this financial year, custom), From, To, Owner, the "dates are by" note, the grid and a totals line. |

## Suite AppShell and grouped menu (2026-11-16)

The hand-built sidebar (55 flat links, most with the same megaphone icon) is replaced by the suite AppShell
(`components/shell`, verbatim from `pracappsdesign/src/shell`; `styles/shell.css`): navy sidebar that collapses to icons,
pracROC top bar with Ctrl + K palette, app grid (`GET /api/v1/launcher`), help and account menu. The menu
(`components/layout/AppLayout.tsx`, one `NAV` table) has sections and groups that open one at a time:

| Section | Entries (groups in italics hold the pages) |
| --- | --- |
| (top) | Dashboard |
| CRM | *Leads* (All leads, My leads, Lead assignment, Duplicates), Organisations, Contacts, *Activities* (Recent activities, My tasks, Meetings, Calls, Website visits, Documents) |
| Sales | Sales pipeline, *Sales team* (Forecast, Performance, Lead intelligence, Deal coaching, Deal desk, Territories, Commissions), *After the sale* (Post-sale ops, Customer success, Retention) |
| Marketing | *Marketing* (Campaigns, Lead sources, Attribution, Analytics, Spend metrics, Orchestration, Delivery, Delivery ops, Revenue feedback), *Revenue ops* (the 14 revenue intelligence, control and audit screens) |
| Setup | Reports, *Integrations* (Website API, API security, Integration engine, Webhooks, REST API, Meta Lead Ads, Google Ads, LinkedIn), *Administration* (Users, Roles) |

Each entry carries the same permission as its route; a group with no page the person can open is hidden. Deal pages
(`/sales/opportunities/:id`) light up Sales pipeline.

Also: an unknown address shows a 404 inside the shell, and a screen that crashes shows "This screen could not be shown"
with Reload (was React Router's raw "Unexpected Application Error" page). Leads, Organisations and Contacts lists are
now `GridTable` grids (S.No, sort, header filters, Excel) with Owner, Email, Mobile, GSTIN and Created columns. Sales
Pipeline: the pipeline picker shows only when there is more than one pipeline, and an empty database explains that the
default pipeline is created on the next deploy (was a blank unlabelled select and an empty board).

## Account menu screens (2026-11-20, pracappsdesign v1.17)

`/account` My profile and `/account/settings` Account settings (password, signed-in devices, Sign out everywhere) are the
design system's `AccountProfile` / `AccountSettings`. The Account menu shows the full name, e-mail and role tag, My profile,
Account settings, then Sign out in red. **No dark mode yet**: the pages still use raw Tailwind colour classes (about 130), so the
Theme item is not offered until they move to the `--pr-*` tokens.
