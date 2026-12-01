# Notification Templates

## Purpose

Templates standardize notification content.

## Template Fields

Potential:

- template_id
- notification_type
- channel
- locale
- subject/title
- body template
- allowed variables
- version
- enabled

## Rules

- variables must be schema-controlled,
- templates must escape/sanitize content,
- sensitive fields require explicit approval,
- localization should not alter semantic meaning,
- template version should be traceable.

## Acceptance Criteria

- templates are versioned,
- variables are validated,
- channel-specific templates are supported,
- unsafe content injection is prevented.
