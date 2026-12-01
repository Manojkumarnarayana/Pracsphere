# PracROC Dependency Failure Runbook

Review failure handling for:

- PostgreSQL
- Redis
- object storage
- email
- MCA/third-party integrations
- background workers
- AI providers

Expected behavior:

- bounded retries
- explicit timeouts
- actionable logging
- no secret leakage
- idempotent retry where possible
- graceful degradation when safe
- alert/observability evidence
- no false success response when a required dependency fails
