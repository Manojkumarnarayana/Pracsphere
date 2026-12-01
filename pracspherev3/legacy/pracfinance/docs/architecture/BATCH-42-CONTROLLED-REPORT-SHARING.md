# Batch 42 — Financial Report Distribution & Controlled Sharing

## Objective

Provide controlled external distribution for certified PracFinance close-pack exports while preserving revocation, expiry, download limits and an auditable delivery trail.

## Sharing eligibility

Only a rendered export artifact belonging to a **certified close-pack snapshot** can be shared externally.

A share cannot be created for:
- ordinary statement snapshots;
- uncertified close packs;
- failed or incomplete export artifacts;
- artifacts outside the declared legal entity.

## Share security

Each share receives a cryptographically random access token.

PracFinance stores only:
- SHA-256 token hash;
- final four token characters for identification.

The plaintext token is returned only once when the share is created.

Share controls include:
- mandatory future expiry;
- maximum lifetime of 365 days;
- configurable download limit from 1 to 100;
- recipient name/email metadata;
- delivery note;
- explicit revocation;
- creator/revoker identity and timestamps.

## Public delivery URL

Public delivery uses:

`/api/public/pulse/report-shares/{share_id}/download?token=...`

The secret token is placed in the query string rather than the URL path so PracFinance RequestHistory stores only the non-secret path.

Production reverse proxies should also be configured to avoid logging sensitive query strings.

## Runtime validation

Every public access revalidates:
1. share ID and token hash;
2. active status;
3. expiry;
4. remaining download allowance;
5. rendered artifact availability;
6. linked snapshot remains a certified close pack.

Download consumption uses a database row lock to prevent concurrent requests from exceeding the configured limit.

## File integrity

Before a public download is counted:
- the rendered file must exist;
- file bytes are read;
- SHA-256 is recomputed;
- the recomputed hash must match artifact metadata.

The exact verified bytes are then delivered with:
- `Cache-Control: no-store, private`;
- `X-Content-Type-Options: nosniff`;
- attachment disposition.

## Delivery audit

Every successful public download records:
- share ID;
- artifact ID;
- timestamp;
- request ID;
- truncated User-Agent.

IP addresses are intentionally not persisted in this batch.

Audit events are available through:

`GET /api/v1/pulse/report-shares/{share_id}/events`

## Management APIs

- `GET /api/v1/pulse/report-shares?legal_entity_id=...`
- `POST /api/v1/pulse/report-exports/{artifact_id}/shares`
- `GET /api/v1/pulse/report-exports/{artifact_id}/shares`
- `POST /api/v1/pulse/report-shares/{share_id}/revoke`
- `GET /api/v1/pulse/report-shares/{share_id}/events`

Creating or revoking an external share requires `close.approve`.

Share history and audit reads require `pulse.view`.

## PracPulse UI

The Reporting workspace now provides:
- recipient email;
- expiry in days;
- maximum download count;
- Share PDF / Share XLSX actions for certified close packs;
- one-time generated public link;
- automatic clipboard copy when available;
- legal-entity share history;
- recipient, expiry, status and download usage;
- revoke action.

## Accounting boundary

Sharing never queries or modifies PracLedger.

The externally delivered file is a Batch 41 presentation artifact derived from a Batch 40 immutable certified snapshot.

## Acceptance

Batch 42 is accepted when:
1. only certified close-pack exports can be shared;
2. plaintext access tokens are never persisted;
3. expired, revoked or exhausted links are denied;
4. concurrent downloads cannot exceed the share limit;
5. successful downloads create audit events;
6. external shares are revocable;
7. share creation/revocation requires close approval authority;
8. PracPulse exposes share creation, history and revocation controls.
