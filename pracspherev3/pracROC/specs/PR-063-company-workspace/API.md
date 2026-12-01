# PR-063-company-workspace — API.md

## 1. Endpoints

All under `/api/v1`, Bearer token and `X-Tenant-ID` required. Rows are always the caller's own in the active organisation.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/me/preferences?prefix=` | The caller's preferences, optionally filtered by key prefix |
| PUT | `/me/preferences/{key}` | Create or replace one preference; body `{ "value": ... }` |
| DELETE | `/me/preferences/{key}` | Remove one preference (204 even if it did not exist) |

## 2. Keys and values

| Key | Value |
| --- | --- |
| `workspace.focus_mode` | `true` or `false` (strict boolean) |
| `workspace.recent_companies` | `{ "entity_ids": [uuid, ...] }`, at most 10; unknown and other-organisation ids are dropped, duplicates removed |
| `workspace.company.<entityId>` | `{ "last_hash": "#company/<entityId>/...", "tabs": [{ "hash": ..., "title": ... }] }`, at most 12 tabs |

Every `last_hash` and tab `hash` must match `#company/<the same entityId>` followed by an id-only path and an optional `?` query of `[A-Za-z0-9=&_.-]`.

## 3. Responses and errors

| Status | When |
| --- | --- |
| 200 | `{ "key", "value", "updated_at" }` (PUT) or `{ "items": [...] }` (GET) |
| 204 | DELETE |
| 401 | No authenticated user |
| 404 | Key not on the allow-list, or the company in a `workspace.company.<id>` key is not in the caller's organisation |
| 413 | Serialised value over 8 KB |
| 422 | Value fails its schema, a location leaves the company, or `value` is null |

## Related

- [BACKEND.md](BACKEND.md), [SECURITY.md](SECURITY.md)

_Last reviewed: 2026-10-09 (static review of the working tree)._
