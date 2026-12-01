# Notification & Automation API Requirements

## Potential APIs

```text
/notifications
/notifications/:id/read
/notification-preferences
/reminders
/automations
/automations/:id/activate
/automations/:id/pause
/automations/:id/runs
/automation-runs/:id/retry
/event-types
/action-types
```

## Automation Definition API

Should expose:

- supported triggers,
- supported conditions,
- supported actions,
- schemas,
- validation errors,
- capabilities.

## Security

Sensitive event payloads should not be returned unnecessarily.

## Errors

Use structured errors for:

- invalid trigger
- invalid condition
- invalid action
- permission denied
- unsupported event version
- rate limit exceeded
- automation loop detected
- run no longer retryable.
