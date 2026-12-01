# Storage Observability

## Metrics

Potential:

- total objects
- total bytes
- bytes by workspace/module
- upload rate
- upload failures
- scan failures
- preview failures
- extraction failures
- download rate
- signed-URL failures
- orphan objects
- quarantine count
- purge count
- storage cost indicators where available

## Alerts

Potential:

- storage near capacity
- provider unavailable
- scan backlog
- processing backlog
- unusually high failure rate
- orphan growth

## Acceptance Criteria

- storage health is measurable,
- processing backlog is visible,
- orphan/quarantine conditions are observable,
- sensitive filenames/content are not unnecessarily logged.
