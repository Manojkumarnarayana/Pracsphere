# Notification & Automation Administration

> Implementation status (2026-09-26): PW-024 implemented the event-driven infrastructure in `backend/app/modules/event_workflows` — domain event registry, transactional outbox, consumers, durable scheduler, notification preferences and delivery queue, and declarative automation rules (`docs/implementation/PW-024-event-workflows.md`). Provider sending (email/push) is adapter-based and off until an adapter is configured; `backend/app/modules/notifications`, `backend/app/automation` and `backend/app/workers` remain scaffolds. Behaviour on this page beyond that scope is the specified target (`spec/17-notifications-automation-events/`), not implemented functionality. See `docs/implementation/00-implementation-status.md`.

Platform operators may manage:

- event-publisher health
- consumer health
- notification channel configuration
- templates
- automation quotas
- scheduler limits
- retry policies
- dead-letter recovery
- retention defaults

## Safety

Operators should see the minimum event payload required for troubleshooting.

Sensitive workspace content should not be broadly exposed.
