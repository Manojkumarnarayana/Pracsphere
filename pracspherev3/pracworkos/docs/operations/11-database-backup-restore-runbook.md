# Database Backup & Restore Runbook

## Restore Test

1. select approved backup/snapshot,
2. restore into isolated environment,
3. run schema validation,
4. verify critical record counts,
5. run smoke tests,
6. record restore duration,
7. destroy test environment securely when complete.

## Production Recovery

Production restore requires:

- incident authority,
- recovery point decision,
- stakeholder communication,
- application write control,
- post-restore validation,
- audit record.
