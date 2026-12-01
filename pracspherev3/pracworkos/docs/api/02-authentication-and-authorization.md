# API Authentication & Authorization

## Request Context

Authenticated API requests should establish:

- current identity,
- current session,
- effective workspace context where applicable,
- request/correlation ID.

## Authorization

API endpoints must authorize actions before returning protected data or applying changes.

## Common Responses

Typical outcomes include:

- 401 Unauthenticated
- 403 Forbidden
- 404 Not Found where existence should not be disclosed
- 409 Conflict for incompatible state or assignment conflicts

## Problem Details

Errors should use a consistent structured problem-details format.
