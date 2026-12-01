# Engagement lifecycle in PracROC (gap1 P1-02)

PracSphere's lead -> engagement -> job -> invoice chain (`PLATFORM-CONTRACTS.md` contract 10, "Lifecycle"). PracHub owns
the engagement and presses "Start work"; PracROC owns the work order it starts; pracfinance owns the draft invoice.
The same ids travel unchanged: `party_id` (PracHub party), `engagement_id` (PracHub engagement), `job_id`
(pracworkos `office_jobs.id`, when PracHub also started a job). Everything is **off by default**: without an
`engagements` key in `SERVICE_KEYS` nobody can start work orders, and without `PRACFINANCE_URL` /
`PRACFINANCE_SERVICE_KEY` closed work orders keep their billing request `pending`.

Code: `backend/app/platform/engagements.py`; model `backend/app/models/engagement_work_order.py`; migration
`0094_p102_engagement_work_orders`; tests `backend/tests/test_gap1_p1_02_engagement_work_orders.py`.

## Inbound API (PracHub -> PracROC)

Both routes: `X-Prac-Service-Key` (a key in `SERVICE_KEYS` with scope `engagements`, caller `prachub`; 401
`invalid_service_key`, 403 `scope_denied`), `X-Prac-Tenant` = this firm (`PRACAUTH_TENANT_ID`, else `PRACAUTH_TENANT`;
403 `tenant_mismatch`). They act on the PracROC tenant mapped to the firm (409 `tenant_not_mapped` when none is).
Errors are `{"detail": {"code", "message"}}`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/int/engagement-work-orders` | Start the event-filing work order for one engagement service. `Idempotency-Key` header required (422 `idempotency_key_required`; PracHub sends `<engagement_id>:<service_code>:...`). |
| GET | `/api/int/engagement-work-orders/{work_order_id}` | Status, steps done / total, billing request state. 404 `not_found` for a work order PracHub did not start. |

**POST body:** `{engagement_id, engagement_reference, engagement_title, party_id, service_code, service_name,
playbook_code, job_id?, due_date?}` (`playbook_code` = the PracHub service's `checklist_template_ref`).

- The company / LLP is the entity of the mapped tenant whose `party_id` is the body's `party_id` (staff link it on
  the entity's "PracHub & Client Portal" card). None: 422 `no_entity`, with the fix in the message.
- `playbook_code` must be one of the playbooks (`CHANGE_OF_NAME`, `INCREASE_AUTHORISED_CAPITAL`,
  `ALTER_OBJECTS_CLAUSE`); otherwise 422 `unknown_playbook`, listing them. Annual filing has no playbook and
  cannot be started this way yet (`ai-context/03`).
- A second open capital increase for the same company: 409 `duplicate_work_order` with `workspace_id` (the staff
  route's own rule).
- The work order is created exactly as `POST /api/v1/event-filings/work-orders` creates it, with the same helpers:
  one checklist item per playbook step (any order, Rule 3), one open task per enabled step, history row
  `WORK_ORDER_CREATED` and security audit row. No assignee is given, so it starts `DRAFT`; staff assign it in PracROC.
- **System actor:** history and security audit carry no user id; the history note reads "Raised from playbook ... for
  PracHub engagement <reference> (service <code>) by service prachub", and a platform audit row
  `work_order.started_from_engagement` names the caller (`actor_kind = system`, `actor_name = prachub`; not sent to
  PracHub, which made the call).
- **Idempotent** on `(tenant, engagement_id, service_code)`: a replay answers 200 with the same work order and
  `created: false`; a race on the unique key also answers 200.

**Response** (201 new, 200 replay): `{work_order_id, label, status, url, created}`; `url` =
`PLATFORM_WEB_URL` (else `FRONTEND_BASE_URL`) + `/#event-filings/<work_order_id>`.

**GET response:** `{work_order_id, engagement_id, service_code, party_id, job_id, label, status, url,
steps: {done, total}, billing: {status, error, attempts, request_id, invoice_id, invoice_number}}`. `steps` counts
enabled checklist items.

## Billing request (PracROC -> pracfinance)

Trigger: the work order is **closed** (`POST /api/v1/event-filings/{id}/close`). Close keeps its own rule (every
enabled required step done) and nothing else is locked. One hook line in the close route
(`on_work_order_closed`) marks the request `pending` in the close transaction (only when it is `none` or `failed`),
and right after the commit PracROC sends it (best effort: a failure never fails the close).

`POST {PRACFINANCE_URL}/api/int/billing-requests`, headers `X-Prac-Service-Key: PRACFINANCE_SERVICE_KEY` (scope
`billing` in pracfinance), `X-Prac-Tenant` (the firm), `Idempotency-Key: <engagement_id>:<service_code>`; timeout 8 s.
Body `{engagement_id, service_code, party_id, source_app: "pracroc", source_type: "work_order", source_id:
<work order id>, source_label, job_id}`. pracfinance answers 202 / 200 `{request_id, status, message, invoice_id,
invoice_number, created}`.

| billing_status | Meaning | Re-sent by PracROC? |
|---|---|---|
| `none` | Not closed yet | - |
| `pending` | To send (also while pracfinance is not configured; `billing_error` says so) | yes |
| `invoice_drafted` | pracfinance drafted the invoice (approval and issue there, maker-checker) | no |
| `needs_customer`, `needs_fee` | pracfinance kept the request; a person adds the billing customer or fee there | no |
| `failed` | Transport error, 4xx / 5xx, or pracfinance answered `failed`; `billing_error` holds the reason | yes, backoff 1 min doubling to 1 h |

Retries: `send_pending(db)` sends every `pending` / `failed` row that is due. It runs in the platform sender loop
(`python -m app.platform.sender --loop`, compose service `platform-sender`, `--profile platform`) and by hand:

```powershell
cd D:\pracspherev3\pracROC\backend; .venv\Scripts\python -m app.platform.engagements   # one pass, prints counts
```

pracfinance keeps one request per `(engagement_id, service_code)`, so a pracworkos job and this work order for the
same ROC service never bill twice.

## Data model: `engagement_work_orders`

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | |
| `tenant_id` | uuid FK tenants, CASCADE | indexed |
| `workspace_id` | uuid FK event_filing_workspaces, CASCADE | unique: one engagement per work order |
| `engagement_id`, `engagement_reference` | varchar(64) | PracHub ids; `engagement_id` indexed |
| `service_code` | varchar(64) | unique with `tenant_id`, `engagement_id` |
| `job_id` | varchar(64) null | pracworkos job id |
| `party_id` | varchar(64) | PracHub party |
| `billing_status` | varchar(20) | `none`, `pending`, `invoice_drafted`, `needs_customer`, `needs_fee`, `failed` |
| `billing_attempts`, `billing_error`, `billing_next_attempt_at` | int, text, timestamptz | retry state; index (`billing_status`, `billing_next_attempt_at`) |
| `finance_request_id`, `finance_invoice_id`, `finance_invoice_number` | varchar(64) null | pracfinance's answer |
| `created_at`, `updated_at` | timestamptz | |

Rollback: `alembic downgrade 0093_director_pan_encryption` drops the table; the work orders stay as normal work orders.

## Setting it up (Sai, at deploy)

```powershell
cd D:\pracspherev3\pracROC
docker compose exec api python -m app.platform.service_keys new prachub events engagements
# .env: replace the prachub entry in SERVICE_KEYS with the printed one (one entry per caller); give PracHub the key.
# .env: PRACFINANCE_URL=http://pracfinance-api:8000, PRACFINANCE_SERVICE_KEY=<key pracfinance issued, scope billing>
docker compose up -d api; docker compose --profile platform up -d platform-sender
```

In PracHub the PracROC services need `owning_app = pracroc` and `checklist_template_ref` = a playbook code.
