# Learning mockscreen wiring (17.00 - 17.25)

Domain slug: `learning` - backend package `learning_screens`, frontend `frontend/web/src/domains/learning/`,
migration `learning_0001` (`backend/migrations/versions/20261008_learning_screens.py`, down_revision `20260927_0030`).

## 1. Audit: mocks vs what existed

Existing before this work: legacy `learning_workspace` module (courses, learning-paths, skills, books-reading,
certifications, assessments, notes-resources, study-sessions, overview) and a single quick-create list page
(`modules/learning/LearningPage.tsx`) behind 9 tabs (overview, courses, paths, skills, reading, certifications,
assessments, resources, calendar). The legacy API has no update/delete/paging/stats and lacks most mock columns
(category, duration, next lesson, tags, ...), and 17 of the 26 mock screens had no page at all.

| Mock | Module key | Status before | Now |
|---|---|---|---|
| 17.00 Overview | `overview` (override) | counts only | KPI row, continue learning, progress by category, schedule, goals, activity, recommendations, quick actions (all from `/hub/overview`) |
| 17.01 My Courses | `courses` (override) | quick-create list | full table (provider, category, progress, duration, status, last activity, next lesson, completion), filters, KPIs, status donut, time trend |
| 17.02 Learning Paths | `paths` (override) | quick-create list | table + detail with prerequisites and milestone checklist |
| 17.03 Skills | `skills` (override) | quick-create list | proficiency/level/practice/evidence columns, distributions |
| 17.04 Certifications | `certifications` (override) | quick-create list | issuing body, exam date, certificate, expiry/renewal, credential/verify link |
| 17.05 Notes | `notes` (new) | missing | typed notes (course/topic/summary/snippet), tags, linked lesson, code preview |
| 17.06 Bookmarks | `bookmarks` (new) | missing | typed bookmarks, open-and-track |
| 17.07 Exams & Quizzes | `assessments` (override) | quick-create list | attempts, best score, pass mark, weak areas, upcoming |
| 17.08 Study Planner | `planner` (new) | missing | weekly plan, today's sessions with completion checkbox, upcoming, goals |
| 17.09 Learning Calendar | `calendar` (override) | placeholder | month grid fed by plan items + exams + assignment due dates + cert exam dates + goal targets, type filters |
| 17.10 Topics | `topics` (new) | missing | subject/topic tree with roll-up progress, children table |
| 17.11 Flashcards | `flashcards` (new) | missing | decks, cards, spaced-repetition review (Leitner) |
| 17.12 Practice & Labs | `labs` (new) | missing | labs/assignments/exercises, submissions, requirements |
| 17.13 Projects | `projects` (new) | missing | learning/portfolio projects, tech stack, milestones |
| 17.14 Assignments | `assignments` (new) | missing | due dates, submission, marks, feedback |
| 17.15 Reading List | `reading` (override) | quick-create list | type/priority/progress |
| 17.16 Videos & Media | `media` (new) | missing | playlists sidebar, watch progress |
| 17.17 Learning Goals | `goals` (new) | missing | goals with milestone checklist |
| 17.18 Study Time | `study-time` (new) | missing | log time; today/week/month, streak, trend, by course/type, insights, goals vs time |
| 17.19 Progress & Analytics | `analytics` (new) | missing | completion, streaks, skill growth, monthly trend, assessment performance |
| 17.20 Certificates & Evidence | `evidence` (new) | missing | evidence items with verification status and links |
| 17.21 Mentors & Instructors | `mentors` (new) | missing | mentors list + sessions/feedback tab |
| 17.22 Resources | `resources` (override) | quick-create list | typed library with open-and-count, frequently used |
| 17.23 Recommendations | `recommendations` (new) | missing | card grid, rule-based generate, add-to-learning, save, dismiss |
| 17.24 Activity History | `activity` (new) | missing | filterable log with type counts |
| 17.25 Settings | `settings` (new) | missing | categories CRUD + reminders / study prefs / privacy / notifications / integrations |

Legacy tables and endpoints are left untouched (still used by search, relationships, events). The new screens use
their own `learning_*` hub tables so the legacy API contract does not change. The legacy tab page
`modules/learning/LearningPage.tsx` is no longer reached for the overridden keys.

## 2. Implemented

* 26/26 screens. Every page reads and writes through real endpoints (react-query) with persisted, tenant-isolated tables.
* Backend package `app/modules/learning_screens/`:
  `models.py`, `schemas.py`, `resources.py` (CRUD configs) - generated from one spec but committed as plain code;
  `custom.py` (dashboards/analytics/calendar/milestones/flashcards/recommendations/settings), `analytics.py` (pure helpers),
  `hooks.py`, `settings_defaults.py`, `router.py`.
* Migration `learning_0001`: 27 tables (workspace scope via `screen_table`, RLS) + 27 resource permission sets (`learning.<resource>.read|create|update|delete|manage`).

## 3. Endpoints (prefix `/api/v1/learning/workspaces/{workspace_id}/hub`)

CRUD via the shared kit (list/create/stats/get/patch/delete/restore) for: `enrollments`, `tracks`, `skills`,
`certifications`, `notes`, `bookmarks`, `exams`, `plan-items`, `study-logs`, `topics`, `decks`, `labs`, `projects`,
`assignments`, `reading-list`, `media`, `goals`, `evidence`, `mentors`, `mentor-sessions`, `library`,
`recommendations`, `activity`, `categories`.

Bespoke: `GET overview`, `GET analytics`, `GET study-time/summary?days=`, `GET calendar?start=&end=`,
`GET|POST milestones`, `PATCH|DELETE milestones/{id}` (recount of parent path/project/goal),
`GET|POST decks/{deck_id}/cards`, `DELETE flashcards/{id}`, `POST flashcards/{id}/review`,
`POST recommendations/generate`, `POST recommendations/{id}/accept`, `GET|PUT settings`.

Permissions: reads `learning.<resource>.read`, writes `.manage`. Resource keys: enrollment, track, skill_record,
cert_record, note, bookmark, exam, plan_item, study_log, topic, deck, flashcard, lab, project, assignment,
reading_item, media, goal, milestone, evidence, mentor, mentor_session, library_item, recommendation, activity,
category, setting. Default grants: workspace/organization admins everything, members read (migration helper default).
Workspace type guard: `LEARNING`.

## 4. Skipped / partial (and why)

* Study Time sub-tabs (By Course / By Skill / Focus Sessions / Pomodoro / Productivity / Reports): the overview content
  (by course, by type, by topic data, insights) is implemented; separate sub-tab views and a live pomodoro timer are not.
* Mentors sub-tabs Availability / Messages / Notes: not built (no messaging backend). Mentors, sessions, feedback and
  linked-course counts are.
* Activity History "Activity Calendar" mini-calendar and "Recent Milestones": not built; the log, filters, counts and
  distribution are. Activity rows are logged manually or by recommendation acceptance (other screens do not auto-log).
* Settings > Integrations: only a persisted "linked / not linked" preference. No OAuth or sync with YouTube/Coursera/etc.
* Course thumbnails/logos, certificate PDF upload and file attachments: links only (URL fields); no file storage wiring.
* Study planner is week view only (no Day/Month toggle; the calendar covers month view).
* Counters that the mocks show as stored numbers (course `related_courses`, `notes_count`, `evidence_count`,
  deck metrics except flashcards, topic counts) are editable fields, not auto-derived from other tables. Deck metrics
  and parent milestone counts ARE recomputed server side.
* No cycle protection on topic re-parenting server side (the UI hides self/descendants).
* "Overdue" assignment/goal status is stored, not auto-flipped by date.

## 5. Tests

`backend/tests/test_learning_screens.py` (42 tests): route table (24 CRUD resources + bespoke routes), no collision with
the legacy learning router, permission keys vs migration, schema validation (null handling, enums, ranges), 422 contract
through `build_test_client`, streak/month/deck/Leitner/recommendation/settings pure rules, mapper configuration and
migration/model table parity. Result: `42 passed`; with foundation + legacy `test_pw021_learning_travel` 59 passed.
No `@requires_database` tests (no disposable PostgreSQL available); the bespoke SQL was compile-checked against the
PostgreSQL dialect only.

Frontend: `tsc -b` reports no errors under `src/domains/learning` (total error count is the pre-existing set plus other
domains' work).

## 6. Integrator requests

* `alembic merge heads` (this domain adds head `learning_0001`).
* Tab layout: the mock groups tabs after "Exams & Quizzes" under a "More" menu. The registration sets `order` so the
  first 8 tabs match the mock; grouping the remaining 18 tabs in a "More" dropdown needs a change in
  `WorkspacePage.tsx` / `workspaces/navigation.ts` (shared files, not edited).
* Legacy keys `overview, courses, paths, skills, certifications, assessments, reading, resources, calendar` are overridden;
  `modules/learning/LearningPage.tsx` can be removed once the integrator confirms.
* Optional follow-up: CrudService has no after-write hook; the study-log/exam/lab changes do not auto-write activity rows.

## 7. Visual fidelity pass (2026-10-22)

The 26 Learning screens were compared with `mockscreens/17.*.png` and reworked page by page. Frontend only; no
backend, API or migration changes.

Implementation status: built (frontend `frontend/web/src/domains/learning/**`).

* **Shared template.** `ListScreen.tsx` now lays out every list screen like the mocks: KPI tiles with lucide icons and
  delta lines (`jobs/fx.tsx` `FxKpis`), a table card (title, search, filters, "Sort by" select, checkbox column, "..."
  row menu with Edit / Delete / the screen's quick action, "Showing x to y of z" pagination), a bottom row of panels
  (distribution donut, trend, recent activity, quick actions) and a pinned right-hand detail panel for the selected row
  (first row by default). Screens whose mock has no row panel open the detail in a drawer (`detailMode="drawer"`) and
  use the right column for insight panels. Tables no longer use `scroll x: max-content`; text wraps to fit.
* **New building blocks** in `ui.tsx`: `RowIcon` / `TitleCell` (icon picked from the record's text), `Pill`, `SideCard`,
  `InfoRows`, `BigProgress`, `MiniStats`, `CheckList`, `DateBadge`, `Ring`, `Columns`, `ComboChart`, `MeterRow`,
  `RecentActivityPanel` (activity log, optional type), `MonthlyTrend` (records per month from a date column) and
  `useAllRows` (up to 200 rows for averages that `/stats` does not return). `common.tsx` `Status` / `TypeTag` / `Tags`
  now render soft pills and chips; `MilestonesPanel` renders the numbered checklist from the mocks.
* **Bespoke pages** rebuilt to the mock layout: Overview (3-column dashboard, recommendation cards, banner), Study Planner
  (week time-grid), Learning Calendar (month grid, mini month, filters), Topics (tree / table / detail), Study Time,
  Progress & Analytics, Recommendations (cards + insights), Mentors (Mentors / Sessions tabs) and Settings (all six
  sections on one page with one Save button; the `settings` tab is now an override so the legacy placeholder no longer
  shows).
* **Data honesty.** Every number is derived from hub data. Mock elements without data are left out: course and
  provider logos and video thumbnails (icon tiles instead), ratings/reviews where the record has none, "from last
  month" deltas that the API does not compute (only `/overview`, `/analytics` and `/study-time/summary` deltas are
  shown), the Accuracy/Proficiency/Score month-over-month trends, mentor messaging and integration sign-in.
* **Seed data gaps** (screens render their empty states): topics, flashcard decks, labs, learning projects,
  assignments, media, evidence and library resources have no demo rows.
