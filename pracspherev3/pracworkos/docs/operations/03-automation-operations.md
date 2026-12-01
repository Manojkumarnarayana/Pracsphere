# Automation Operations Runbook

## Monitor

Operators should be able to inspect:

- queue depth
- running executions
- failed executions
- retries
- dead-letter/manual-review items
- recurring failures
- provider/integration errors

## Recovery

For failed automation:

1. inspect execution ID,
2. confirm trigger record,
3. review completed actions,
4. determine whether retry is idempotent,
5. retry using supported tooling,
6. verify no duplicate side effects occurred.

Never re-run blindly when external side effects may already have happened.
