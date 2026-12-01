# Web Client Integration

## Stack

- React
- Vite
- TypeScript
- TanStack Query
- generated API client

## Query Keys

Query keys should be deterministic and include:

- resource,
- ID or filter object,
- workspace/tenant context where relevant.

## Mutations

After mutation:

- update/invalidate appropriate cache,
- preserve server as source of truth,
- handle 409 conflicts,
- render structured errors.

## Rule

Frontend should not recreate backend authorization/business rules.

## Acceptance Criteria

- TanStack Query integrates with typed client,
- cache keys are stable,
- errors are standardized,
- optimistic UI is used only where safe.
