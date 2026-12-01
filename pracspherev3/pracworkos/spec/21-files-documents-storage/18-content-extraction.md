# Content Extraction

## Purpose

Text extraction enables search, previews and metadata assistance.

## Supported Sources

Potential:

- PDF text
- DOCX text
- plain text
- spreadsheets where applicable
- image OCR only where intentionally supported

## Extracted Content

Store as derived content.

Potential fields:

- document_version_id
- extraction_method
- extractor_version
- extracted_text
- extracted_at
- status

## Rules

- extracted text is not canonical,
- sensitive documents may disable extraction/indexing,
- extraction failures do not invalidate original file.

## Acceptance Criteria

- extraction is asynchronous,
- extractor/version is traceable,
- failures are non-destructive,
- sensitive content policy is respected.
