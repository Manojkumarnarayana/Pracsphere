# Sensitive Documents

## Sensitive Categories

Potential:

- identity documents
- medical records
- bank statements
- tax documents
- legal privileged records
- financial statements
- passwords/secrets documents if such storage is ever explicitly supported

## Controls

Potential:

- masked metadata
- restricted preview
- restricted download
- watermarked preview
- privileged access audit
- no public sharing
- shorter signed-URL lifetime
- extra confirmation
- restricted search indexing

## Prohibited Secret Storage

PracWorkOS should not be used to store:

- card PIN
- CVV
- OTP
- UPI PIN
- net-banking password
- plaintext application secrets.

## Acceptance Criteria

- sensitivity classification exists,
- stricter policy can override general document access,
- prohibited secret types are documented,
- privileged access can be audited.
