# Storage Object Model

## Purpose

Storage Object represents the physical binary in object/file storage.

## Potential Fields

- id
- storage_provider
- bucket/container
- object_key
- size_bytes
- content_type
- checksum
- encryption_state
- storage_class
- created_at
- deleted_at
- metadata

## Rule

Raw storage paths/keys must not be treated as public URLs.

## Provider Abstraction

PracWorkOS should support a storage service interface so the application can use:

- local development storage,
- S3-compatible storage,
- cloud object storage.

## Acceptance Criteria

- physical storage is abstracted,
- object keys are opaque,
- raw storage location is not exposed to normal clients,
- provider metadata is internal.
