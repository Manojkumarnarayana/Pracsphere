# Upload Lifecycle

## Recommended Flow

1. client requests upload intent,
2. backend authorizes destination/context,
3. backend validates metadata and limits,
4. upload bytes to approved storage path,
5. finalize upload,
6. verify size/checksum/content type,
7. scan/process,
8. create File Version,
9. update Document current version,
10. emit events.

## Upload States

Potential:

- Pending
- Uploading
- Uploaded
- Validating
- Scanning
- Processing
- Ready
- Quarantined
- Failed
- Cancelled

## Incomplete Upload

Unfinalized uploads should expire and be cleaned up.

## Acceptance Criteria

- upload intent is authorized,
- completion/finalization is explicit,
- abandoned uploads are cleaned,
- ready state occurs only after required validation.
