# SPEC-033 — As-Built Implementation Baseline

Status: Review (awaiting owner review of the deviation decisions in file 21)
Date: 2026-10-08

## Purpose

Record what the software does after the 2026-10-08 mockscreen wiring programme, so that SPEC-001 to SPEC-032 can be compared with the implementation. This batch adds no new product requirements.

## Canonical Files

- `spec/27-as-built-implementation/01-as-built-overview.md`
- `spec/27-as-built-implementation/02-platform-architecture.md`
- `spec/27-as-built-implementation/03-navigation-and-sections.md`
- `spec/27-as-built-implementation/04-projects.md`
- `spec/27-as-built-implementation/05-service-tickets.md`
- `spec/27-as-built-implementation/06-jobs.md`
- `spec/27-as-built-implementation/07-work-tasks-recurring-approvals.md`
- `spec/27-as-built-implementation/08-office-tabs.md`
- `spec/27-as-built-implementation/09-reports.md`
- `spec/27-as-built-implementation/10-settings.md`
- `spec/27-as-built-implementation/11-shell-and-global-productivity.md`
- `spec/27-as-built-implementation/12-personal.md`
- `spec/27-as-built-implementation/13-health-medical.md`
- `spec/27-as-built-implementation/14-family.md`
- `spec/27-as-built-implementation/15-finance.md`
- `spec/27-as-built-implementation/16-banking.md`
- `spec/27-as-built-implementation/17-legal-compliance.md`
- `spec/27-as-built-implementation/18-assets-property.md`
- `spec/27-as-built-implementation/19-learning.md`
- `spec/27-as-built-implementation/20-travel.md`
- `spec/27-as-built-implementation/21-deviations-and-open-gaps.md`

## Amended Control Files

- `spec/00-foundation/11-spec-status-index.md`
- `spec/00-foundation/13-specification-closure-status.md`

## Sources

- `docs/mockscreen-wiring-foundation.md`
- `docs/mockscreen-wiring/COVERAGE.md`
- `docs/mockscreen-wiring/*.md` domain audits
- backend packages `backend/app/modules/*_screens/`, `backend/app/shared/crud/`
- migrations `backend/migrations/versions/20261008_*.py`, `20261009_banking_enrich.py`
- frontend `frontend/web/src/domains/`

## Compatibility

Earlier specifications remain the product target. Differences are listed in `21-deviations-and-open-gaps.md` for owner decision; none is accepted automatically.
