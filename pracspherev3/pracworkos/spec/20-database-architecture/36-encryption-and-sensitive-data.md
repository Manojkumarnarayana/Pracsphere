# Database Encryption & Sensitive Data

## At Rest

Production database storage should be encrypted at infrastructure/provider level.

## In Transit

Connections require TLS in production.

## Application-Level Encryption

May be used for selected highly sensitive fields if justified.

## Secrets

Do not store:

- passwords in plaintext,
- API secrets unencrypted,
- card CVV/PIN,
- UPI PIN,
- OTP secrets beyond intended secure systems.

## Passwords

Authentication passwords must use approved password hashing algorithms, not reversible encryption.

## Acceptance Criteria

- TLS is required in production,
- at-rest encryption is enabled,
- sensitive-field strategy is documented,
- prohibited secrets are not stored.
