# Health & Medical API Requirements

## Resource Areas

Potential APIs include:

- appointments
- providers
- medicines
- prescriptions
- vaccinations
- vitals
- lab reports
- scans
- procedures
- medical history
- family health
- emergency information
- insurance
- health documents
- health expenses
- health reminders
- timeline

## Security

All endpoints require strict user authorization.

## Sensitive Fields

Mask or minimize:

- identity references
- policy numbers
- medical-record identifiers
- emergency information

where full values are not necessary.

## Files

Reuse the common secure Document/File infrastructure.

## Structured Measurements

Use explicit:

- value
- unit
- timestamp/date
- source

## Errors

Use structured errors for:

- invalid unit
- invalid date range
- inaccessible family member
- document access denied
- invalid recurrence
- archived record mutation.
