# As-Built Implementation Baseline Overview

Status: As-built (SPEC-033, 2026-10-08)

## Purpose

SPEC-001 to SPEC-032 describe the intended product. On 2026-10-08 the mockscreen wiring programme (`docs/mockscreen-wiring-foundation.md`, `docs/mockscreen-wiring/COVERAGE.md`) implemented roughly 375 mock screens end to end: backend API, persisted models, Alembic migrations and React pages. This area records what the software now does, so that specifications and software can be compared without reading code.

## How To Read This Area

- Each file documents behaviour that exists in code on the date above. Behaviour that is not implemented appears only under "Known gaps".
- Where the software differs from an earlier specification, the difference is listed under "Deviations from earlier specs" in the domain file and consolidated in `21-deviations-and-open-gaps.md`.
- Earlier specification files stay normative as the product target unless a deviation is explicitly accepted. This area does not rewrite them.
- Code paths are the source of truth. When a file here disagrees with code, the code wins and the file is a defect to correct.

## Contents

| File | Subject |
|---|---|
| `02-platform-architecture.md` | scope model, CRUD kit, domain auto-registration, migrations, permissions |
| `03-navigation-and-sections.md` | sidebar, top-level sections, workspace tabs, route shapes |
| `04-projects.md` | Projects section |
| `05-service-tickets.md` | Service section |
| `06-jobs.md` | Jobs section |
| `07-work-tasks-recurring-approvals.md` | Tasks, Recurring, Approvals |
| `08-office-tabs.md` | Office workspace tabs |
| `09-reports.md` | Reports section |
| `10-settings.md` | Settings section |
| `11-shell-and-global-productivity.md` | Home, My Work, Inbox, Calendar, Today, Starred, Notifications, All Workspaces |
| `12-personal.md` to `20-travel.md` | Personal, Health, Family, Finance, Banking, Legal, Assets, Learning, Travel |
| `21-deviations-and-open-gaps.md` | consolidated deviations and gaps |

## Coverage Summary

Source: `docs/mockscreen-wiring/COVERAGE.md`, generated 2026-10-08.

| Status | Meaning | Count |
|---|---|---|
| done | implemented per domain audit; domain tests and type-check pass | 327 |
| partial | legacy or quick-create page kept, not restyled to the mock, or sub-features skipped | 27 |
| missing | not built | 0 |
| n/a | shell or helper screen not assigned to a domain agent | 21 |
| total | entries in `mockscreens/` | 375 |

The n/a shell screens are covered separately in `11-shell-and-global-productivity.md`.

## Relationship To Other Specifications

| Area | Relationship |
|---|---|
| SPEC-031 Enterprise Tenancy & RBAC | implemented in part: organization-scoped tables, `X-Organization-ID`, RLS on all new tables, organization permission scopes |
| SPEC-025 API Contracts | new endpoints follow the CRUD kit shape in `02-platform-architecture.md`, which is narrower than the SPEC-025 envelope in places |
| SPEC-026 Database Architecture | new tables use the shared mixin columns and the migration helper |
| SPEC-032 Technology Baseline | unchanged: FastAPI, PostgreSQL, React/Vite |
