# Search, Command Palette & Discovery Implementation Architecture

PW-023 implements the Search and Discovery runtime defined by SPEC-022.

## Search Documents

`search_documents` is a derived projection.

It is not a canonical business record and must never become the source of truth for:

- titles,
- status,
- permissions,
- record lifecycle,
- sensitive previews.

A search document contains normalized candidate-generation data:

- record type / ID,
- workspace / owner context,
- indexed title/subtitle/body preview,
- status,
- source,
- sensitivity,
- search text,
- tags,
- source update time,
- index time.

## Permission-safe result rule

Search uses the PostgreSQL projection only to find candidate IDs.

Before a result is returned:

1. the candidate record type is looked up,
2. the owning domain Global Reference resolver is called,
3. the resolver applies current authorization,
4. inaccessible/unresolved records are dropped,
5. the visible title/status/route/preview comes from the resolver.

The Search service never returns the indexed title/body directly as authoritative UI content.

This prevents a stale search document from becoming a permission bypass.

## PostgreSQL-first search

The initial implementation uses PostgreSQL:

- `to_tsvector('simple', searchable_text)`,
- `websearch_to_tsquery('simple', query)`,
- GIN expression index,
- bounded `ILIKE` fallback for partial text,
- candidate over-fetch followed by permission filtering.

This avoids introducing a second search infrastructure before scale requires it.

## Search indexing hooks

Canonical domain services can use:

- `queue_search_index(...)`
- `upsert_projection(...)`
- `delete_projection(...)`

`SearchProjectionRegistry` maps a stable record type to its domain-owned projection provider.

The generic Search module does not introspect or mutate arbitrary business tables.

## Durable index jobs

`search_index_jobs` supports:

- UPSERT,
- DELETE,
- pending/running/completed/failed/skipped states,
- attempts,
- error codes,
- `FOR UPDATE SKIP LOCKED` worker claims.

A job with no registered projection provider is marked `SKIPPED`.

The indexer must not guess fields from an unknown domain.

## Saved Searches

Saved Searches are user-owned and contain:

- name,
- query,
- structured filters,
- pin state.

Workspace-scoped filters are authorization checked.

## Search History

Search History is private to the user.

Raw query text is stored only for the user's own history feature.

Operational Search Telemetry stores a SHA-256 query hash rather than raw query text.

Application logs should not log user search text.

## Recent Records

Recent Records store only:

- user,
- stable record type/ID,
- workspace,
- visit count,
- last viewed time.

Suggestions resolve the record again through the owning domain before returning it.

## Command Registry

Commands are stable backend definitions with:

- key,
- label,
- description,
- kind,
- keywords,
- route template,
- allowed workspace types.

Kinds:

- NAVIGATE
- QUICK_CREATE
- ACTION

Quick Create in PW-023 safely navigates to the owning module's canonical creation surface.

It does not implement duplicate generic record creation logic.

## Command execution

Workspace commands require current workspace authorization.

Executing a command records user-specific usage for later frequent-command suggestions.

The backend returns a resolved route; the web client performs navigation.

## Global Palette

The web palette is mounted globally and supports:

- Ctrl/Cmd+K,
- `/` when not typing in an editable field,
- global record search,
- navigation commands,
- workspace-aware Quick Create commands,
- recent record suggestions,
- frequent commands,
- sensitive/permission-safe result behavior.

## Current indexing rollout

The Search infrastructure is production-shaped, but each canonical domain still owns its projection provider and event hook.

Until a record type registers and feeds a Search projection, it will not appear in full-text record results.

Commands, saved searches, history, recent/frequent discovery, and permission-safe result resolution are already available.

PW-024 event-driven infrastructure can consume domain events to drive these queue hooks consistently.
