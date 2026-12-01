# Availability

## Requirements

The production platform should minimize avoidable downtime.

## Architecture Expectations

- stateless API instances where practical,
- horizontally replaceable workers,
- managed/reliable PostgreSQL,
- reliable object storage,
- health-aware routing,
- controlled deployments.

## Planned Maintenance

Maintenance that causes user impact should be:

- announced where appropriate,
- minimized,
- scheduled,
- documented.

## Dependency Availability

Availability reporting should distinguish:

- PracWorkOS failure,
- external integration failure,
- user-network failure,
- provider outage.

## Acceptance Criteria

- availability can be measured,
- core services have health checks,
- deployments minimize downtime,
- dependency failures are identifiable.
