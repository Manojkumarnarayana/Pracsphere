# Design screens - PracTalent

Rules: [pracappsdesign/DESIGN.md](../../../pracappsdesign/DESIGN.md). The app uses the PracSphere navy sidebar shell
(`AppShell`, wired in `frontend/src/components/AppLayout.tsx`) and only `--pr-*` tokens, the antd theme and
`StatusTag` for colours. Never edit the copied design files; change `pracappsdesign/` and run `sync.py`.

| Route | Page | Archetype | Level | Notes |
|---|---|---|---|---|
| `/login` | Login | sign-in hand-off | public | redirects to PracAuth hosted sign-in |
| `/` | Home | dashboard | viewer | stat cards, follow-ups (overdue red), by status / qualification, recent |
| `/candidates` | Talent Pool | list | viewer | `DataTable` with search (resume text too), Add from resume, Add candidate, Import JSON |
| `/candidates/new` | Add candidate / Add from resume | record form | member | draft from the resume, duplicate warning, `FormJson` |
| `/candidates/:id` | Candidate | record | viewer | status / follow-up / rating bar, profile, skills, education, experience, files, openings, contact log |
| `/candidates/:id/edit` | Edit candidate | record form | member | |
| `/openings` | Openings | list | viewer | `DataTable`, New opening (manager) |
| `/openings/:id` | Opening | record + checklist workspace | viewer | what we need, shortlist checklists (any order), ranked matches |

Screenshots from visual QA go in dated subfolders here: `2026-11-20/` (home, talent-pool, add-from-resume, candidate, opening-shortlist).

## Account menu screens (2026-11-20, pracappsdesign v1.17)

| Route | Screen | Kind | Who | Notes |
|---|---|---|---|---|
| `/account` | My profile | settings | viewer | Account menu > My profile: name, e-mail, access, two-step sign-in, from PracAuth (read-only). The design system's `AccountProfile` |
| `/account/settings` | Account settings | settings | viewer | Account menu > Account settings: change password, Theme (Light / Dark / System), signed-in devices, Sign out everywhere. The design system's `AccountSettings` |

Account menu: full name (never the e-mail's local part), e-mail and access tag at the top; My profile, Account settings, Theme, then Sign out in red under a divider. Dark mode is on (`ThemeModeProvider` in `main.tsx`).
