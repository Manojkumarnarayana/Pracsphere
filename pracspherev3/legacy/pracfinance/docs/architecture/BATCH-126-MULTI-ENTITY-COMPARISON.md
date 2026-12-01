# Batch 126 — PracPulse Multi-Entity Comparison

## Purpose

Batch 126 implements APP-14 **PUL-9 Multi-Entity Comparison**.

This is a side-by-side analytical comparison only. It is **not consolidation** and does not implement APP-15.

## Eligibility

A comparison requires:

- at least two legal entities;
- every entity belongs to the selected organisation;
- every entity has the same functional currency.

Any cross-organisation or currency-mixed request is rejected.

## Measures

For each selected entity PracPulse displays the same independently calculated reporting summary:

- Revenue
- Expenses
- Net profit
- Assets
- Liabilities
- Equity
- Cash
- Receivables
- Payables

Each row is calculated from that entity's own posted ledger and operational balances.

## Explicit non-consolidation boundary

Batch 126 does not:

- aggregate a consolidated total;
- eliminate intercompany balances;
- translate currencies;
- apply ownership percentages;
- calculate NCI;
- create consolidation journals.

Those remain APP-15 responsibilities.

## API

`GET /api/v1/pulse/multi-entity-comparison`

Parameters:

- `organisation_id`
- repeated `legal_entity_id`
- `from_date`
- `to_date`

## UI

Analytics now includes **Multi-Entity**.

The view:

- preselects same-currency peers where available;
- allows entity selection;
- displays currency and date range;
- labels the output **Comparison only**;
- shows one row per legal entity with no consolidated total.

## Migration

None.

## Validation

Focused tests verify:

- minimum two entities;
- same-organisation enforcement;
- same-functional-currency enforcement;
- valid same-org/same-currency selection.

## Scope

No accounting, consolidation, posting, close, governance, or FX semantics change.
