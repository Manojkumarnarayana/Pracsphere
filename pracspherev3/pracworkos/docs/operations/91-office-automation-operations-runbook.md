# Office Automation Operations Runbook

## Supported actions

PW-010 automation actions are restricted to:

- CREATE_TASK
- CREATE_JOB
- CREATE_TICKET
- ADD_ACTIVITY

Arbitrary scripts are not supported.

## Disable automation

Set workspace setting:

`automation_enabled = {"enabled": false}`

The automation run endpoint will reject execution while disabled.

## Failed runs

Automation runs store:

- run status,
- trigger context,
- result,
- error message,
- initiator,
- timestamps.

Review failed runs before retrying.

## Event-triggered automation

PW-010 stores trigger definitions but does not start an independent background event consumer.

Shared event/outbox/worker infrastructure will invoke the same safe execution path in a later platform batch.
