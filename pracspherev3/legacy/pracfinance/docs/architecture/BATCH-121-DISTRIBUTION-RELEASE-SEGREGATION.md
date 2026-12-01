# Batch 121 — Distribution Release Segregation

## Purpose

Batch 121 fixes APP-14 **GAP-PUL-06**.

PracPulse already prevented the requester from approving their own distribution. This batch adds the second maker-checker control: when the entity policy `distribution_release_segregation` is enabled, the approver cannot also release the distribution.

## Policy

A new per-entity `pulse_report_distribution_policies` record stores:

- organisation ID
- legal entity ID
- `distribution_release_segregation`
- last updating user
- timestamps

The default is `true`.

If no policy row exists, the first policy read lazily creates a default-on record.

## Enforcement

At release time PracPulse now verifies:

1. the distribution is approved;
2. its close-pack source is still active;
3. the entity release-segregation policy;
4. if segregation is enabled, `approved_by_user_id != releaser_user_id`;
5. recipients exist.

A violation returns a conflict and no recipient links are issued.

## API

- `GET /api/v1/pulse/distribution-policy?legal_entity_id=...`
- `PUT /api/v1/pulse/distribution-policy`

The update endpoint allows an explicitly authorised configuration change. Disabling segregation is therefore deliberate and auditable rather than an implicit code path.

## Migration

`091_distribution_release_segregation.sql`

Sequence: `090 -> 091`.

## Validation

Focused tests verify:

- same approver/releaser is rejected when segregation is enabled;
- a different releaser is accepted;
- an explicitly disabled policy permits the same user.
