# Reporting, Analytics & Insights Implementation Architecture

PW-025 implements the runtime foundation described by SPEC-024.

## Reporting principle

Reports are derived views over canonical records.

A report never becomes the canonical owner of:

- work,
- financial transactions,
- legal matters,
- medical records,
- banking transactions,
- documents,
- source permissions.

Reporting reads through registered metric providers and current workspace authorization.

## Metric Registry

The Metric Registry provides stable definitions:

- key,
- label,
- description,
- unit,
- owner domain,
- source,
- provider,
- optional deterministic attention rule.

Metrics are backend-authoritative.

UI code does not calculate canonical metrics independently.

## Report Registry

The Report Registry maps a stable report key to:

- label,
- owner domain,
- metric keys,
- supported dimensions,
- cross-workspace capability.

Current platform reports include:

- Platform Operational Health
- Workflow Queue Health
- Search Index Health
- Automation Overview

Future Office, Finance, Banking, Legal, Health, Family, Assets, Learning and Travel reports register their own metrics and report definitions.

## Cross-workspace reporting

A request can include multiple workspace IDs when the report supports it.

Every requested workspace is authorization checked.

Reporting permission does not grant access to underlying source records outside that workspace.

Metric providers must aggregate only data the reporting service is authorized to query.

## Current-state platform metrics

PW-025 includes concrete metrics for:

- active Search documents,
- pending/failed Domain Events,
- pending/failed scheduler jobs,
- pending/failed Notification deliveries,
- enabled Automation rules,
- open Dead Letters.

These are current-state platform metrics.

Date filters are part of the generic report contract for later historical/date-basis metrics. Current platform queue/count metrics do not fabricate historical values when no snapshot history exists.

## Dashboards

Dashboards own presentation configuration:

- name,
- layout,
- widget ordering,
- widget source configuration.

They do not own canonical business data.

Widget types:

- METRIC
- REPORT
- INSIGHT

Dashboard widgets point to registered metrics/reports.

## Saved Reports

Saved Reports are user-owned report configurations.

They retain:

- report key,
- filters,
- workspace,
- pin state.

The saved configuration does not bypass current permissions.

## Scheduled Reports

A Report Schedule uses the PW-024 durable Scheduler.

The schedule stores:

- owner,
- workspace,
- Saved Report,
- recurrence,
- next run,
- export format,
- Scheduler job reference.

The scheduler emits:

`system.report.schedule_due`

The report consumer then:

1. loads the Saved Report,
2. re-checks the report owner’s current permissions,
3. executes the registered report,
4. persists deterministic insights when present,
5. stores a bounded export snapshot.

Permission removal therefore prevents a scheduled report from silently continuing with stale access.

## Exports

PW-025 supports:

- CSV
- JSON

Interactive exports are rendered directly after authorized report execution.

Scheduled exports persist a bounded JSON snapshot plus metadata.

The snapshot is capped to avoid using PostgreSQL as an unbounded file store.

Large future exports should use the canonical Documents / object-storage platform rather than increasing the JSONB cap.

## Deterministic insights

PW-025 insights are rule-based and source-traceable.

An insight contains:

- report key,
- metric key,
- metric value,
- unit,
- source,
- generation timestamp.

Attention insights are currently generated only for explicitly registered non-zero operational failure metrics.

Insight text explicitly states that no cause is inferred.

The reporting layer does not invent explanations for why a metric changed.

## Traceability

Every Report Execution includes a trace block identifying:

- report definition,
- metric keys,
- workspace IDs,
- generation time,
- interpretation boundary.

## Search / Command integration

The Command Palette receives:

`reporting.control-center`

for the active workspace.

The route opens the global Reporting Control Center.

## Event integration

Reporting registers:

`system.report.schedule_due`

and its consumer.

Event and Scheduler workers are patched to import Reporting integrations so event registration is present in worker processes.

## Current limitation by design

PW-025 provides production-shaped reporting infrastructure plus real platform operational metrics.

It does not fabricate domain-specific Office/Finance/Legal/etc. metrics before those domains explicitly register metric providers.

This preserves canonical ownership and prevents hidden query logic from becoming an unreviewed second business-rule layer.
