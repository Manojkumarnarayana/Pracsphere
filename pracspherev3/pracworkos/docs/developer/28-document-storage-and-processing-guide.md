# Document Storage & Processing Developer Guide

## Never store raw file bytes in PostgreSQL by default

Store:

- logical Document metadata
- immutable Version metadata
- Storage Object reference
- checksum
- processing state

Store file bytes in a Storage Provider.

## Create a new version

Use the same lifecycle as a first upload:

1. create Upload Intent with `document_id`
2. upload bytes
3. scan
4. finalize

Finalization appends the next version number and updates `current_version_id`.

Do not update an existing `DocumentVersion`.

## Storage provider

Implement:

```python
class MyStorageProvider:
    key = "my-provider"

    async def write(...): ...
    async def read(...): ...
    async def delete(...): ...
    async def exists(...): ...
```

Register it:

```python
storage_provider_registry.register(
    MyStorageProvider(...)
)
```

Do not expose provider credentials or raw object keys through API schemas.

## Malware scanner

Implement the scanner protocol:

```python
class ClamAvScanner:
    key = "clamav"

    async def scan(
        self,
        *,
        data: bytes,
        filename: str,
        media_type: str,
    ) -> MalwareScanResult:
        ...
```

Then configure the upload service to use the production scanner.

A scanner error should fail closed or quarantine according to the deployment policy.

Do not treat `BaselineSafetyScanner` as full malware protection.

## Preview/extraction processors

Source bytes are immutable.

Processors create:

- TEXT_EXTRACT
- PREVIEW
- THUMBNAIL

artifacts.

Derived content can be regenerated.

Do not overwrite the source to produce a preview.

## Sensitive metadata

Keep sensitive metadata minimal.

Prefer:

- masked identifier
- document type
- expiry reference in owning domain
- source record IDs

Avoid putting complete identity/account numbers into generic metadata.

## Links

A Document Link is a reference.

Do not implement cascade-delete of a Document merely because a linked Task/Case/Appointment is removed.

## Legal hold

Before adding permanent purge logic, always check:

- `legal_hold`
- owning-domain retention requirements
- active evidence/filing requirements
- audit retention

## Search

Do not register extracted text with Global Search by default for sensitive domains.

The owning domain must explicitly choose safe searchable fields.

## Object-storage migration

A future local → S3 migration should:

1. enumerate Storage Objects
2. copy bytes preserving SHA-256
3. verify checksum after copy
4. switch provider/object reference atomically
5. retain old copy until verification
6. remove old bytes only under reviewed cleanup

Document IDs and Document Version IDs do not change.
