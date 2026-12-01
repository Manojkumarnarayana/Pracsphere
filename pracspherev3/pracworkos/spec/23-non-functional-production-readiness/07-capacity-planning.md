# Capacity Planning

## Monitor

Potential capacity dimensions:

- DB size
- DB connections
- CPU
- memory
- disk
- storage objects
- storage bytes
- Redis memory
- job queue depth
- API request rate
- active users
- exports/imports
- document-processing backlog

## Thresholds

Operational warning thresholds should be set before hard limits.

## Forecasting

Track growth over:

- 7 days
- 30 days
- 90 days

where practical.

## Acceptance Criteria

- critical capacity metrics exist,
- warning thresholds exist,
- growth trends are reviewable,
- scaling actions can be planned before exhaustion.
