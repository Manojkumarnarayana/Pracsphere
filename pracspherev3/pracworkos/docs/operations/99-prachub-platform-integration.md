# PracSphere platform contracts (PracHub)

PracWorkOS follows the PracSphere platform contracts in the repo-root `PLATFORM-CONTRACTS.md`: contract 1 (party
link + PracHub webhook), contract 2 (activity events) and contract 3 (app manifest). Code: `backend/app/modules/prachub/`.
This is separate from INT-1 (`97-pracroc-integration.md`, PracROC records as office tasks over Redis Streams).

## Implementation status

Implemented 2026-10-28, migration `prachub_platform_0001`. Everything is off until configured: with no settings
the app behaves as before (no outbox rows, no PracHub calls, the webhook refuses every key). Not deployed or
tested against a live PracHub; tested with a fake PracHub (`backend/tests/test_prachub_platform*.py`).

Not built: client portal feeds (contract 5). Firm tasks are internal and are not exposed to clients in v1
(PracClientPortal `spec/06-INTEGRATIONS.md` section 4), so the manifest lists no `portal_feeds`, and there is no
"share with client" flag. The party link has a staff screen (see "Web screen" below), the API and a bulk script.

## Configuration (`.env.docker` or `backend/.env`)

| Variable | Meaning |
|---|---|
| `HUB_URL` | PracHub API, e.g. `http://prachub-api:8000` on the shared `pracsphere` docker network |
| `HUB_SERVICE_KEY` | key from PracHub `service_clients`, scopes `parties:read` and `events:write`; empty = nothing is sent |
| `SERVICE_KEYS` | incoming keys, hashed: `prachub:<sha256>:events` lets PracHub call the party webhook |
| `PRACWORKOS_HUB_EVENTS_ENABLED` | `true` = write activity events to `prachub_outbox` (default `false`) |
| `PRACWORKOS_HUB_ORGANIZATION` | the firm's organization (id or slug); default `PRACAUTH_DEFAULT_ORG`. Only this organization's records are linked, refreshed and reported |
| `PRACAUTH_TENANT_ID` / `PRACAUTH_TENANT` | sent as `X-Prac-Tenant` and as the events' `tenant_id` |
| `PRACWORKOS_PUBLIC_WEB_URL`, `PRACWORKOS_API_PUBLIC_URL` | manifest `web_url` / `api_url` (default `https://workos.db2.in`) |

Make the webhook key (give the key to PracHub, put the entry in `SERVICE_KEYS`):

```powershell
cd D:\pracspherev3\pracworkos\backend
.\.venv\Scripts\python -m app.modules.prachub.service_auth new prachub events
```

## Contract 3: manifest and health

`GET /api/manifest` (public) and `GET /api/health` (`{"status": "ok"}`), at `/api`, not `/api/v1`. The existing
`/api/v1/health/live` and `/health/ready` are unchanged. nginx already forwards `/api/`.

## Contract 1: office clients linked to PracHub parties

The records work items belong to are office clients (`office_clients`; jobs, projects and service tickets point to
them through `client_id`, tasks through their job, project or ticket). Each client has `party_id` plus a snapshot
(`party_name`, `party_entity_type`, `party_identifier`, `party_synced_at`). One client per party per workspace
(unique index); another workspace may link its own client to the same party. Parties are never created here.

Link one client (staff; `office.client.manage`, read needs `office.client.read`):

| Call | Body |
|---|---|
| `PUT /api/v1/office/workspaces/{ws}/clients/{id}/party-link` | `{"party_id": "..."}` or `{"id_type": "PAN", "value": "AAAPL1234C"}` (any identifier PracHub's lookup accepts: PAN, CIN, GSTIN, LLPIN, ...) |
| `GET` / `DELETE` same path | read / unlink |

| `GET .../clients/{id}/party-suggestion` | none = PracHub's best search hit for the client's company or name; `?id_type=PAN&value=...` = exact identifier. Returns `{party, matched_on, survivor}`; `survivor` is set when the match was merged. Links nothing |
| `GET .../clients/{id}/party-search?q=&entity_type=&limit=` | proxies PracHub `GET /api/parties/search` (limit at most 25) with the app's key and `X-Prac-Tenant`; items `party_id, display_name, entity_type, identifier_type, identifier, status, match` |

Suggestion and search need `office.client.read`. Their items also carry `linked_client_id` / `linked_client_name` when
another client in the workspace already holds that party.

Errors: 422 `unknown_party` / `party_merged`, 409 `party_already_linked` (the detail names the other client and its
reference), 503 `hub_unavailable` (PracHub down, or `HUB_URL` / `HUB_SERVICE_KEY` not set). Link and unlink record the
signed-in user as the actor in `security_audit_events` and in the outbox event.

### Web screen

Office > Clients > open a client > **PracHub** tab (`frontend/web/src/domains/office/PartyLinkPanel.tsx`):

- Shows the linked party (name, type, identifier, last refresh) or "Not linked".
- **Find match**: optional identifier type + value, else the client's company or name; shows the match and what it
  matched on, offers the surviving party when the match was merged, and says so when nothing matched.
- **Search PracHub**: name, PAN, CIN, GSTIN, mobile or e-mail; pick a result and **Link**. Parties already linked to
  another client in the workspace are shown but cannot be picked.
- **Unlink** asks for confirmation first.
- Change controls need `office.client.manage` (read from `GET /api/v1/identity/workspaces/{ws}/permissions/me`); other
  users see the link read-only. Server errors are shown as plain messages.
- The client list has a **PracHub** column with a "Linked" tag (the `/work/clients` rows carry `party_id` and
  `party_name`).

Bulk link: office clients store no PAN/CIN/GSTIN, so prepare a CSV `client,party_id,id_type,value` (client = reference
code such as `CLI-1A2B3C4D` or the client id):

```powershell
cd D:\pracspherev3\pracworkos\backend
.\.venv\Scripts\python -m app.modules.prachub.link_parties D:\links.csv          # report only
.\.venv\Scripts\python -m app.modules.prachub.link_parties D:\links.csv --apply  # link
```

Already-linked clients are left alone; re-running is safe.

Webhook `POST /api/events/party` (key with scope `events`):

- `party.updated`: refreshes the snapshot on every client linked to the party.
- `party.merged`: re-points clients from `metadata.merged_id` to `metadata.survivor_id`. If the same workspace already
  has a client linked to the survivor, both records are kept, the merged one is unlinked and the conflict is audited
  (`client.party_merge_conflict` in `security_audit_events`). Repeat deliveries change nothing.

## Contract 2: activity events

Every event writes a `security_audit_events` row (`event_type` `prachub.<action>`) and a `prachub_outbox` row in the
same transaction as the change. A `before_flush` hook catches every code path that creates or completes the records:

| Action | When |
|---|---|
| `task.created`, `task.completed` | office task created; status becomes `DONE` |
| `job.created`, `job.completed` | office job created; status becomes `COMPLETED` |
| `project.created`, `project.completed` | office project or Projects-section project created; status becomes `COMPLETED` |
| `client.party_linked`, `client.party_unlinked` | link endpoint / script |

`party_id` is the client's party when the record has one. None of these actions is in PracClientPortal's NOTIFY map,
so nothing reaches clients (a test checks this). Bulk `UPDATE` statements bypass the hook; no work-item code uses them.

Sending: the `prachub.outbox` handler of the existing automation runner (every 30 s; runs in the API when
`PRACWORKOS_AUTOMATION_INPROCESS=true`, as in Docker, or via `scripts/work_automation_worker.py --loop`) posts
`{"events": [...]}` to `POST {HUB_URL}/api/events/ingest` with `X-Prac-Service-Key` and `X-Prac-Tenant`. On failure
the row is retried with exponential backoff (2^attempts seconds, at most 1 hour); `last_error` keeps the reason.

Check the queue (owner connection):

```powershell
psql -h 127.0.0.1 -p 6201 -U pracworkos -d pracworkos -c "SELECT action, attempts, last_error, sent_at FROM prachub_outbox ORDER BY created_at DESC LIMIT 20"
```

## Contract 10 lifecycle: engagement jobs and billing requests (gap1 P1-02)

PracHub "Start work" calls `POST /api/int/engagement-jobs` (scope `engagements`); ticking the job's "Raise invoice
(billing)" item or completing the job sends a billing request to PracFinance. Routes, outcomes and retries:
`docs/api/92-engagement-jobs-api.md`; table: `docs/database/91-engagement-jobs.md`.

| Variable | Meaning |
|---|---|
| `SERVICE_KEYS` | add `prachub:<sha256>:engagements` (one key may carry both scopes: `new prachub engagements events`) |
| `PRACFINANCE_URL` | PracFinance API, e.g. `http://pracfinance-api:8000`; empty = billing requests wait as `pending` |
| `PRACFINANCE_SERVICE_KEY` | PracFinance service key with scope `billing`; never commit |
| `PRACWORKOS_ENGAGEMENT_JOBS_RUN_AS` | optional user id or e-mail engagement jobs are created as; default the client's office workspace owner |
| `PRACWORKOS_AUTOMATION_INPROCESS` / `PRACWORKOS_AUTOMATION_INTERVAL_SECONDS` | the runner that sends billing requests (handler `engagement_link.billing`) |

Check the billing state (owner connection):

```powershell
psql -h 127.0.0.1 -p 6201 -U pracworkos -d pracworkos -c "SELECT engagement_reference, service_code, billing_status, billing_attempts, billing_error, finance_invoice_number FROM engagement_jobs ORDER BY updated_at DESC LIMIT 20"
```

Rollback: remove the `engagements` entry from `SERVICE_KEYS` (PracHub gets 401) and empty `PRACFINANCE_URL`; schema:
`alembic downgrade job_confidentiality_0001`.

## Rollback

Set `PRACWORKOS_HUB_EVENTS_ENABLED=false` (or empty `HUB_SERVICE_KEY` to keep queuing without sending) and recreate
the api container. The migration is additive; its downgrade drops the outbox and the party columns.
