# Tax & Compliance

## Purpose

Finance Tax & Compliance tracks financial tax/compliance reference items and deadlines.

## Potential Records

- tax payment
- filing reminder
- advance tax
- TDS/TCS reference
- income-tax document
- GST-related personal/business reference where applicable
- investment tax document
- capital gain statement
- compliance note

## Core Fields

- id
- workspace_id
- tax_type
- period
- due_date
- amount where applicable
- status
- reference
- document links
- reminder
- notes

## Boundary

This module organizes finance-related compliance records.

Legal/Compliance workspace may own broader statutory workflow.

## Acceptance Criteria

- periods/due dates are supported,
- documents/reminders can link,
- boundary with Legal & Compliance is explicit,
- status/history is preserved.
