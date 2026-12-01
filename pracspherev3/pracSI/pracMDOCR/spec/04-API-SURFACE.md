# 04 - API Surface

All routes are under `/api`. Auth: PracAuth bearer token with grant `app:pracmdocr:<level>` unless marked public
or service. Levels: V = viewer, M = member, Mg = manager, A = admin (higher includes lower). S = service key
(`X-Prac-Service-Key`, scope in brackets) with `X-Prac-Tenant`. Errors use `detail={"code", "message"}`. List
endpoints take `page`, `page_size` (max 100), `sort`, `q`.

Built (first slice, 2026-10-30): "Platform", `GET /api/meta`, and in "Jobs": `POST /api/jobs`, `GET /api/jobs`,
`/summary`, `/{id}`, `/{id}/result`, `/{id}/markdown` (GET, PUT), `/{id}/pages/{n}/image`, `/{id}/cancel`,
`/{id}/steps/{step}/retry`, `/{id}/steps/{step}/mark-done`, `/{id}/export` (md, json); in "Review": `GET/POST
/api/jobs/{id}/fields`, `PATCH .../fields/{fid}`, `.../confirm`, `.../reject`, `.../reveal`, `POST
/api/jobs/{id}/review/complete`; in "Doc types": `GET /api/doc-types`, `GET /{id}`, `POST`, `POST /{id}/copy`,
`PATCH /{id}`. Body shapes: `docs/api-reference.md`. Everything else is planned. Built 2026-10-31 (migration `0003`): `GET /api/review/queue`; "Doc types and rules" (field rules, rule
test, copy, suggestions, promote, dismiss); "Settings, privacy, integrations" (settings, forecast, party jobs, party
purge, integrations, webhook deliveries, resend); `POST/DELETE /api/jobs/{id}/hold`, `DELETE /api/jobs/{id}`; audit
filters plus `GET /api/audit/facets` and `GET /api/audit/export` (CSV). Not built: `rerun`, `PATCH /api/jobs/{id}`,
`format=zip`, batches, `POST /api/events/party`, `/not-in-document` (use `POST .../fields` with
`not_in_document: true`).

## Platform
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/health` | public | `{status, db, ...}`; planned additions: `worker`, `queue_depth`, `oldest_queued_minutes`, `tesseract`, `pracai` |
| GET | `/api/manifest` | public | app manifest (platform contract 3); nav = mocked screens |
| POST | `/api/auth/exchange`, `/api/auth/refresh`, `/api/auth/logout` | public | PracAuth hosted sign-in |
| GET | `/api/auth/me` | V | |
| GET | `/api/audit` | Mg | tenant audit log; filters `action` (comma list, `*`), `actor`, `job`, `party_id`, `date_from`, `date_to` (IST days), `sensitive` |
| GET | `/api/audit/facets`, `/api/audit/export` | Mg | distinct actions and users; CSV of the filtered rows (max 10,000) |
| GET | `/api/meta` | V | data classes, purposes, statuses, step keys, field types, system doc types (built, placeholder) |

## Jobs
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/jobs` | M or S[ocr] | multipart `file` + `data_class`, `purpose`, `party_ids[]`, `doc_type`, `priority`, `batch_id`, `retention_days`, `source_ref`, `callback`, `force`; 201 `{id, job_no, status}`; 422 `purpose_required`, `file_type_not_supported`, `file_too_large`, `pdf_encrypted`; 409 `duplicate` with `duplicate_of` (unless `force`) |
| GET | `/api/jobs` | V | filters per JOB-09 |
| GET | `/api/jobs/summary` | V | counts by status, review queue size, purge due 7 days |
| GET | `/api/jobs/{id}` | V or S[ocr] | job, steps checklist, pages summary; service sees only its own jobs |
| GET | `/api/jobs/{id}/result` | V or S[ocr] | result schema (EXP-03), masked values + tokens |
| GET | `/api/jobs/{id}/markdown` | V | masked by default; `?version=` |
| PUT | `/api/jobs/{id}/markdown` | M | new output version, `source=reviewer` |
| GET | `/api/jobs/{id}/pages/{n}/image` | M | rendered page PNG (contains unmasked data; viewer cannot fetch, Q-12) |
| POST | `/api/jobs/{id}/cancel` | M | `queued`/`running` only; 409 otherwise |
| POST | `/api/jobs/{id}/rerun` | M | `{engine?, doc_type?}` -> new output version |
| POST | `/api/jobs/{id}/steps/{step}/retry` | M | failed or done step; `?page=` for one OCR page |
| POST | `/api/jobs/{id}/steps/{step}/mark-done` | M | `{note}` required; 422 `evidence_missing` with the reason |
| PATCH | `/api/jobs/{id}` | M | `doc_type_id`, `party_ids`, `priority`, `retention_days` (beyond tenant max needs Mg) |
| POST | `/api/jobs/{id}/hold` / `DELETE /api/jobs/{id}/hold` | Mg | legal hold |
| DELETE | `/api/jobs/{id}` | A | purge now; `{reason}` |
| GET | `/api/jobs/{id}/export` | V | `?format=md|json|zip&masked=true`; `masked=false` needs Mg and `reason` |

## Batches
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/batches` | M | defaults |
| GET | `/api/batches`, `/api/batches/{id}` | V | with "n / total done" |
| GET | `/api/batches/{id}/export` | V | ZIP, masked |

## Review
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/review/queue` | M | `?view=mine|all&reason=&doc_type=&q=`; oldest first; reasons per job; `mine` = submitted by someone else |
| GET | `/api/jobs/{id}/fields` | V | masked |
| POST | `/api/jobs/{id}/fields` | M | add missing field `{field_key, value, page_no, bbox}` (value goes to the vault) |
| PATCH | `/api/jobs/{id}/fields/{fid}` | M | correct `{value?, bbox?}`; re-validated; writes `field_corrections` |
| POST | `/api/jobs/{id}/fields/{fid}/confirm` / `/reject` / `/not-in-document` | M | |
| POST | `/api/jobs/{id}/fields/{fid}/reveal` | Mg | `{reason}` -> `{value, expires_in: 60}`; audited here and in pracAI |
| POST | `/api/jobs/{id}/review/complete` | M | 409 `review_incomplete` (lists fields) or `same_user_review` (REV-05) |

## Doc types and rules
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/doc-types` | V | system + tenant |
| POST | `/api/doc-types` | A | new tenant type |
| POST | `/api/doc-types/{id}/copy` | A | customise a system type |
| PATCH | `/api/doc-types/{id}` | A | creates a new version; system types 403 |
| GET | `/api/field-rules` | V | |
| POST / PATCH | `/api/field-rules`, `/api/field-rules/{id}` | A | 422 `pattern_invalid`, `pattern_too_slow` |
| POST | `/api/field-rules/test` | A | `{rule, sample_text}` -> matches (masked), timings |
| GET | `/api/corrections/suggestions` | A | grouped corrections (RUL-04) |
| POST | `/api/corrections/suggestions/{key}/promote` | A | creates a rule or substitution |
| POST | `/api/corrections/suggestions/{key}/dismiss` | A | `{reason}`; the corrections stay recorded |
| POST | `/api/field-rules/{id}/copy` | A | firm copy of a system rule |

## Settings, privacy, integrations
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET / PUT | `/api/settings` | A (GET Mg) | tenant settings (RET-01) |
| GET | `/api/privacy/forecast` | Mg | purge counts 7 / 30 days, holds |
| GET | `/api/privacy/parties/{party_id}/jobs` | Mg | data-principal request listing |
| POST | `/api/privacy/parties/{party_id}/purge` | A | `{reason}`; skips held jobs and reports them |
| GET | `/api/integrations` | A | callers + scopes + key fingerprints (from `SERVICE_KEYS`), webhook targets, pracAI/PracHub health |
| POST / PATCH | `/api/integrations`, `/api/integrations/{id}` | A | webhook targets |
| GET | `/api/webhook-deliveries` | A | last 50 per caller |
| POST | `/api/webhook-deliveries/{id}/resend` | A | new pending delivery, same `event_id`, current target URL |

## Inbound events (service)
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/events/party` | S[events] | PracHub `party.updated|merged`; repeat deliveries harmless |
