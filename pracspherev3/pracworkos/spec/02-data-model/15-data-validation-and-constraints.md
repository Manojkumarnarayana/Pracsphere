# Data Validation & Constraints

## Validation Layers

Validation may exist in:

1. UI/form layer
2. API schema layer
3. domain/service layer
4. database constraints

## Rule

The frontend improves usability.

The backend and database protect correctness.

## Database Constraints

Use database constraints for invariants such as:

- non-null required fields,
- foreign keys,
- uniqueness,
- valid value ranges where appropriate,
- check constraints where stable,
- indexes supporting uniqueness.

## Domain Validation

Use domain/service validation for rules involving:

- permissions,
- state transitions,
- cross-record logic,
- workflow behavior,
- conditional requirements.

## Error Reporting

Validation errors should map to clear API problem details and field-level messages where applicable.
