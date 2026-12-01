# Files, Documents, Storage & Content Management Overview

## Purpose

PracWorkOS requires one common platform for uploaded files, logical documents, document versions, previews, links, retention, access control and content processing.

This specification defines:

- File vs Document distinction
- Storage abstraction
- Upload lifecycle
- Document lifecycle
- Versioning
- Folderless and folder-assisted organization
- Metadata
- Document types
- Record linking
- Access control
- Sensitive documents
- Previews
- Thumbnails
- Content extraction
- Search/indexing
- Checksums
- Duplicate detection
- Malware scanning
- Quarantine
- Encryption
- Download security
- Sharing
- Expiry
- Retention
- Deletion
- Import/export
- Mobile capture
- APIs
- Background processing
- Storage observability
- Administration
- Operations

## Core Principle

A File is stored binary content.

A Document is the logical business record that may have one or more File Versions.

Example:

```text
Document: "GST Revocation Representation"
   |
   +--> Version 1 -> file A
   +--> Version 2 -> file B
   +--> Version 3 -> file C
```

## Canonical Rule

Business modules link Documents.

They should not each create independent file-storage systems.

## Security Rule

Access to a linked business record does not automatically imply unrestricted access to every linked Document.
