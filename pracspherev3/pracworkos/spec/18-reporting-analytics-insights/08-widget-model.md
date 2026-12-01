# Report Widget Model

## Widget Types

Potential:

- KPI
- Table
- Bar Chart
- Line Chart
- Area Chart
- Pie/Donut where useful
- Progress
- Timeline
- Calendar Summary
- List
- Heatmap where appropriate

## Widget Fields

Potential:

- widget_type
- report_definition_id
- title
- subtitle
- visualization_config
- limit
- sort
- drilldown
- refresh policy

## Rule

Visualization must not alter underlying metric semantics.

## Accessibility

Charts should have:

- text alternatives,
- clear labels,
- keyboard-accessible supporting tables where practical,
- non-color-only meaning.

## Acceptance Criteria

- common widget types are supported,
- drilldown is supported,
- visual semantics match report definition,
- accessibility requirements are documented.
