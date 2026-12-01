# Core Data Model Principles

## Purpose

This specification defines the common data principles that all PracWorkOS modules must follow.

It does not replace module-specific specifications.

## Principles

### 1. Stable Canonical IDs

Every canonical business record must have a stable primary identifier.

IDs must not depend on:

- display names,
- mutable slugs,
- workspace names,
- user-editable titles,
- array position,
- frontend state.

### 2. Backend-Generated Identity

The backend is authoritative for record identity.

Frontend-generated temporary IDs may be used for optimistic UI only and must not become canonical identifiers unless explicitly supported.

### 3. Explicit Ownership

Every record must have one authoritative module/domain owner.

### 4. Explicit Relationships

Important relationships must be stored or derivable explicitly.

Avoid using free-text fields as hidden references to other records.

### 5. Tenant And Workspace Context

Every tenant-scoped record must carry an explicit `organization_id`.

Records that belong to a workspace must additionally carry an explicit `workspace_id`, and the pair must reference the same organization (composite foreign key). See `spec/25-enterprise-tenancy-rbac/19-tenancy-rbac-database-requirements.md`.

### 6. Auditability

Important records must expose enough metadata to determine:

- when created,
- who created,
- when updated,
- who updated,
- lifecycle status,
- archival/deletion state where applicable.

### 7. Time Consistency

Server-side timestamps must use timezone-aware UTC storage.

Clients may display times in user-selected local time zones.

### 8. Soft Delete by Default for Important Records

Where historical traceability matters, prefer archive/soft-delete semantics over destructive deletion.

### 9. Extensibility Without Chaos

Flexible metadata is allowed only for clearly defined extension cases.

Core searchable/reportable fields should remain first-class typed fields.

### 10. Database Constraints Matter

Data integrity must not rely only on frontend validation.

Critical invariants must also be protected by backend validation and appropriate database constraints.
