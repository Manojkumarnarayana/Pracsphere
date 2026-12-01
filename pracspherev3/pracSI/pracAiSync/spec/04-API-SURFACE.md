# 04 - API surface

All routes under `/api`. Full generated table: `docs/api-reference.md`. Errors: `{"detail": {"code", "message"}}`.

## 1. Platform (from `_apptemplate`)
`GET /health`, `GET /manifest`, `POST /auth/exchange|refresh|logout`, `GET /auth/me`, `GET /audit` (Mg), `GET /launcher`.

## 2. Overview and systems (PracAuth)
| Method | Path | Level | Notes |
|---|---|---|---|
| GET | `/overview` | V | counts + which integrations are configured |
| GET | `/nodes`, `/nodes/{id}` | V | with effective channels, stale, skills_up_to_date |
| POST | `/nodes` | A | 201 `{node, key, setup}`; 409 `duplicate_name` |
| PATCH | `/nodes/{id}` | A | NOD-06 |
| POST | `/nodes/{id}/rotate-key` | A | key shown once |
| POST | `/nodes/{id}/revoke` | A | `{note}` |

## 3. Skills and proposals
| Method | Path | Level | Notes |
|---|---|---|---|
| GET | `/skills/snapshot`, `/skills`, `/skills/groups` | V | |
| POST | `/skills/rescan` | Mg | 503 `skills_root_missing` |
| GET | `/proposals?status=` | Mg | |
| GET | `/proposals/{id}/diff`, `/proposals/{id}/content` | Mg | |
| POST | `/proposals/{id}/accept`, `/reject` | Mg | 409 `already_decided`, `stale_base` |

## 4. Runs and relay
| Method | Path | Level | Notes |
|---|---|---|---|
| GET | `/runs?node_id=&status=` | V | |
| POST | `/runs/{id}/steps/{key}/retry` | Mg | RUN-04 |
| POST | `/runs/{id}/steps/{key}/mark-done` | Mg | `{note}` |
| GET | `/relay` | Mg | counts only |
| POST | `/relay/flush` | Mg | `{sent, failed, purged}`; forwarding and retention purge restricted to the signed-in manager's tenant |

## 5. Connected system (`X-Prac-Node-Key`)
| Method | Path | Notes |
|---|---|---|
| POST | `/node/heartbeat` | `{cli_version, os, host, targets}` |
| GET | `/node/plan` | channels, skills plan, spaces, vault flags, actions (`purge_vault_directory`, `redo:<channel>`) |
| GET | `/node/skills/blobs/{sha256}` | only blobs in this system's plan |
| POST | `/node/skills/proposals` | `{skill, rel_path, base_sha256, content_b64, note}` |
| POST | `/node/runs` | opens the checklist |
| POST | `/node/runs/{id}/steps/{key}` | `{state, detail, counts, conflicts, applied_hash}` |
| POST | `/node/mem/events` | batch <= 100; 202 `{accepted, duplicates, defaulted_class}` |
| GET | `/node/mem/context` | `{text, spaces, ceiling}`; 503 `pracmem_not_configured|pracmem_unavailable` |
| GET | `/node/vault/directory` | `{items, masks, owner_subject, fetched_at}`; 410 `owner_access_revoked` |

401 `invalid_node_key`, 403 `node_revoked`, 403 `channel_off`.

## 6. Service
| Method | Path | Scope | Notes |
|---|---|---|---|
| POST | `/events/vault` | `vault_events` | VLT-05; `{marked}` |

MEM-05/VLT-01: node context and vault-directory upstream calls use the authenticated node tenant, never a request-body tenant or deployment fallback. No HTTP route or response schema was added.
