# Dashboard Model

## Purpose

Dashboards combine multiple report widgets into one view.

## Dashboard Fields

Potential:

- id
- owner/scope
- name
- description
- workspace_id where scoped
- layout
- widgets
- default filters
- visibility
- refresh policy
- created_at
- updated_at

## Dashboard Types

Potential:

- Personal
- Workspace
- Team
- Admin
- Executive
- Module-specific

## Layout

Widgets may support:

- grid position
- width/height
- mobile order
- collapsed state

## Acceptance Criteria

- dashboards contain independent widgets,
- filters can be global or widget-specific,
- layout is responsive,
- access to one widget does not imply access to all data.
