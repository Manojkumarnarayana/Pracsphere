# SPEC-032 — Architecture Decision Closure & Technology Baseline

Status: Approved
Date: 2026-09-27

## Purpose

Close all architectural questions that remained open after SPEC-031 and freeze the first-production-release technology baseline.

## Canonical Files

- `spec/26-architecture-decision-closure/01-architecture-decision-closure-overview.md`
- `spec/26-architecture-decision-closure/02-technology-baseline.md`
- `spec/26-architecture-decision-closure/03-mobile-files-search-notification-policies.md`
- `spec/26-architecture-decision-closure/04-acceptance-criteria.md`

## Amended Control Files

- `spec/00-foundation/11-spec-status-index.md`
- `spec/00-foundation/12-open-questions.md`
- `spec/00-foundation/13-specification-closure-status.md`

## Decisions Closed

- authentication implementation baseline,
- SSO release position,
- MFA baseline,
- mobile administrative scope,
- offline position,
- object storage,
- upload limits and unsafe file handling,
- background worker,
- scheduler,
- automation script policy,
- email/push/SMS channels,
- PostgreSQL-first search and escalation criteria,
- production deployment topology.

## Compatibility

This amendment preserves:
- FastAPI + Python backend,
- PostgreSQL,
- Redis,
- React/Vite web,
- React Native/Expo mobile,
- OpenAPI contracts,
- SPEC-031 organization tenancy and RBAC.

## Result

Foundation architectural open-question count: **0**.

The specification baseline is considered decision-complete. Implementation completion remains tracked separately.
