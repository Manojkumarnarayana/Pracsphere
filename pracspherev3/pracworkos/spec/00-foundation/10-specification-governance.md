# Specification Governance

## Purpose

The `spec/` directory defines what PracWorkOS must do.

The `docs/` directory explains how implemented PracWorkOS behavior works and how people use or operate it.

## Precedence

When conflicts are found, use this review order:

1. approved current specification,
2. approved architecture decision,
3. current implementation,
4. approved mockscreen,
5. current documentation,
6. historical notes.

Conflicts must be documented rather than silently resolved.

## Specification Status

Each specification should use one of:

- Draft
- Review
- Approved
- Implementing
- Implemented
- Deprecated
- Superseded

## Required Feature Specification Sections

Where applicable:

1. Purpose
2. Scope
3. Actors
4. Preconditions
5. Entities
6. Required fields
7. Optional fields
8. States
9. State transitions
10. Business rules
11. Permissions
12. Validation
13. User flows
14. UI requirements
15. Cross-module relationships
16. Events
17. Notifications
18. Automation hooks
19. Search/indexing
20. Audit requirements
21. Reporting requirements
22. API considerations
23. Data considerations
24. Error and edge cases
25. Acceptance criteria
26. Open questions

## Change Rule

A meaningful business-rule change requires:

- specification update,
- implementation update,
- tests,
- documentation update where user/developer behavior changes.
