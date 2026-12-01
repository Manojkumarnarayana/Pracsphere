# Procedures & Surgeries

## Purpose

Procedures & Surgeries tracks historical and planned medical procedures.

## Core Fields

- id
- workspace_id
- procedure_name
- procedure_type
- provider_id
- facility
- procedure_date
- status
- reason/diagnosis reference
- outcome summary
- discharge_document_id
- related_documents
- follow_up_date
- notes
- created_at
- updated_at

## Status

Potential:

- Planned
- Scheduled
- Completed
- Cancelled
- Historical

## Acceptance Criteria

- procedure/provider/facility/date are supported,
- discharge and related documents can link,
- follow-up is supported,
- history is preserved.
