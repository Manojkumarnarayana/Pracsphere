# Automation Runs

## Purpose

Automation Runs store execution history.

## Core Fields

Potential:

- run_id
- automation_id
- automation_version
- trigger_event_id
- trigger_context
- started_at
- completed_at
- status
- condition_result
- action_results
- attempt_count
- error_summary
- correlation_id

## Status

- Queued
- Running
- Succeeded
- Partially Succeeded
- Skipped
- Failed
- Cancelled
- Dead-Lettered

## Traceability

Each run should show:

- what triggered it,
- what conditions evaluated,
- what actions were attempted,
- what records were affected.

## Acceptance Criteria

- runs are immutable execution history,
- trigger lineage is preserved,
- action results are visible,
- failures are diagnosable.
