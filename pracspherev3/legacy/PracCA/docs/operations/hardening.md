# Hardening & logging

## 15. Logging and Audit Trail

### Where logs are stored

- **HTTP logs:** `backend/logs/` (configurable via `LOG_DIR`)
- **Audit records:** PostgreSQL `audit_logs`, `portal_audit_logs`
- **Tools:** Python `logging` to stdout; no persistent API log table

### What should be logged (target state)

- User login/logout, password reset
- Client create/update/delete
- Document upload/download/delete
- Invoice create/post/cancel
- Permission changes
- Portal login and document submission
- License activation/deactivation
- DB backup/restore

### Current logging status

| Layer | Status |
|-------|--------|
| HTTP access logging | **Implemented** |
| Panic recovery | **Implemented** |
| File log rotation/prune | **Implemented** (system API) |
| `audit_logs` writes | **Implemented** — service-layer `audit.Record` + `audit.WithHTTP`; see `backend/docs/audit-coverage.md` |
| `portal_audit_logs` | **Implemented** — portal handlers; staff mirror for login and document submission |
| Metrics history DB | **Implemented** — `system_metrics_history` (migration `083`) + scheduler |

### Error log format (file logs)

Text lines via `platform/logfile` — typically:

```text
2026-06-26T10:15:30Z method=POST path=/api/auth/login status=401 duration_ms=12
```

Exact format: see `platform/middleware/logging.go`.

### Audit log row shape

```json
{
  "id": 1,
  "organisation_id": 1,
  "user_id": 5,
  "module": "clients",
  "action": "create",
  "entity_type": "client",
  "entity_id": "42",
  "description": "Created client Acme Pvt Ltd",
  "metadata": {},
  "created_at": "2026-06-26T10:00:00Z"
}
```
