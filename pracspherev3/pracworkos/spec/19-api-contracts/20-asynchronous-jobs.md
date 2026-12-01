# Asynchronous API Jobs

## Use Cases

- exports,
- large imports,
- report generation,
- reindexing,
- document processing,
- bulk operations.

## Job Resource

Potential:

- id
- job_type
- status
- progress
- submitted_at
- started_at
- completed_at
- result_reference
- error_summary

## Status

- Queued
- Running
- Completed
- Failed
- Cancelled

## API Pattern

```text
POST /exports -> 202 + job
GET /jobs/{id}
```

## Acceptance Criteria

- long operations do not block normal requests,
- job status is queryable,
- jobs are permission-scoped,
- failure/result are structured.
