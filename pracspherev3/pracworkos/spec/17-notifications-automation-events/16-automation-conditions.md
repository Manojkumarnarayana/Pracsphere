# Automation Conditions

## Purpose

Conditions decide whether a triggered automation should continue.

## Condition Types

Potential:

- field equals
- field not equals
- contains
- numeric comparison
- date comparison
- status in set
- priority in set
- user/team matches
- workspace matches
- related-record exists
- permission-safe relationship condition

## Boolean Logic

Condition trees may support:

- AND
- OR
- NOT

## Evaluation

Conditions must use documented fields and operators.

Arbitrary code execution is not allowed.

## Acceptance Criteria

- conditions are schema-controlled,
- boolean composition is supported,
- invalid fields/operators are rejected,
- sensitive data access follows automation owner/context rules.
