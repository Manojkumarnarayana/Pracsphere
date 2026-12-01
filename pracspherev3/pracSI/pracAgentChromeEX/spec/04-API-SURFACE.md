# 04 - API Surface

Base path `/api`. JSON. Errors `{"detail": {"code": "...", "message": "..."}}`. Grant levels: `admin`, `manager`,
`member`, `viewer` (`app:pracagent:<level>`). "ext" means an extension session token (EXT-04) carrying the user's
level. Service routes use `X-Prac-Service-Key` with the scope shown.

Built (scaffold): the platform routes from `_apptemplate` in section 1. Everything else is **planned**.

## 1. Platform (built in scaffold)
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/health` | public | |
| GET | `/manifest` | public | app_key `pracagent`, nav Runs / Playbooks / Portals & permissions / Audit log |
| POST | `/auth/exchange` | public | PracAuth ticket -> tokens |
| POST | `/auth/refresh`, `/auth/logout` | signed in | |
| GET | `/auth/me` | viewer | |
| GET | `/audit` | manager | own tenant only |

## 2. Extension pairing (planned)
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/extension/compat` | public | `{min_extension_version, api_version, pacing:{min_ms,max_ms}, portals:[...]}` |
| POST | `/extension/sessions` | member (console token) | returns `{token, expires_at}` once; the console hands it to the extension |
| GET | `/extension/sessions` | admin | active sessions in the tenant |
| DELETE | `/extension/sessions/{id}` | admin, or own session | revoke |

## 3. Runs (planned)
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/entities/search?q=&kind=company|director|party` | member/ext | proxied to PracROC / PracHub; snapshot only |
| GET | `/forms?portal=&entity_kind=` | member/ext | forms with a published playbook |
| GET | `/run-requests?assigned=me&status=open` | member/ext | |
| POST | `/runs` | member/ext | `{playbook_key, entity, run_request_id?, purpose, data_class}`; 409 `portal_busy`, 403 `portal_disabled` |
| GET | `/runs` | viewer | filters RUN-11 |
| GET | `/runs/{id}` | viewer | run + steps + results + artifacts |
| GET | `/runs/{id}/playbook` | member/ext | the version body + sha256 |
| GET | `/runs/{id}/steps/{step_id}/preview` | member/ext | field diff data; PII as tokens + masked display |
| POST | `/runs/{id}/steps/{step_id}/reveal` | member/ext | values for this step only; writes `reveal_records`; 424 `vault_unavailable` |
| POST | `/runs/{id}/steps/{step_id}/start` | member/ext | |
| POST | `/runs/{id}/steps/{step_id}/complete` | member/ext | `{field_outcomes, selector_hits}` |
| POST | `/runs/{id}/steps/{step_id}/fail` | member/ext | `{error_code, error_message}` |
| POST | `/runs/{id}/steps/{step_id}/retry` | member/ext | resets to `pending`, attempts+1 |
| POST | `/runs/{id}/steps/{step_id}/mark-done-by-hand` | member/ext | `{note}` |
| POST | `/runs/{id}/steps/{step_id}/human-confirm` | member/ext | after the person did the captcha/OTP/DSC/submit/pay |
| POST | `/runs/{id}/steps/{step_id}/screenshots` | member/ext | multipart PNG/JPEG, 3 MB max |
| POST | `/runs/{id}/artifacts` | member/ext | multipart (acknowledgement PDF, challan), 10 MB max |
| POST | `/runs/{id}/results` | member/ext | `{srn, challan_no, amount_paid, arn, ack_no, status_text, corrected_by_user[]}` -> queues webhook |
| POST | `/runs/{id}/abandon` | member/ext | also drops a held credential lease |
| POST | `/runs` (field) | member/ext | optional `credential_lease: "lease_..."` (D-22); 422 `invalid_lease`, 422 `no_login_fields` when the playbook has no `login.fields`; the run answer shows `credential: {login_fields, lease_held}`, never the lease |
| POST | `/runs/{id}/credential-lease` | member/ext, run's own person | `{lease}`: attach or replace the lease on an open run (memory only); 403 `not_run_owner`; audit `credential.lease_attached` |
| POST | `/runs/{id}/login/credential` | **ext session only**, run's own person | no body. Redeems the lease once at PracSIVault (`POST {SIVAULT_URL}/api/agent/leases/redeem`, `X-Prac-Service-Key` scope `redeem`, `X-Prac-Tenant`). 200 `{fields: {username: <selector>, password: <selector>}, username, password, origin, login_url}` with `Cache-Control: no-store`; 409 `no_lease` / `no_login_fields`; 403 `extension_only` / `not_run_owner`; 424 `credential_lease_refused` (`vault_status`, `vault_code`), `credential_portal_mismatch`, `agentvault_unavailable`. Audit `credential.lease_redeemed` / `credential.lease_failed` |
| GET | `/runs/{id}/artifacts/{artifact_id}` | viewer | file download |
| POST | `/runs/{id}/webhooks/{delivery_id}/retry` | manager | |

## 4. Playbooks (planned)
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/playbooks` | viewer, or service `playbooks` | `?portal=&form_code=&engine=extension|browser&status=published` |
| GET | `/playbooks/{key}` | viewer, or service `playbooks` | versions list |
| GET | `/playbooks/{key}/versions/{version}` | viewer, or service `playbooks` | body + sha256 |
| POST | `/playbooks` | admin | new playbook (or copy from a version) |
| PUT | `/playbooks/{key}/draft` | admin | save draft version; returns lint report |
| POST | `/playbooks/{key}/lint` | admin | lint without saving |
| POST | `/playbooks/{key}/versions/{version}/test` | admin | run against an uploaded HTML snapshot, no live portal |
| POST | `/playbooks/{key}/versions/{version}/publish` | admin | 422 `playbook_invalid` |
| POST | `/playbooks/{key}/versions/{version}/review` | admin | sets `reviewed` |
| POST | `/playbooks/{key}/versions/{version}/retire` | admin | |

## 5. Portals, connections, service (planned)
| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/portals` | viewer | with the extension's declared permissions |
| PATCH | `/portals/{key}` | admin | enable/disable for the tenant, pacing within 1000-3000 ms |
| GET | `/connections` | admin | source connections and status |
| POST | `/connections/{app_key}/test` | admin | |
| POST | `/service/run-requests` | service `runs` | calling app asks for a portal fill |
| POST | `/events/party` | service `events` | PracHub party webhooks |

### Results webhook (sent by PracAgent)
`POST <calling app>/api/events/pracsi`, header `X-Prac-Service-Key` (the key the calling app issued to `pracagent`),
`X-Prac-Tenant`, body:
```json
{"event_id": "uuid", "occurred_at": "2026-10-30T09:12:44Z", "app_key": "pracagent", "type": "run.completed",
 "run": {"id": "uuid", "run_no": "PA/2026-27/00017", "status": "completed_with_manual_steps"},
 "source_ref": {"filing_id": "uuid"}, "form_code": "INC-22", "portal": "mca",
 "results": {"srn": "AB1234567", "challan_no": "AB1234567", "amount_paid": "600.00", "ack_no": null},
 "files": [{"artifact_id": "uuid", "kind": "acknowledgement", "sha256": "..."}]}
```

## 6. Extension messages (internal, planned)
| From -> to | Type | Payload |
|---|---|---|
| panel -> worker | `ping` | built in scaffold |
| console page -> worker (external) | `pair` | `{token, expires_at, api_base}` |
| panel -> worker | `run.start`, `step.run`, `step.retry`, `step.done_by_hand`, `human.continue`, `run.abandon` | ids only |
| worker -> content | `exec.step` | one step + values for that step (PII revealed just in time) |
| panel -> content | `exec.login` | `{origin, fields: login.fields, username, password, pacing}` for one fill (D-22); reply `{ok, error?}`, never the values |
| content -> worker | `exec.result` | `{field_outcomes, selector_hits, read_values, error}`; never echoes PII values |
| content -> worker | `page.state` | URL path, page signature match, for resume |
