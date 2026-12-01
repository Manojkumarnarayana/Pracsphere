# Sensitive Data Reporting

## Sensitive Domains

Particular care applies to:

- Health & Medical
- Banking
- Finance
- Legal & Compliance
- Family dependant data
- Journal
- Documents & IDs

## Controls

Potential:

- masked dimensions
- suppressed small groups
- no free-text export
- restricted drilldown
- elevated export permission
- audit sensitive exports

## Principle

Permission to view an aggregate does not automatically imply permission to view every underlying field.

## Acceptance Criteria

- sensitive report policies are supported,
- drilldown/export can be more restricted than aggregate display,
- small-group/privacy leakage is considered,
- access is backend-enforced.
