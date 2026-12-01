# PR-065-integration-platform — TESTING.md

## 1. Automated tests

`backend/tests/test_integration_platform.py` (58 tests, real app on in-memory SQLite; only `get_db` is overridden, so
users and service clients authenticate with real tokens):

| Area | Tests |
| --- | --- |
| Envelope | CloudEvent keys and values; `data` has exactly the contract §4 fields; no title, entity name, email, notes or user name on the wire |
| Emit per record type | compliance item created / updated / status_changed / assigned / completed; work task created / assigned / status_changed / review / approval / completed; filing created / status_changed / evidence via reference / completed / archived; an unchanged filing patch emits nothing |
| Transaction | an emitted row disappears with a rollback; a record of another tenant or another model is skipped |
| Correlation | `X-Correlation-ID` echoed and stored on the outbox row; defaults to `X-Request-ID`; unsafe values replaced |
| Status normalisation | 26 parametrised cases across the three types, including archived filings and completed compliance items |
| Relay (fake Redis) | one `ce` field, `MAXLEN ~`, PUBLISHED with message id; backoff (not due after 1 minute), DEAD after 5 attempts; recovery after a failure; worker drains in bounded batches and stops after `max_cycles` |
| Service clients | secret shown once, never listed or audited; only admins manage; other tenant cannot list or revoke |
| Token endpoint | form and JSON; claims (`type`, `sub`, `tid`, `iat`, `exp`, `jti`); 6 RFC 6749 error cases; unreadable body; throttling to 429; revoked client refused and its token rejected |
| Token separation | service token rejected on a user endpoint; user token, garbage and missing token rejected on integration endpoints; scope-less token 403; token naming another tenant 401 |
| Records and changes | full record view incl. deep link, entity name and assignee email; version equals the event's `record_version`; 404 / 422; tenant isolation of records and changes; paging through 7 rows with equal `updated_at` in pages of 2 (no repeats, sorted, `next` null at the end); `record_type` and `updated_since` filters; parameter validation; filing due date from the resubmission deadline |

Also changed:

- `backend/tests/test_work_orders.py`: `test_step_tasks_publish_integration_events_only_when_they_change` (13 created
  events for a new work order; completing a step adds exactly one `completed` event).
- `backend/tests/test_audit_rules.py`: exemption set now includes `integration_api.py` (`SERVICE_SCOPED`); four tests
  for the new control (passes when scoped, fails without `get_service_context`, without `require_scope`, with a
  request `tenant_id` or user authentication).

---

## 2. Runs on 2026-10-16

| Run | Result |
| --- | --- |
| Full backend suite before the batch | 1010 passed, 0 failed |
| Full backend suite after the batch | 1073 passed, 0 failed (+63: 58 new file, 4 audit-rule, 1 work-order) |
| Migration `0067` upgrade and downgrade with Alembic `Operations` on an in-memory SQLite schema | tables, columns, indexes, unique constraints and FK `ondelete` match the models; downgrade removes them |
| Alembic heads (offline) | `['0067_integration_platform']` |
| Relay against local Redis `localhost:6390`, SQLite file DB, stream `pracsphere:events:test` | 1 published; XRANGE showed one entry with field `ce`, type `pracroc.compliance_item.changed`; key deleted afterwards |
| Audit runners (`scripts/audit/*.py`) | no new HIGH or CRITICAL; gate counts CRITICAL 2 / HIGH 7 before and after (all pre-existing); new MEDIUM: public `token` route has no authorization marker (PR-054 and PR-052); new LOW: `token` and `revoke` POSTs return 200 (PR-054) |

Command: from `backend/`, `.\.venv\Scripts\python.exe -m pytest`.

Not run: PostgreSQL (`FOR UPDATE SKIP LOCKED`, timestamptz comparisons), concurrent relays, a real consumer, a browser
check of the deep links.

---

## 3. Manual checklist

See [ACCEPTANCE.md](ACCEPTANCE.md).

---

## Related

- [ACCEPTANCE.md](ACCEPTANCE.md), [CHECKLIST.md](CHECKLIST.md)

_Last reviewed: 2026-10-16 (static review of the working tree)._
