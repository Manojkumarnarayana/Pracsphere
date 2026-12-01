# Generated TypeScript Client

## Purpose

Web and mobile should consume the same generated API types/client where practical.

## Location

Recommended shared package:

```text
packages/api-client/
```

Potential contents:

```text
src/generated/
src/client/
src/auth/
src/errors/
src/index.ts
```

## Generation

Generated files should not be manually edited.

Custom wrappers belong outside generated output.

## Features

Client should support:

- base URL,
- auth injection,
- request ID/correlation support,
- typed request/response,
- structured error decoding,
- cancellation/AbortSignal,
- upload/download helpers.

## Acceptance Criteria

- client is generated from OpenAPI,
- web/mobile share contract types,
- generated code is isolated,
- custom behavior does not modify generated files.
