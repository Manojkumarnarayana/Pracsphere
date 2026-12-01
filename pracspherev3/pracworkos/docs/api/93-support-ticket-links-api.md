# Support Ticket Links API (PracSupport ticket <-> PracWorkOS job)

Purpose: the service routes PracSupport calls to link one of its tickets to a PracWorkOS office job, and the staff route the job page uses to show the linked tickets.
Audience: developers, integrators.
Related: repo-root `PLATFORM-CONTRACTS.md` "Support ticket <-> job link (P1-05)", `docs/database/92-support-ticket-links.md`, `docs/gap-implementation-1/P1-05/STUDY.md` (decision D3), PracSupport `docs/data-model.md` (`ticket_job_links`).
Last reviewed: 2026-11-04 (gap1 P1-05).

## Implementation status

Built 2026-11-04 on branch `gap1/p1-05` (`backend/app/modules/support_link/`, migration `p105_support_ticket_links_0001`). Tested on a throwaway PostgreSQL with the runtime role (`tests/test_gap1_p1_05_support_links.py`). Not deployed. Off until configured: without a `SERVICE_KEYS` entry with scope `support` every call is refused (401).

Each app keeps its own lifecycle. PracSupport owns the ticket; PracWorkOS owns the job. The link never changes the job's status, checklist or assignee, and nothing here edits the ticket.

## Authentication and tenancy

Service routes are under `/api/int` (not `/api/v1`) and take no user session:

- `X-Prac-Service-Key`: a key whose SHA-256 hash is in `SERVICE_KEYS` with scope `support` (caller `pracsupport`). Missing or unknown: 401 `invalid_service_key`; key without the scope: 403 `scope_denied`. Generate: `python -m app.modules.prachub.service_auth new pracsupport support`.
- `X-Prac-Tenant`: must equal the firm's PracHub tenant (as for the engagement jobs API); otherwise 403 `tenant_mismatch`.
- The work runs for the firm's organization (`PRACWORKOS_HUB_ORGANIZATION`, else `PRACAUTH_DEFAULT_ORG`) inside the RLS tenant scope.

## Routes

```text
PUT    /api/int/support-links/{ticket_number}            scope support
DELETE /api/int/support-links/{ticket_number}?job_id=    scope support
GET    /api/int/support-links/{ticket_number}            scope support
GET    /api/v1/jobs/{job_id}/support-links               signed in, office.job.read, job visibility rule (P0-03)
```

`ticket_number`: 1-40 characters, letters, digits, `.`, `_`, `-`.

### PUT /api/int/support-links/{ticket_number}

Links the ticket to the job, or refreshes the ticket snapshot when the link exists (idempotent on ticket number + job).
PracSupport calls it when an agent links the job, whenever the ticket is viewed, and every 15 minutes for each link.

Body:

| Field | Type | Notes |
|---|---|---|
| `job_id` | uuid | required; an office job in the firm's organization, else 404 `job_not_found` |
| `ticket_title` | string (300) | the ticket's short description |
| `ticket_status` | string (40) | PracSupport state, shown as is (e.g. `in_progress`, `resolved`) |
| `ticket_url` | string (500), optional | the ticket in PracSupport |
| `ticket_updated_at` | datetime, optional | |

Answer: 201 (new link) or 200, the job summary:

```json
{"job_id": "...", "reference_code": "JOB-...", "title": "...", "status": "IN_PROGRESS",
 "url": "<PRACWORKOS_PUBLIC_WEB_URL>/jobs/job-details/<id>/checklist", "checklist": {"done": 1, "total": 4},
 "ticket_number": "INC0001234", "created": true}
```

### DELETE /api/int/support-links/{ticket_number}?job_id=

Removes the link (204, also when there was none).

### GET /api/int/support-links/{ticket_number}

`{"ticket_number": "...", "jobs": [<job summary>, ...]}`, read live.

### GET /api/v1/jobs/{job_id}/support-links

The tickets linked to a job, as PracSupport last sent them. 404 when the signed-in person may not see the job (same rule as the job detail).

```json
{"job_id": "...", "items": [{"ticket_number": "INC0001234", "ticket_title": "...", "ticket_status": "in_progress",
  "ticket_url": "...", "ticket_updated_at": "...", "synced_at": "..."}]}
```
