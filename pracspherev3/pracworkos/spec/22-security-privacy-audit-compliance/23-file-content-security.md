# File & Content Security

## Controls

- upload authorization
- type/size validation
- signature/magic-byte checks
- malware scanning
- quarantine
- protected previews
- short-lived downloads
- checksum
- restricted public links

## Active Content

Potentially dangerous file formats/scripts should not be rendered directly in unsafe browser contexts.

## Extraction

Text extraction/OCR runs in constrained processing environments where possible.

## Acceptance Criteria

- suspicious files are quarantined,
- previews are safe,
- dangerous active content is not blindly executed,
- file processing is isolated from canonical data.
