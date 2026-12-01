# Graceful Degradation

## Degradation Levels

Potential:

- Full Functionality
- Reduced Functionality
- Read-Only
- Feature Unavailable
- Maintenance Mode

## Examples

- search unavailable -> direct module navigation still works
- reporting projection stale -> show stale timestamp/warning
- push unavailable -> in-app notification remains
- object preview unavailable -> download may remain
- integration unavailable -> queue/retry or show provider unavailable

## Acceptance Criteria

- degraded states are explicit,
- users receive understandable status,
- unavailable features do not corrupt data,
- system avoids pretending stale data is current.
