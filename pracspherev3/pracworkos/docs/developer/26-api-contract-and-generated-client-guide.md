# API Contract & Generated Client Developer Guide

## Export OpenAPI

From `backend`:

```powershell
python scripts/export_openapi.py
```

This writes:

`backend/openapi.json`

## Generate the TypeScript schema

From repository root:

```powershell
pnpm --dir packages/api-client generate
```

Then validate:

```powershell
pnpm --dir packages/api-client typecheck
```

## Baseline the contract

Create or intentionally replace the baseline:

```powershell
cd backend
python scripts/check_openapi_contract.py --update-baseline
```

Normal compatibility check:

```powershell
python scripts/check_openapi_contract.py
```

Do not update the baseline merely to make a breaking change pass CI.

Review the compatibility impact first.

## Stable operation IDs

New important endpoints should use explicit stable `operation_id` values.

Operation IDs are client-contract identifiers.

Renaming a Python function should not unintentionally rename a public operation.

## Problem Details

Clients should branch on stable `code`, not human-readable `detail`.

Use the existing backend `AppError` mechanism for application errors.

## Idempotent mutation pattern

For a mutation that supports `Idempotency-Key`:

1. require/authenticate the principal,
2. hash method + stable route key + request body,
3. claim the idempotency row,
4. replay a completed prior result when returned,
5. run the canonical mutation,
6. persist the bounded response,
7. commit atomically.

Never use a client-supplied idempotency key as authorization.

## Concurrency pattern

For a versioned record:

```python
etag = version_etag(record.version)
```

On PATCH/PUT/DELETE:

```python
require_if_match(
    if_match_header,
    current_version=record.version,
)
```

A stale write returns a precondition failure rather than silently overwriting another update.

## Cursor pagination

Use a deterministic ordered keyset such as:

- created_at + id,
- due_at + id,
- sequence + id.

Encode only continuation values.

Never encode permissions or trust the cursor as an authorization decision.

## Bulk operations

Register named domain handlers.

Example concept:

```python
bulk_operation_registry.register(
    BulkOperationDefinition(
        key="office.task.update-status",
        handler=update_task_status,
    )
)
```

The handler must call canonical services/repositories according to the owning domain rules.

## Async jobs

Register a named job handler:

```python
async_job_registry.register(
    AsyncJobDefinition(
        key="documents.export-bundle",
        handler=export_bundle,
    )
)
```

Queue only registered types.

The handler must be idempotent because retries are expected.

## Web integration

Use:

`frontend/web/src/lib/generated-api-client.ts`

and supply the current access token from the existing in-memory session/auth layer.

## Mobile integration

Use:

`frontend/app/src/lib/generated-api-client.ts`

and supply the current token from the mobile secure/session layer.

The shared client must not become a second authentication store.
