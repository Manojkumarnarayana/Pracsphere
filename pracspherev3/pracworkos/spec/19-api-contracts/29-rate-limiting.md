# API Rate Limiting

## Purpose

Protect PracWorkOS from abuse, accidental floods and integration errors.

## Scope

Potential rate limits:

- user/session,
- IP where appropriate,
- API key/application,
- expensive endpoint,
- export/import jobs.

## Response

Use:

```text
429 Too Many Requests
```

with structured error and retry metadata where useful.

## Internal Users

Normal interactive use should not be unnecessarily disrupted.

## Acceptance Criteria

- rate limits are configurable,
- expensive endpoints can have tighter limits,
- clients receive structured errors,
- limits are observable.
