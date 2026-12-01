# Design screens

All screens use the pracappsdesign `AppShell` (navy sidebar, top bar), `PageHeader`, `SectionCard`, `KeyValueGrid`, `StatusTag`,
antd tables and the checklist pattern (`check-row`, green when done, "n / total done", lock reasons). Rules:
`pracappsdesign/DESIGN.md`. Every statutory value and due date carries an orange Unverified tag with the citation, and due dates
show their source. `frontend/src/pages/Sebi.tsx` holds every screen. Screenshots of UAT Pass A:
`docs/gap-implementation-1/P3-05/uat/screenshots/`.

| Route | Screen | Pattern |
|---|---|---|
| `/` | Overview: unverified banner with the versions note; entities, composition gaps, windows closed, insiders, open grievances, pending disclosures, pending RPTs, overdue; due in 60 days; open work | dashboard |
| `/entities` | Register of regulated entities (segment, exchanges, scrip code, rank, compliance officer); New entity (party picker, kind, segment, exchanges, figures, links) | list |
| `/entities/:id` | Workspace with tabs Profile, Calendar, Board and committees, Insiders, SDD, Trading window, RPTs, Grievances, Disclosures, Work. Insiders and SDD are hidden from viewers; the SDD has no edit or delete control and shows the hash, verification and (manager) export and access log | workspace |
| `/deadlines` | All dates, 1 to 730 days, with source and Unverified tag | list |
| `/rpts` | RPT register across entities: value, materiality, status | list |
| `/grievances` | Investor grievances across entities: SCORES reference, ATR due, status; masked for viewers | list |
| `/disclosures` | PIT and SAST disclosures across entities: due date, closed-window flag, status | list |
| `/work`, `/work/:id` | Every checklist | list, workspace |
| `/rules` | Cited local table of rules and parameters | list |
| `/admin/audit-log` | Audit log (admin) | list |

## Account menu screens (2026-11-20, pracappsdesign v1.17)

| Route | Screen | Kind | Who | Notes |
|---|---|---|---|---|
| `/account` | My profile | settings | viewer | Account menu > My profile: name, e-mail, access, two-step sign-in, from PracAuth (read-only). The design system's `AccountProfile` |
| `/account/settings` | Account settings | settings | viewer | Account menu > Account settings: change password, Theme (Light / Dark / System), signed-in devices, Sign out everywhere. The design system's `AccountSettings` |

Account menu: full name (never the e-mail's local part), e-mail and access tag at the top; My profile, Account settings, Theme, then Sign out in red under a divider. Dark mode is on (`ThemeModeProvider` in `main.tsx`).
