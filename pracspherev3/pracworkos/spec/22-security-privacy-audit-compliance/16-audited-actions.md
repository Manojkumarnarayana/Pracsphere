# Audited Actions

## Examples

Authentication:

- login success/failure
- logout
- password/security change
- MFA change
- session revoke

Authorization:

- role change
- permission change
- workspace membership change
- share change
- privileged elevation

Data:

- sensitive record access where required
- export
- download
- purge
- restore
- legal hold
- document share/public link

Administration:

- configuration change
- secret rotation action reference
- security policy change
- backup restore
- production data repair

## Acceptance Criteria

- critical actions are enumerated,
- success and failure can be logged where meaningful,
- security changes include actor and timestamp.
