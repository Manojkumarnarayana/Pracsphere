# Security Architecture

## Defense in Depth

```text
Identity
  |
  v
Authentication
  |
  v
Session Security
  |
  v
Authorization
  |
  v
Tenant / Workspace Isolation
  |
  v
Domain Service Validation
  |
  v
Database / Storage Controls
  |
  v
Audit / Monitoring
```

## Sensitive Domains

Extra controls apply to:

- Health
- Finance
- Banking
- Legal
- Identity Documents
- Family/Dependants
- Personal Journal

## Tenant Isolation

The tenant boundary is the organization. Controls and their implementation status are listed in `docs/security/90-tenant-isolation-controls.md`; the architecture is in `90-multi-tenancy-architecture.md`.

## Principle

No UI-only control is considered a security boundary.
