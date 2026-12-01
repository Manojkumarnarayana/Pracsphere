# Global Productivity Aggregation APIs

## Purpose

Aggregation APIs provide global views without requiring the clients to query every domain separately.

## Response Requirements

Aggregated items should include enough normalized information for presentation, such as:

- record type
- canonical ID
- title
- reference number where applicable
- workspace
- status
- priority
- due/start date
- source route metadata
- capability summary where useful

## Important

Normalized aggregation payloads are view models.

They are not replacement domain records.

For full editing/detail operations, clients should use the canonical source resource.
