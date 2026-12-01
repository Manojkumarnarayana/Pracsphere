# Reporting & Analytics API

Potential resource families:

```text
/reports
/report-definitions
/dashboards
/metrics
/dimensions
/insights
/export-jobs
/report-schedules
```

## Requirements

- permission-aware execution,
- pagination,
- stable metric/dimension keys,
- data freshness metadata,
- asynchronous exports,
- structured drilldown,
- explicit timezone/currency behavior.

## Rule

APIs return report results, not unrestricted raw database access.
