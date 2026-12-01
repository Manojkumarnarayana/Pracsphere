# Shell Acceptance Criteria

SPEC-002 is complete when the following are defined and implementation can satisfy them.

## Navigation

- Global navigation is distinct from workspace navigation.
- Work and Library modules are clearly separated.
- Active workspace is visible.
- Active module is visible.
- Deep links are supported.
- Permission-aware navigation is defined.

## Personal Tabs

- Personal tabs are not compressed into an unreadable single line.
- Desktop wrapping across multiple rows is supported.
- Mobile uses a mobile-appropriate alternative.

## Responsive Behavior

- Desktop, tablet and mobile shell behavior is defined.
- Right-side detail panels degrade appropriately on smaller screens.

## States

- loading,
- empty,
- error,
- permission denied,
- session expired,
- offline/degraded where supported.

## Accessibility

Navigation must support keyboard operation and visible focus.

## Data Ownership

The shell must not become the canonical owner of domain records.
