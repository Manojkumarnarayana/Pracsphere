# Command Permissions & Context

## Context

A command may depend on:

- current workspace
- current module
- selected record
- selected records
- user role
- device capability
- online/offline state

## Examples

`Create Service Ticket` may require Office workspace access.

`Archive Record` may require:

- selected record,
- archive permission,
- lifecycle support.

## Disabled vs Hidden

Use judgment:

- hide commands the user can never access,
- disable commands temporarily unavailable due to context when useful.

## Acceptance Criteria

- commands respect permissions,
- contextual commands validate selected record type,
- disabled state can explain missing requirement,
- commands cannot bypass backend authorization.
