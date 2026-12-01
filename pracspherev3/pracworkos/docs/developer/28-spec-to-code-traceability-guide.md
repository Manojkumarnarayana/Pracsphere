# Spec-to-Code Traceability Guide

For important requirements, link:

```text
Spec Requirement
 -> Backend Module
 -> API Endpoint
 -> DB Migration
 -> Web/Mobile UI
 -> Test
 -> Release Evidence
```

## Recommended Evidence

Use stable issue/batch IDs and test paths.

Example:

```text
SPEC-025 optimistic concurrency
 -> backend/app/common/concurrency.py
 -> PATCH /api/v1/tasks/{id}
 -> tests/api/test_task_conflicts.py
```

Traceability should be strongest for security, finance, legal, document and tenant-isolation requirements.
