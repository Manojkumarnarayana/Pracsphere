# Checksums & Integrity

## Purpose

Checksums help verify binary integrity and detect duplicates.

## Recommended

Use a cryptographic checksum such as:

```text
SHA-256
```

## Store

- algorithm
- checksum
- size
- verified_at

## Uses

- corruption detection
- duplicate candidate detection
- evidence integrity reference
- transfer verification

## Rule

Checksum equality indicates identical bytes, not necessarily identical business meaning.

## Acceptance Criteria

- checksums are stored,
- checksum is calculated server-side or verified,
- integrity checks are possible,
- duplicate detection does not auto-merge business documents blindly.
