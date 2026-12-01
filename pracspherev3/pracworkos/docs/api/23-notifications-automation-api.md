# Notifications & Automation API

Potential resource families:

```text
/notifications
/notification-preferences
/reminders
/automations
/automation-runs
/event-types
/automation-capabilities
```

## Requirements

- notification pagination,
- bulk mark-read where appropriate,
- structured automation schemas,
- run-history pagination,
- validation before activation,
- safe retry operations,
- permission-aware capabilities.

## Rule

Automation APIs expose declarative actions only.

They must not provide arbitrary script execution.


## E-mail, SMS and WhatsApp through PracHub communications (gap1 P1-06)

The EMAIL / SMS / WHATSAPP delivery adapters (`work_automation/channels.py`) and workspace invitation e-mails post to
PracHub `POST /api/comms/messages` (`app/modules/prachub/comms.py`, service key scope `messages:send`). Templates:
`WORKOS-NOTIFICATION`, `WORKOS-NOTIFICATION-SMS`, `WORKOS-NOTIFICATION-WA` (approved in PracHub, `{{subject}}` / `{{body}}`).
A delivery is SENT when PracHub accepted it; SKIPPED with `EMAIL_NOT_CONFIGURED` (no HUB_URL / HUB_SERVICE_KEY) or
`COMMS_<code>` when PracHub refused (for example `COMMS_OPTED_OUT`, `COMMS_TEMPLATE_NOT_APPROVED`); PracHub unreachable is
retried. There is no SMTP or Twilio code or setting any more.

Messaging an office client (the client must be linked to a PracHub party), under `/api/v1`:

| Method | Path | Permission | Notes |
|---|---|---|---|
| GET | `/office/workspaces/{workspace_id}/clients/{client_id}/comms/templates` | `office.client.read` | Approved PracHub templates |
| POST | `/office/workspaces/{workspace_id}/clients/{client_id}/comms/messages` | `office.client.manage` | `{channel, template_code, variables, engagement_id?, job_id?}`; 409 `party_not_linked` or PracHub's refusal code; 503 when PracHub is not configured or down; audited `client.message_sent` |
| GET | `/office/workspaces/{workspace_id}/clients/{client_id}/comms/messages` | `office.client.read` | PracWorkOS's messages to the party, with PracHub's status |
