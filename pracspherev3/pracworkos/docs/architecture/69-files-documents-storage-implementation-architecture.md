# Files, Documents, Storage & Content Processing Architecture

PW-028 implements the canonical shared Documents platform defined by SPEC-027.

## Canonical ownership

A logical `Document` is not the same thing as stored file bytes.

The platform separates:

- Document
- Document Version
- Storage Object
- Derived Artifact
- Upload Intent
- Document Link

All workspaces/domains reference this common Documents platform rather than implementing separate file-storage ownership.

## Document

The Document owns business-facing metadata:

- workspace
- title
- description
- type/category
- lifecycle status
- classification
- current version reference
- bounded metadata
- masked identifier
- legal hold flag
- created-by / timestamps
- optimistic version

Document metadata can change.

Stored historical file versions do not.

## Document Version

A Document Version is append-oriented and immutable.

It records:

- version number
- Storage Object
- original filename
- detected media type
- size
- SHA-256
- source
- uploader
- upload timestamp
- content-processing metadata

Replacing a file creates a new Document Version.

It does not mutate the bytes/checksum of an older version.

## Storage Object

Storage Object contains infrastructure metadata:

- provider key
- opaque object key
- size
- checksum
- scan state
- storage state
- encryption metadata reference
- lifecycle timestamps

Raw object keys and storage paths are not exposed to the web UI/API.

## Provider abstraction

`StorageProviderRegistry` provides the storage boundary.

PW-028 includes:

`LocalFilesystemStorage`

for local/self-hosted operation.

The provider key/object key design allows later S3-compatible or managed object-storage implementations without moving logical Document ownership.

Production object-storage adapters should preserve:

- opaque object keys
- encryption at rest
- TLS in transit
- private-by-default access
- short-lived signed URLs only after backend authorization if direct object-store downloads are later enabled.

## Object keys

Object keys use random UUID-derived paths.

Changing:

- Document title
- category
- folder/view
- linked record

does not move or rename the physical object.

This avoids coupling business metadata to object-storage paths.

## Upload lifecycle

The lifecycle is:

1. authenticated user requests Upload Intent
2. backend checks workspace permission
3. backend creates opaque Storage Object and expiring upload token
4. raw bytes are uploaded to the intent endpoint
5. size and filename checks run
6. media type is detected from content where possible
7. SHA-256 is calculated
8. malware scanner runs
9. clean bytes are stored
10. object becomes READY
11. caller finalizes
12. Document / immutable Document Version is created
13. optional derived text extraction is created

An Upload Intent expires after 24 hours.

Expired unfinalized intents are eligible for owner-controlled retention cleanup.

## File validation

The platform:

- sanitizes filenames
- uses basename only
- removes control characters
- bounds size
- compares declared byte count when supplied
- rejects known active/executable extensions
- detects common magic signatures
- does not rely solely on client MIME type

Current maximum file size:

50 MiB

This is an application default, not a claim that infrastructure limits are identical.

## Malware scanning

PW-028 includes `BaselineSafetyScanner`.

It detects:

- EICAR antivirus test content
- PE/MZ executable content even when renamed

It is a minimum application safety layer, not a substitute for production malware scanning.

Production deployments should register a supported adapter such as:

- ClamAV
- managed object-storage malware scanning
- another approved scanning gateway

A non-clean object becomes QUARANTINED.

A quarantined object is never finalized into a downloadable Document Version.

## Checksums

Every accepted file receives SHA-256.

The checksum is copied into the immutable Document Version.

Before download, stored bytes are hashed again and compared with the version checksum.

A mismatch produces an integrity failure rather than silently returning altered content.

Checksum equality may be used for duplicate detection.

It does not automatically merge Documents or share Storage Objects across security boundaries.

## Sensitive Documents

Classification:

- STANDARD
- SENSITIVE
- RESTRICTED

Sensitive/restricted Documents require the additional:

`documents.sensitive.read`

permission.

Members receive standard read/create/download by default.

Workspace administrators receive the full Documents permission set.

Do not store:

- passwords
- OTPs
- card PIN/CVV
- unprotected authentication secrets

inside Document metadata.

Identity/reference numbers should be represented with masked display values where practical.

## Identity / legal / medical / banking documents

Domain modules continue to own their structured business metadata.

Examples:

- Personal Documents & IDs owns expiry/identity metadata
- Legal Evidence owns custody/source semantics
- Health owns medical context
- Banking owns statement/import context

The actual file content can live in the common Document/Version/Storage platform.

A Document Link does not transfer canonical domain ownership.

## Legal evidence

Legal evidence originals should create immutable versions and preserve SHA-256/source/custody information in the Legal domain.

Do not silently rewrite originals for preview or sanitization.

Derived previews/extracts are separate artifacts.

## Derived content

`DocumentDerivedArtifact` stores regenerable derived content.

PW-028 includes bounded text extraction for:

- text/plain
- Markdown
- CSV
- JSON
- XML

Extraction is limited to 512 KiB.

PDF/image/Office preview processing remains adapter-based and can be added without altering source bytes.

## Cross-record links

`DocumentLink` can associate a Document with any record resolvable through the permission-safe Global Reference Registry.

Before creating the link:

- caller must manage the Document
- target record must resolve for the caller

The link does not grant access in either direction.

Deleting/unlinking a business record does not automatically delete the Document bytes.

## Download

Downloads:

- require current workspace permission
- apply sensitive-document permission checks
- only allow READY + CLEAN objects
- verify SHA-256 before response
- use `Content-Disposition: attachment`
- emit `X-Content-Type-Options: nosniff`
- never reveal storage object path/key

## Lifecycle

Document lifecycle:

- ACTIVE
- ARCHIVED
- TRASHED
- PURGED

PW-028 exposes ACTIVE/ARCHIVED/TRASHED transitions.

PURGED is internal and not directly selectable by API.

A Legal Hold blocks moving a Document to Trash.

Actual permanent Document purge should be implemented only with a reviewed retention/legal-hold policy.

## Retention

PW-028 registers:

`documents.abandoned_uploads`

It deletes only:

- expired
- unfinalized Upload Intents
- associated staging Storage Objects

The policy supports dry-run through PW-027.

It does not purge canonical Documents.

## Search / indexing

Derived extracted text is not automatically globally searchable merely because it exists.

Sensitive text indexing must be explicitly registered through the PW-023 owner-controlled Search projection rules.

This prevents accidental expansion of searchable sensitive content.

## Backup

Database backup covers Document metadata, versions and checksums.

External/local storage bytes require an object-storage backup strategy appropriate to the provider.

A PostgreSQL backup alone is not a complete Documents backup.

Recovery validation must verify both:

- metadata database
- object bytes/checksums

## Current self-hosted path

Default local storage root:

`backend/.data/documents`

Override with:

`DOCUMENT_STORAGE_ROOT`

Do not serve this directory directly from a public web server.

Downloads must pass through authorized backend logic unless a future signed-URL adapter is explicitly implemented.
