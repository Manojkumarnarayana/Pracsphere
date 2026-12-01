# Lab Reports & Diagnostics

## Purpose

Lab Reports & Diagnostics stores test results and diagnostic records.

## Lab Report Fields

- id
- workspace_id
- test_name
- laboratory/provider_id
- ordered_by_provider_id
- sample_date
- report_date
- status
- report_document_id
- notes
- created_at
- updated_at

## Structured Result Fields

Where manually entered or imported:

- analyte/test item
- result_value
- unit
- reference_range_text
- flag as supplied by report
- source

## Important Rule

PracWorkOS should preserve values as reported.

It must not independently redefine laboratory reference ranges unless a specific validated feature is implemented.

## Diagnostic Types

Potential:

- Blood Test
- Urine Test
- Pathology
- Imaging Report
- ECG
- Other Diagnostic

## Acceptance Criteria

- original report Document is supported,
- structured values can be stored,
- supplied reference ranges can be preserved,
- provider/date metadata is supported,
- interpretation remains distinct from raw result data.
