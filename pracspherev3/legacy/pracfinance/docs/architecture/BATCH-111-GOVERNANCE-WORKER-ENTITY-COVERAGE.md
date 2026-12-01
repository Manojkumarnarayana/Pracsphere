# Batch 111 — Governance Worker Entity Coverage

## Purpose

Batch 111 fixes APP-14A defect **GOV-2** without adding a governance layer.

Before this batch, `notification_retries.run_once()` discovered legal entities only from released report distributions. An entity with active governance state but no released distribution could therefore stop receiving governance scans and SLA/materialisation processing.

## Fix

The worker now discovers legal entities from the complete mapped notification/governance schema:

- `pulse_report_distributions`
- every mapped table beginning `pulse_report_notification_`
- every mapped table beginning `pulse_terminal_`

Only tables with a `legal_entity_id` column participate.

Entity IDs are combined with `UNION ALL`, deduplicated in the outer query, and processed in deterministic legal-entity order.

## Conservative coverage rule

Discovery intentionally includes a conservative superset of entities with notification/governance history rather than trying to encode every layer's different terminal/open status rules in the worker.

This is required because final source states such as `verified`, `ineffective`, and `actioned` can still require idempotent downstream materialisation. Restricting discovery to nominally "open" rows could therefore recreate the same stale-governance failure in another form.

## Scope-freeze compliance

This batch:

- adds no governance node or lifecycle
- adds no database table
- adds no policy field
- adds no migration
- changes no terminal outcome
- changes no authority or segregation-of-duties rule

It is operational hardening of the existing Batches 44–102 engine, explicitly permitted by APP-14A §5.

## Validation

Tests assert that discovery includes:

- report-distribution state
- legacy notification-governance tables
- shortened terminal-governance tables

and excludes unrelated PracPulse financial-reporting tables.

## Migration

None.
