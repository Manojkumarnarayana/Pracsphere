# Specification Status Index

Last reviewed: 2026-10-08 (as-built baseline).

Status values follow `10-specification-governance.md`: Draft, Review, Approved, Implementing, Implemented, Deprecated, Superseded. This index tracks the *specification*; code progress per batch is tracked in `docs/implementation/00-implementation-status.md`.

| Area | Batch | Specification status | Note |
|---|---:|---|---|
| Product Foundation | SPEC-001 | Approved | closure baseline; amended by SPEC-031 and SPEC-032 |
| Application Shell & Navigation | SPEC-002 | Approved | closure baseline |
| Core Data Model | SPEC-003 | Approved | amended by SPEC-031 |
| Identity & Access | SPEC-004 | Approved | amended by SPEC-031 and SPEC-032 |
| Global Productivity | SPEC-005 | Approved | |
| Office Core | SPEC-006 | Approved | |
| Office Operations | SPEC-007 | Approved | |
| Office Library | SPEC-008 | Approved | |
| Office Advanced | SPEC-009 | Approved | |
| Personal Core | SPEC-010 | Approved | |
| Personal Planning | SPEC-011 | Approved | |
| Personal Extended | SPEC-012 | Approved | |
| Personal Library & History | SPEC-013 | Approved | |
| Health & Medical | SPEC-014 | Approved | |
| Finance | SPEC-015 | Approved | |
| Banking | SPEC-016 | Approved | |
| Legal & Compliance | SPEC-017 | Approved | |
| Family | SPEC-018 | Approved | |
| Assets & Property | SPEC-019 | Approved | |
| Learning & Travel | SPEC-020 | Approved | |
| Cross-Module Linking | SPEC-021 | Approved | |
| Search & Command | SPEC-022 | Approved | amended by SPEC-032 |
| Notifications & Automation | SPEC-023 | Approved | amended by SPEC-032 |
| Reporting & Analytics | SPEC-024 | Approved | |
| API Contracts | SPEC-025 | Approved | amended by SPEC-031 |
| Database Architecture | SPEC-026 | Approved | amended by SPEC-031 and SPEC-032 |
| Files & Documents Platform | SPEC-027 | Approved | amended by SPEC-032 |
| Security & Audit | SPEC-028 | Approved | amended by SPEC-031 and SPEC-032 |
| Non-Functional Requirements | SPEC-029 | Approved | amended by SPEC-032 |
| Final Acceptance & Release | SPEC-030 | Approved | amended by SPEC-031 and SPEC-032 |
| Enterprise Multi-Tenancy & RBAC | SPEC-031 | Approved | created and approved 2026-09-26 |
| Architecture Decision Closure & Technology Baseline | SPEC-032 | Approved | created and approved 2026-09-27; closes remaining foundation architecture questions |
| As-Built Implementation Baseline | SPEC-033 | Review | created 2026-10-08; documents the software after the mockscreen wiring programme; records deviations from earlier areas, adds no new requirements |

## Notes

- *Approved* means the area is accepted as the design baseline. It does not mean the code is complete.
- SPEC-031 makes organization-level tenancy and RBAC normative.
- SPEC-032 closes the remaining foundation architectural decisions and freezes the first-production-release technology baseline.
- SPEC-033 describes the implementation as built (`spec/27-as-built-implementation/`). It does not change the normative status of SPEC-001 to SPEC-032; deviations are listed for owner decision in its file 21.
- Implementation completeness remains tracked separately from specification completeness.
