# Reporting Projections

## Purpose

Some reports need precomputed/read-optimized data.

## Projection Types

Potential:

- aggregate tables
- materialized views
- denormalized reporting tables
- daily snapshots
- event-derived counters

## Principle

Projections are derived data.

Canonical domains remain authoritative.

## Refresh

Potential:

- synchronous for small critical summaries
- event-driven
- scheduled
- on-demand rebuild

## Acceptance Criteria

- projection ownership is defined,
- refresh strategy is explicit,
- rebuild is supported,
- projections can be discarded/recreated from canonical sources where designed.
