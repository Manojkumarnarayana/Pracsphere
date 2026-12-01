# Infrastructure Security

## Principles

- least-privilege infrastructure access,
- restricted network exposure,
- hardened production configuration,
- separate environments,
- secure secret injection,
- patching,
- monitoring.

## Environment Separation

Development, staging and production should have separate:

- credentials,
- databases,
- storage,
- integrations,
- secrets.

## Production Access

Prefer:

- named operator accounts,
- MFA,
- audited access,
- limited shell/database privileges.

## Acceptance Criteria

- environments are isolated,
- production secrets are separate,
- operator access is controlled,
- unnecessary public services are closed.
