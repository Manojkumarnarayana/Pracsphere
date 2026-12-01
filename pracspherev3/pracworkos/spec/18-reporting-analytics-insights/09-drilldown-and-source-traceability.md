# Drilldown & Source Traceability

## Principle

Users should be able to understand which records contributed to a reported number where permissions allow.

## Drilldown Example

```text
Overdue Tasks = 18
   |
   v
Filtered Task List containing those 18 records
```

## Rules

- drilldown uses the same filters/formula,
- inaccessible records remain hidden,
- aggregate may need suppression if revealing counts would expose sensitive populations,
- source record links remain canonical.

## Acceptance Criteria

- metrics can expose supporting records where appropriate,
- drilldown is permission-safe,
- reported value and drilldown are consistent,
- formula/source information is inspectable.
