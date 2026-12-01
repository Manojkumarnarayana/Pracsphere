# Backup Security

## Requirements

Backups should be:

- encrypted,
- access-controlled,
- separate from primary system where practical,
- monitored,
- tested for restore.

## Sensitive Data

Backups contain the same sensitivity as production data.

## Deletion

Privacy deletions may not immediately disappear from historical backups; the recovery procedure must prevent deleted data from being silently reintroduced into active production without required re-deletion/reconciliation.

## Acceptance Criteria

- backup access is restricted,
- encryption is enabled,
- restores are tested,
- post-restore privacy reconciliation is documented.
