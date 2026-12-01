# Database Schema Organization

## Initial Strategy

PracWorkOS may begin with one PostgreSQL database and a primary application schema such as:

```text
public
```

or a project schema such as:

```text
pracworkos
```

The exact physical schema choice must be consistent across environments.

## Domain Ownership

Logical domain ownership still applies even if tables share one PostgreSQL schema.

Examples:

- identity_*
- office_*
- personal_*
- health_*
- finance_*
- banking_*
- legal_*
- family_*
- asset_*
- learning_*
- travel_*
- automation_*
- reporting_*

## Rule

Physical schema layout must not become an excuse for cross-domain mutation.

Services own tables logically.

## Acceptance Criteria

- schema strategy is documented,
- logical ownership is explicit,
- naming avoids collisions,
- cross-domain table access is controlled in application code.
