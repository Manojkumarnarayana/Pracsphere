# Shell screens (mocks 01-08)

Mocks: `01. Home`, `02. Mywork`, `03. Inbox`, `04. Calender`, `05. Today`, `06. Starred`, `07. Notifications`, `08. All Workspaces`.
Frontend: `frontend/web/src/global-productivity/*` (all share `shell.css`, `shellUi.tsx`, `shellApi.ts`); All Workspaces stays in `frontend/web/src/domains/work/workspaces.tsx`.
Backend: new read-model package `backend/app/modules/shell_screens` (no tables, no migration) mounted at `/api/v1/shell/*`, plus extensions in `global_productivity`.

## Endpoints

| Route | Used by | Notes |
|---|---|---|
| `GET /shell/home?day&tz_offset` | Home | KPI counts, work overview (week/month/quarter), work by workspace, my tasks today, recent activity, upcoming deadlines, workload, today schedule |
| `GET /shell/my-work` | My Work | kind tabs + counts, search, sort, group, pagination, schedule, priority focus; approvals awaiting me are included |
| `GET /shell/today` | Today | stats, top priorities, agenda, waiting, approvals due, reminders, next item |
| `GET /shell/calendar?start_at&end_at&day` | Calendar | office tasks/jobs/tickets due, office meetings, personal events + reminders |
| `GET /shell/starred` | Starred | enriched stars (type, workspace, priority, due), counts, recent |
| `GET /shell/notifications` | Notifications | category / workspace / priority / status / time filters, per-category unread counts |
| `GET /global/inbox` (+`q,channel,needs_triage,unassigned,sort`), `GET /global/inbox/counts`, `POST /global/inbox/{id}/convert` | Inbox | convert creates a real Office task/job/ticket through `OfficeCoreService` |

Visibility is decided per workspace with `office_core.integrations.permitted_workspaces` (same helper as the Global Productivity providers). Personal events/reminders are only the caller's own.

## Fixes made on the way

* `POST /global/starred` returned 500 (`A transaction is already begun`): reference resolution ran before `session.begin()`.
* Office assignment now writes a `<kind>.assigned` notification (`global_productivity/producers.py`, hooked in `office_core.service` create/update) - nothing produced notifications before.
* Workspace/section tab strips use `components/OverflowTabs.tsx` (single row + "More" menu).

## Known gaps (not implemented)

* Inbox: "Related To" field, team assignment ("Assign to Team" picks a person), "Mark as Read" (there is no read state; the button is Mark as Done). Attachments, comments, suggestion, sender, assignee and grid view are now built - see "Global data extras" below.
* Calendar: settings gear. Participants, reminder offset, labels and in-place create/edit are now built (below).
* Notifications: only assignments are produced; mentions/comments/approvals/reminders/system need producers in their owning modules.
* Starred: hashtag chips and Quick Add are now built (below).
* All Workspaces: no aggregated Projects / Service Tickets cards in the grid.
* Banners are an inline-SVG illustration, not photos; Focus Time only counts events titled "focus".

## Visual fidelity pass (2026-10-22)

Compared each screen with its PNG (`mockscreens/01..07`) at 1536x1024 against the demo stack and reworked the page bodies. No API, mutation, permission or route changed; no backend change.

* Shared primitives (`global-productivity/shellUi.tsx`, `shell.css`): KPI tiles now render the domain kit `KpiCard` (lucide icon in a tinted square, label, value, arrow/flame subtext); `KindIcon`, quick-action tiles (`QuickTile`), panel icons, empty/loading states and pagination use lucide icons instead of text characters; page header has the quote with divider and a date card with a calendar icon; the banner is an inline-SVG mountain sunset; the "Work by Workspace" / "Starred by Type" donuts are SVG rings.
* Home: mock grid - "Today" schedule rail (with prev/next day, fetched for that day) beside the KPI row and the two charts; three list panels; My Workload / Quick Create (4x2) / banner in the bottom row. Work Overview has a y-axis and gridlines. Long titles wrap to two lines instead of hard truncation.
* My Work: tabbed table card with search icon, overdue warning icon, nowrap due dates, ellipsis actions, chevron pager; dot-style schedule; Priority Focus and Quick Actions (3x2 tiles) with icons.
* Inbox: underline tab bar with search; capture split into channel card + workspace/type/date card; channel icons (mail, WhatsApp, form, note, manual); tag chips with remove icons; Quick Actions with coloured icons.
* Calendar: three-column layout at 1536px (was stacked below 1560px); week grid with day headers, start-end time + workspace in events, at most two overlapping columns per cluster plus a "+N" chip that opens the day view; event details with lucide rows and Join / Edit / Mark Done / Open Related buttons; the first upcoming event is preselected.
* Today: KPI with progress bar; Top Priorities adds Owner / Project; timeline shows the next 8 items; agenda shows 9 plus "+N more today"; What to do next card; reminders with radio markers; 5 quick-action tiles. The banner was dropped (the mock has none).
* Starred / Notifications: icon KPI row, table card, hint box; category tabs and notification rows with lucide category icons; "Mark all as read" sits in the first day header.
* Header org label (`components/shell/orgLabel.ts`): the demo user only belongs to a personal (INDIVIDUAL) organization named after him, so the header repeated his name. A personal org named after the user now shows "Personal account"; a team org shows its name as before. The mock's "Prac Solutions" needs a seeded team organization.

Still not shown (no data or model): Inbox attachments, sender metadata, assignee, comments, AI suggestion and grid view; Calendar participants, reminder offset and labels; Starred hashtags; Recent Activity actor names (the shell API has no updated-by user); seeded work exists only in the Office workspace, so "Work by Workspace" shows one segment.

Final screenshots: `final_*.png` in the session scratchpad (`fidelity/global/`).

## Global data extras (2026-10-22)

Implementation status: built and wired end to end (migration `global_extras_0001`, single Alembic head; backend `modules/global_productivity` + `modules/shell_screens`; web `src/global-productivity`; demo data `backend/scripts/seed_demo_global_extras.py`). Tests: `tests/test_global_extras.py` (unit) and `tests/test_global_extras_db.py` (needs `PRACWORKOS_TEST_DATABASE_URL`, a throwaway database).

Data model (all new tables are organization-scoped with `tenant_isolation` RLS via `migration_helpers.screen_table`):

* `global_inbox_items` gains `sender_name`, `sender_email`, `sender_channel`, `assignee_user_id` and `suggestion_dismissed_at` (sender backfilled from the old `metadata_json.from` text).
* `global_inbox_comments`, `global_inbox_attachments` (file bytes live in Files & Documents; the row keeps `document_id` + the document workspace, same upload-then-reference pattern as Service Catalog request files).
* `global_calendar_labels` (per user), `global_calendar_event_prefs` (per user and entry: `reminder_minutes`, `label_ids`, `reminder_sent_for`), `global_calendar_participants` (personal-event participants; meeting participants stay in `office_meeting_attendees`, which already supports members and external e-mails).
* `global_starred_records.tags` (JSONB list).
* Permissions `global.inbox|calendar|starred.read|manage`, granted to `organization_admin` and `organization_member` (owners have all). Every write authorizes in its own transaction and records a security audit event.

Endpoints (all under `/api/v1`):

* `GET /global/people`; `GET|POST /global/inbox/{id}/comments`, `DELETE .../comments/{comment_id}` (author only); `GET|POST /global/inbox/{id}/attachments` (`{document_id, workspace_id}` after a Files & Documents upload), `DELETE .../attachments/{attachment_id}`.
* `GET /global/inbox` and the create / update responses now carry `sender_*`, `assignee_user_id`, `assignee_name`, `attachment_count`, `comment_count`, `suggestion`, `is_owner`; `PATCH /global/inbox/{id}` accepts `assignee_user_id` (must be an active organization member), `sender_*`, `suggestion_dismissed`. An assigned item also appears in the assignee's inbox.
* `GET /global/calendar/labels`, `POST /global/calendar/labels`, `DELETE /global/calendar/labels/{id}`; `GET /global/calendar/entries/{record_type}/{record_id}`, `PUT .../prefs`, `POST .../participants`, `DELETE .../participants/{participant_id}` (record types: office meeting, personal event, office task / job / ticket; participants only on meetings and personal events, managed by the organizer / owner or `office.meeting.manage`).
* `/shell/calendar` events carry `labels`, `reminder_minutes`, `participant_count`, `organizer_name`, `related_to`; `/shell/starred` items carry `tags`, the response has `tags` counts and accepts `?tag=`; `GET /shell/starred/candidates?q=` feeds Quick Add.
* `PATCH /global/starred/{star_id}/tags`.
* `/shell/home` `recent_activity` now has `actor_user_id`, `actor_name`, `is_me` and `phrase` ("updated a ticket", "moved a job to In Progress"), built from `office_activity_events`, `task_activity` and `jobs_activity`; bursts of more than 5 timeline rows with one timestamp (bulk imports / seeding) are skipped; with no timeline rows it falls back to the old actor-less list.

Behaviour:

* AI suggestion: there is no LLM provider in the backend, so `suggestions.py` is a deterministic keyword rule set (category -> ticket / job / todo, workspace type, priority, one-line summary, template name). The UI labels it "AI Suggestion" as the mock does; its tooltip says it is rule-based and lists the matched words. Accepting converts through the existing convert endpoint (Office) or moves the item to the suggested workspace.
* Calendar reminders: the `global.calendar_reminders` work-automation handler (60 s) delivers an in-app notification (`reminder.calendar`) through `work_automation.delivery.deliver` once per start time. The demo stack runs with `PRACWORKOS_AUTOMATION_INPROCESS=false`, so there it fires only when `scripts/work_automation_worker.py` runs.
* Calendar create / edit happens in a modal on the page (meetings in an Office workspace, personal events in a Personal workspace; empty week-grid slots and the "+" button open it); Edit on tasks / jobs / tickets still opens the owning module.
* Inbox list/grid toggle is remembered per browser (localStorage).

## Consolidation pass (2026-10-25)

Implementation status: built. Clean-up after the per-area visual fidelity passes: shell fixes, kit upgrades, the shared building blocks the areas had copied promoted into `domains/kit`, two bugs, and one backend fix (active organization per session). Screenshots: session scratchpad `consolidate/` (`before/`, `final/`, `shell/`).

### Shell

* Page gutter: `SectionRoute` and `WorkspacePage` now wrap every module page in `.workspace-body` (`padding: 0 var(--page-gutter) 28px`, `--page-gutter` = 24px, 16px below 980px). The global pages (`.sh-page`) use the same variable. The per-area horizontal padding was removed (`.svc-page`, `.pj-page`, `.jb-page`, `.wk-page.tk-page`, `.wk-page.fx-page`, `.fx-rp`, `.of-screen`, `.bk-app`, `.pf-frame`, `.fin-page`, `.hh-screen`, `.lrn-screen`, `.lg-page`, `.as-page`, `.tv-page`, `.rp-page`, `.st-page`, `.aw-page`); legacy `.page-content` pages lose their 32px side padding inside the body. Measured on 25 pages at 1536px: header title and first body card both start 24px from the content edge (Family had 0 before), no horizontal page scroll.
* Tab strip: `OverflowTabs` reserves the active tab's own width when it replaces the last visible slot (`components/tabFit.ts` `fitTabCount`, unit tested), so a long active "More" tab ("Meetings & Business Travel") no longer pushes "More" past the viewport.
* Sidebar: fixed width (`min-width` / `max-width` = `--sidebar-width`, overflow hidden), `scrollbar-gutter: stable` on the scroll area, workspace links ellipsize and always carry the full name as a tooltip. "Audit Engagements FY 2025-26" used to run over the page title.
* Sign-in flash: the shell passes `workspacesLoading` through the outlet context; `WorkspacePage` shows a loading state instead of "Workspace unavailable" while the workspace list is still loading.
* Header subtitle: the last known organization label is kept per user (`orgLabel.ts` `rememberOrganizationLabel`, localStorage) and shown while `/identity/me` reloads; an organization switch shows the target name at once. The e-mail is no longer used as a fallback.
* Active organization after sign-in (backend `identity_access`): root cause - the active organization was only `users.primary_organization_id`, one value per user shared by every signed-in session. Any other browser, device or (here) parallel agent that switched organization moved every session of that user, and the next sign-in inherited whatever was switched last. `auth_sessions.active_organization_id` (PW-031) existed but local password sign-in never set it and request binding never read it. Now: sign-in records the user's last chosen organization on the session; `_bind_principal_tenant` uses the `X-Organization-ID` hint, then the session's organization (if still an active membership), then the primary organization; `POST /identity/me/active-organization` updates the calling session and the primary organization (the default for the next sign-in). Test: `tests/test_session_active_organization.py`.
* Assets tabs: the legacy Vehicles / Equipment / Valuables tabs are gone from `workspaces/navigation.ts` (those records live in the "Assets" register); the fallback list follows the mock 16.03 order and `domains/assets/index.ts` moves Rent & Income after Documents.

### Kit (`domains/kit`, backward compatible)

* `KpiCards layout="value-first"` (value above label, coloured trend line or delta under it, up to six columns; `KpiSpec.icon` also accepts a lucide component, `deltaKind` picks arrow / dot / plain). Labels and hint lines no longer wrap: they ellipsize with a title tooltip (both layouts).
* `ResourcePage`: no forced `scroll x: max-content` (tables fit the card, text cells wrap, columns titled date / amount / status / priority / count stay on one line, the table scrolls inside the card only when it cannot fit); row "..." menu by default (`actionsStyle="links"` keeps the old Edit / Delete links, `rowMenuItems` adds entries); "Showing a-b of n <itemNoun>" always shown; `titleInCard`; `?new=1` (or `?new=<createKey>`) opens the create drawer once, `createRef` exposes it imperatively.
* Promoted blocks: `QuickActions` (tile grid or row), `ActionsMenu` (with optional confirm), `DonutRing` / `DonutWithLegend` / `slicesFromCounts`, `ShareBars` + `sharesFromCounts` / `topShares`, `Bars`, `Trend` (line / area / column, optional right axis), `DateTile`, `Avatar` / `AvatarStack` / `PersonCell`, `IconTile`, `DetailPanel` / `DetailRows`, `StatusPill` (alias of `StatusTag`; `labels.ts` has a full status -> tone map), `glyphIcon` / `Glyph` / `resolveIcon` / `labelIcon` / `actionIcon` (`kit/icons.tsx`), `smartLabel` and acronym-preserving `humanizeEnum` (GST, TDS, ROC, KYC, SLA, CSAT, IT, ...), `toLocalIsoDate` / `parseLocalDate` / `daysFromToday` (`kit/dates.ts`), `initialsOf`, `colorForKey`, `TONE_HEX`, `CHART_PALETTE`. Unit tests: `tests/unit/kitConsolidation.test.ts`.

### Areas switched to the kit

* Value-first KPI tiles: `jobs/fx.tsx` `FxKpis` now renders the kit layout, so Jobs, Job Cards, Tasks, Reports, Settings, Legal, Assets, Learning and Travel use it; Health `HKpis` and the Travel checklist progress tile use the kit classes. Area CSS overrides were renamed (`.fx-kpi*` -> `.dk-kvf*`) and the duplicate rules removed from `jobs/fx.css`.
* Quick actions: `FxQuickActions` (and through it Tasks `TkQuickActions`, Travel) render the kit `QuickActions`.
* "..." menus: Travel `ActionsMenu`, Health / Family / Banking `MoreMenu`, Personal `PfMore` are thin adapters over the kit `ActionsMenu`; Projects table and Templates row menus moved into `rowMenuItems` (one menu instead of a kebab plus a second Edit menu).
* Glyph resolver: `work/workspaces/glyph.tsx` re-exports the kit `Glyph` / `glyphIcon`; Service Catalog imports them from the kit. Labels: Service Catalog `smartLabel` and Job Cards `keyLabel` are the kit `smartLabel`; Recurring `initialsOf` is the kit helper.

### Bugs

* Local dates: `office/common.tsx` `toIsoDate` used the UTC day (Timesheets "This Week" was off by one in IST before 05:30). It and every other date-only `toISOString().slice(0, 10)` (Health export name, Job comments / subtasks, Legal overview, Personal expenses default, Projects activity trend, Service ticket date filters, Recurring lifecycle, Tasks reports / time pages, legacy office timesheet create) now use `toLocalIsoDate`.
* Finance Insights "Savings Trend": "Savings Rate (%)" is drawn on a secondary right-hand % axis (`finance/charts.tsx`; series carry `axis: "right"`, backend `finance_screens.widgets.bar_section` passes it through, `dash_b` marks the series; test `test_savings_rate_is_plotted_on_a_secondary_axis`). Older responses are recognised by the "(%)" suffix.

### Duplicates left (area-specific variants, not swapped)

* KPI tiles with their own look: `projects/visuals.tsx` (`PjKpis`), `personal/pfx.tsx` (`KpiCards`), `banking/ui.tsx` (`BkKpis`), `family/famkit.tsx` (`FamKpis`), `finance` (`fin-kpi` in `screens.tsx` / `ui.tsx`), `service/components.tsx` (`Stat`), `service/catalog/shell.tsx` (`Kpi`), `health/hfx.tsx` (`HKpis`, health-specific trend icons).
* Quick actions: `personal/pfx.tsx` (`PfQuick`), `health/hfx.tsx` (`HQuickGrid`, `QuickTiles`), `work/recurring/vis.tsx` (`QuickGrid` / `QuickActions`, outline tiles), `global-productivity/shellUi.tsx` (`QuickTile`), `service/components.tsx` and `service/catalog/shell.tsx` (`QuickActions`), `banking/ui.tsx` (`QuickActionGrid`), `family/famkit.tsx` (`QuickGrid`), `learning/ui.tsx` (`QuickActionsPanel`).
* Donuts / charts: `global-productivity/shellUi.tsx` (`Donut`), `work/recurring/vis.tsx` (`DonutLegend`, `AreaTrend`, `LineChart`), `travel/ui.tsx` (`DonutCard`, `Bars`), `family/famkit.tsx` (`DonutRing`, `AreaTrend`), `legal/ui.tsx` (`DonutPanel`, `BarsPanel`), `office/panels.tsx` (`LineChart`, `VBars`), `jobs/cards/shared.tsx` (`ShareBars`, `StackBars`), `service/charts.tsx`, `finance/charts.tsx`, `projects/charts.tsx`, `learning/ui.tsx` (`ComboChart`, `Ring`).
* People / dates / panels: avatars in `travel/ui.tsx`, `office/panels.tsx` (`AvatarStack`), `projects/visuals.tsx` (`AvatarStack`), `assets/ui.tsx` (`Initials`, `PersonCell`), `legal/ui.tsx` (`Initials`), `family/famkit.tsx` (`MemberAvatar`), `shellUi.tsx` (`Avatar`); date tiles in `work/recurring/vis.tsx` (`DateBlock`, `BigDate`), `legal/ui.tsx` (`DateBlock`), `family/famkit.tsx` (`DateTile`), `learning/ui.tsx` (`DateBadge`); detail panels in `travel/ui.tsx` (`DetailPanel`), `finance/DetailPanel.tsx` (`RowDetailCard`), `assets/ui.tsx` (`KvRows`), `office/panels.tsx` (`PanelHead`); status pills in `banking/ui.tsx` (`StatusPill`), `legal/ui.tsx` (`LgPill`), `family/famkit.tsx` (`Pill`), `personal/pfx.tsx` (`PfPill`); label formatters `service/format.ts` (`titleCase`), `shellUi.tsx` (`titleCase`), `jobs/ui.tsx` (`label`); glyph map `service/icons.tsx`; `jobs/cards/shared.tsx` `fitTable` (fixed-width register tables).
* These differ in size, palette or anatomy from the kit versions, so swapping them changes how the screens look; move them one area at a time with a screenshot check.

### Still open

* Several area tables are wider than their column at 1536px and scroll inside the card (Office Jobs, Recurring, Approvals, Projects Active, Settings Workspaces list); the page itself no longer scrolls sideways.

## Round 3 (2026-10-26)

* Calendar, Today, Starred and Notifications are tabbed sections: `global-productivity/GlobalSection.tsx` routes `/<section>/<tab>` (the bare path = first tab, so old links work), draws the OverflowTabs strip under `PageHead`, and each section's tabs live in `global-productivity/<section>/tabs.tsx`.
* Backend: `/global/calendar-views`, `/global/today`, `/global/starred-center`, `/global/notification-center` (one router + service per section in `modules/global_productivity/*_center*.py`). Writes check `global.<section>.manage` inside the transaction and write audit events.
* Migrations: `global_r3_calendar_0001`, `global_r3_today_0001`, `global_r3_starred_0001`, `global_r3_notifications_0001`, merged by `global_r3_merge_0001`. New org-scoped RLS tables for workspace calendar prefs, today focus blocks / notes / follow-ups / reviews / settings, star archive / settings, notification states (snooze, archive) / rules / DND / preferences. New keys `global.today.*`, `global.notifications.*`.
* Demo data: area `global_round3` (`scripts/demo_seed_areas/global_round3*.py`).
* Saved but not enforced: notification rules, DND and channel preferences do not change notification generation yet; Today reminder/notification toggles are stored only.
* No data source (left out): focus time on Calendar, presence, delivery logs per channel, digest generation (mock 07.23 shows a digest screen; the tab is Notification History), SLA due times on notifications, approval statuses beyond pending.
