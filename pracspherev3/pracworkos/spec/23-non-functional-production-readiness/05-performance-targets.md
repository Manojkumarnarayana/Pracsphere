# Performance Targets

## API

Initial candidate targets under normal operating conditions:

- simple reads: p95 <= 500 ms
- standard list/filter endpoints: p95 <= 800 ms
- standard mutations: p95 <= 1000 ms
- complex reports/search: may have separate targets
- background-eligible operations: return 202 quickly rather than block

These are initial engineering targets, not permanent guarantees.

## Web UX

Target:

- shell renders quickly after authentication,
- route transitions avoid unnecessary full reloads,
- loading states appear promptly,
- long operations expose progress.

## Mobile UX

Target:

- common screens remain responsive on supported devices,
- large datasets use pagination/virtualization,
- image/file operations do not block UI thread.

## Acceptance Criteria

- latency is measured by endpoint/operation,
- p50/p95/p99 are observable,
- expensive operations are bounded,
- slow paths have explicit async designs.
