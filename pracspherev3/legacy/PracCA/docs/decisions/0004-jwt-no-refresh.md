# ADR-0004: JWT in localStorage / SecureStore; no refresh-token flow

## Context

Staff CRM, portal, and mobile need simple bearer auth against the Go API. A refresh-token rotation system was not implemented.

## Decision

- Staff web: JWT in **`localStorage`** (Authorization bearer).
- Mobile (`pracca`): JWT in **SecureStore**.
- Portal: separate portal JWT (`client_portal_access`).
- **No refresh-token endpoint or rotation** — expiry forces re-login.
- Login / forgot-password are IP rate-limited.

## Consequences

- XSS on the staff SPA can steal tokens — treat CSP/hardening as important (`docs/operations/security.md`).
- Mobile and web must handle 401 by ending the session.
- Security Center session revoke is **not** checked by JWT middleware yet (ADR-0006).
