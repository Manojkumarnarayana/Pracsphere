# Insights Model

## Purpose

Insights highlight notable descriptive patterns.

## Insight Examples

- spending increased compared with previous month
- ticket backlog increased this week
- several documents expire within 30 days
- budget usage reached a configured threshold
- study time decreased relative to previous period

## Core Fields

Potential:

- insight_type
- title
- summary
- metric_keys
- scope
- comparison_period
- severity/priority
- generated_at
- valid_until
- source_report/reference
- metadata

## Rule

Insights must be traceable to metrics or explicit rules.

They should not invent causes or motives.

## Acceptance Criteria

- insights reference supporting metrics,
- comparison logic is documented,
- cause is not inferred without evidence,
- users can open supporting data.
