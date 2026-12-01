# Mobile, Files, Search and Notification Policies

Status: Approved
Date: 2026-09-27

## Mobile Scope

The first-release mobile client is intended for daily operational work.

### In scope

- dashboard and personal work views,
- tasks, reminders and calendar-oriented actions,
- approved records and workflows,
- comments, lightweight document access and uploads,
- notifications,
- user profile/session/device management appropriate to the signed-in user.

### Web-only in the first release

- platform administration,
- organization creation/deletion and destructive tenant lifecycle actions,
- enterprise SSO/SCIM configuration,
- organization-wide security policy,
- billing/subscription administration,
- advanced integration credential administration,
- bulk migration/import administration,
- privileged audit/compliance administration.

Offline-first behavior is not required. Cached reads and locally retained drafts may improve resilience, but no mutation is considered committed until acknowledged by the API.

## Files

- Object storage is S3-compatible and tenant-scoped through metadata and authorization.
- Default maximum single-file size is 50 MiB.
- Organization policy may set a lower ceiling.
- Larger approved flows must use multipart upload and explicit policy.
- MIME type, extension and content checks must be applied.
- Executables/scripts are denied by default.
- Malware scanning hooks are required for production file ingestion architecture.
- Download authorization must be evaluated at request time; public permanent object URLs are not the default.

## Search

PostgreSQL is the canonical first-release search engine.

Use:
- full-text indexes for textual search,
- trigram indexes only where fuzzy matching is required,
- tenant/workspace predicates in every search path,
- stable pagination and deterministic secondary sorting.

A dedicated search engine is justified by measured need, not by feature speculation.

## Notifications

Notification generation is domain-event driven and channel-independent.

Channels:
- in-app: required,
- email: required where the workflow calls for external delivery,
- push: supported for mobile,
- SMS: deferred.

A delivery provider failure must not lose the underlying notification/event. Delivery attempts require retry policy, idempotency and auditable state.
