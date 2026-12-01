# Secrets Management

## Secrets Include

- database credentials
- Redis credentials
- object-storage credentials
- JWT/session signing secrets
- API keys
- webhook secrets
- OAuth client secrets
- encryption keys

## Rules

Secrets must not be:

- hardcoded in source,
- committed to Git,
- printed in logs,
- embedded in frontend/mobile public bundles.

## Storage

Use:

- environment-secret injection,
- managed secret store,
- deployment secret mechanism.

## Rotation

Critical secrets should support rotation.

## Local Development

Use local environment files excluded from source control.

## Acceptance Criteria

- secrets are externalized,
- source scanning can detect leaks,
- rotation procedure exists,
- public clients contain no confidential server secrets.
