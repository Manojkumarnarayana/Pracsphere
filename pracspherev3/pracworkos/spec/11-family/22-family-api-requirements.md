# Family API Requirements

## Resource Areas

Potential APIs include:

- family members
- household
- shared tasks
- family calendar/events
- important dates
- education
- health references
- family documents
- expenses/contributions
- lists
- emergency information
- care responsibilities
- asset references
- notes
- reminders
- activity

## Security

Every endpoint must apply family-role and record-level access.

## Cross-Workspace References

APIs should return safe reference summaries rather than duplicate source records.

## Errors

Use structured errors for:

- inaccessible family member
- restricted dependant data
- invalid sharing scope
- cross-workspace access denied
- archived member mutation
- invalid contribution totals.
