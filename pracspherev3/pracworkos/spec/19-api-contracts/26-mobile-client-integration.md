# Mobile Client Integration

## Stack

- React Native
- Expo
- TypeScript
- TanStack Query
- generated/shared API client

## Requirements

Mobile client should support:

- secure token/session storage,
- network retry policy,
- offline-aware UI,
- upload/camera flows,
- push deep links,
- request cancellation,
- app version headers.

## Offline

Offline mutations require explicit design.

Do not queue arbitrary sensitive business actions silently.

## Acceptance Criteria

- mobile shares API types,
- auth is securely stored,
- retries distinguish safe vs unsafe operations,
- offline behavior is explicit.
