# Audit log coverage

Staff CRM actions are recorded in PostgreSQL `audit_logs` via `internal/audit` (`Record`, `WithHTTP`, `LogRequest`). Portal-specific events also use `portal_audit_logs`; portal login and document submission mirror into staff `audit_logs` for unified org admin views.

## Priority actions (implemented)

| Area | Actions | Module | Service / handler |
|------|---------|--------|-------------------|
| Auth | login, login_failed, password_reset_request, password_reset_complete | `auth` | `internal/user` |
| Clients | create, update, delete, status_change | `clients` | `internal/clients` |
| Documents | create, update, delete, download | `documents` | `internal/documents` |
| Billing | invoice create/update/post/cancel/delete; payment create | `billing` | `internal/billing` |
| Org users | add, remove, role_change, status_change | `users` | `internal/orgusers` |
| Permissions | role matrix update | `permissions` | `internal/permissions` |
| Mail | account CRUD, send, link/unlink | `communication` | `internal/mailclient` (+ `mail_audit_logs`) |
| Portal | login, login_failed, document submission | `client_portal` | `internal/clientportal/handlers` |
| System | backup, restore, license, logs | `system` / `cockpit` | `internal/system`, `internal/cockpit` |

## Sensitive data

Metadata is sanitized in `internal/audit/metadata.go`. Passwords, tokens, SMTP passwords, and portal credentials are never written to audit rows.

## APIs

- List: `GET /api/organisations/{orgId}/audit-logs` — `settings.view`
- Export CSV: `GET /api/organisations/{orgId}/audit-logs/export` — `reports.export` (up to 10k rows, same filters as list)
- Query filters: `module`, `action`, `user_id`, `entity_type`, `from`, `to`, `q`, `page`, `per_page`

## Not logged (by design)

- **Logout** — no backend logout endpoint; JWT expires client-side
- **Payment update/delete** — no API endpoints exist yet
