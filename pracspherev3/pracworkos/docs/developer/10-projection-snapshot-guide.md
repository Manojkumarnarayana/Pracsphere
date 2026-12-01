# Projection & Snapshot Developer Guide

## Projection Rules

Projection workers should:

- be idempotent,
- use source events or explicit rebuild queries,
- expose freshness,
- support targeted rebuild where possible.

## Snapshot Rules

Snapshots should:

- have stable period keys,
- preserve generated_at/data_as_of,
- avoid silent overwrite,
- support correction/audit where required.

## Failure Recovery

Rebuild derived projections from canonical data where possible.
