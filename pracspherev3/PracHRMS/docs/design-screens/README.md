# PracHRMS screens

Every screen uses the PracSphere design system (`../../../pracappsdesign/DESIGN.md`): navy sidebar (`AppLayout`, `.pr-sider`),
`PageContainer`, `PageHeader`, `SectionCard`, `StatCard`, the suite `StatusTag` (through `lib.tsx`'s `StatusTag` for HRMS
statuses), `--pr-*` tokens only, the shared `Loader` for loading / empty / error / 403 states. Routes are in
`frontend/src/App.tsx`; one file per page under `frontend/src/pages/`. Navigation items show according to the in-app role
(`useRoles`). Screenshots of the 2026-11-01 QA pass are in `qa-2026-11-01/`; the gap1 P2-06 UAT screenshots are in
`docs/gap-implementation-1/P2-06/uat/screenshots/` at the repo root.

| Screen | Route | Who sees it | What it shows |
|---|---|---|---|
| Home | `/` | everyone | Personal dashboard (punch, leave, notifications) or the HR dashboard (RPT-01) |
| Approvals | `/approvals` | everyone | Leave, regularisation, claims and bank changes waiting for the caller (never their own) |
| Employees | `/employees` | everyone (directory) | List, filters, add employee, import |
| Employee 360 | `/employees/:id` | self, team, HR, payroll (sections by role) | Job history, personal, **Statutory (masked; "Reveal" audited, gap1 P2-06)**, bank, family, salary, invite, exit |
| Org chart | `/org-chart` | everyone | Reporting hierarchy |
| Attendance | `/attendance` | everyone | Punch, daily summary, regularisation, month lock (payroll / HR) |
| Leave | `/leave` | everyone | Apply, balances, my requests, team requests, calendar |
| **Timesheets** (gap1 P2-06) | `/timesheets` | employees (own), managers (team), HR and payroll (everyone) | Week grid: approved and submitted hours from PracWorkOS per day beside attendance, leave and holidays (`StatusTag`), reconciliation flags (hours on leave / holiday / weekly off, absent with hours, present without hours); "Payroll inputs" tab (HR, payroll): month totals per employee. Banner when PracWorkOS is not connected. Read only; hours never change pay |
| **Training** (gap1 P2-06) | `/training` | everyone; HR tabs for HR | My training (Mark complete: date, hours, evidence kind and reference; the evidence rule is shown as the step's lock reason), Assignments (HR: Verify / Reject with note; maker-checker text in the dialog), Assign (employees, department or designation, due date), Courses (HR: code, title, kind incl. CPE, CPE hours, mandatory), CPE hours per FY |
| **Performance** (gap1 P2-06) | `/performance` | everyone; HR tabs for HR | My reviews, Reviews to do, All reviews (HR), Cycles (HR: open a cycle, close), Ratings history. A review opens in a drawer as a 4-step checklist (goals, self review, manager review, HR sign-off): done steps green with a tick, "n / 4 done", any order; each locked step shows its reason (employee cannot write their own manager review; sign-off needs the manager review and someone other than the employee and the manager reviewer) |
| **Capacity** (gap1 P2-06) | `/capacity` | managers (team), HR, payroll | People x weeks: budgeted load from PracWorkOS against available hours after weekly offs, holidays and approved leave; grouped by team (department) or skill (designation); `StatusTag` OK / High / Over / No capacity; banner when PracWorkOS is not connected |
| Payslips | `/payslips`, `/payslips/:id` | employee (own), payroll | Printable payslips |
| Income tax | `/tax` | employees, HR, payroll | Regime, declarations and proofs, projection, openings |
| Expense claims | `/claims` | everyone | Claims with policy flags and partial approval |
| Grievances | `/grievances` | everyone | Encrypted grievances, anonymous raising, POSH routing |
| Visitors | `/visitors` | everyone (gate keeper acts) | Appointments, walk-ins, badges, blocklist |
| Payroll | `/payroll`, `/payroll/runs/:id` | payroll admin | Payroll run as a checklist (calculate, approve, lock, record payment) |
| Rate tables | `/rate-tables` | payroll admin | Statutory rates with four-eyes verification |
| Masters | `/setup` | HR, payroll | Departments, designations, branches, work locations (with **establishment**), **Establishments** (gap1 P2-06: PF, ESI, PT, LWF, Shops and Establishments registrations), cost centres, shifts, holidays, leave types and policies, pay groups, salary components, expense categories |
| Settings and roles | `/settings` | HR admin | In-app roles and settings |
| Audit log | `/audit` | HR admin | The firm's audit log (includes `employee.statutory_reveal` and `labour_feed.read`) |
| Kiosk | `/kiosk` | device token | Punch and visitor check-in (no user session) |
| Sign-in | `/login` | public | Hand-off to PracAuth hosted sign-in |

## Top bar (2026-11-12)

Follows pracappsdesign DESIGN.md §4.3 (top-bar rules of 2026-11-12): top-bar items 10px apart; the user block shows initials from the name, the name in 13.5px / 600 over the role (capitalised).

## Account menu screens (2026-11-20, pracappsdesign v1.17)

| Route | Screen | Kind | Who | Notes |
|---|---|---|---|---|
| `/account` | My profile | settings | viewer | Account menu > My profile: name, e-mail, access, two-step sign-in, from PracAuth (read-only). The design system's `AccountProfile` |
| `/account/settings` | Account settings | settings | viewer | Account menu > Account settings: change password, Theme (Light / Dark / System), signed-in devices, Sign out everywhere. The design system's `AccountSettings` |

Account menu: full name (never the e-mail's local part), e-mail and access tag at the top; My profile, Account settings, Theme, then Sign out in red under a divider. Dark mode is on (`ThemeModeProvider` in `main.tsx`).
