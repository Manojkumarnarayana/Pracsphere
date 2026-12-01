# Command Registry Developer Guide

## Command Definition

A command should declare:

- stable ID
- label
- aliases
- category
- required permissions
- required context
- argument schema
- handler type

## Execution

Navigation commands may remain client-side.

Business mutations should invoke backend APIs/domain services.

## Testing

Test:

- hidden/disabled rules,
- permission denial,
- invalid arguments,
- stale selected record,
- destructive confirmation behavior.
