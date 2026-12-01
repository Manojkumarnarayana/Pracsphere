# Implementation Handoff Guide

## Rule

Every implementation batch should start by identifying:

- relevant SPEC files,
- relevant DOC files,
- dependencies,
- data-model impact,
- API impact,
- migration impact,
- security impact,
- test plan,
- acceptance evidence.

## Definition of Done

A batch is not complete until:

- code is implemented,
- tests pass,
- migrations are included where needed,
- OpenAPI/client is updated where needed,
- docs are updated,
- acceptance criteria are evidenced.

## No Silent Divergence

If implementation must differ from specification:

1. identify reason,
2. update/record decision,
3. revise affected spec,
4. implement,
5. test revised requirement.
