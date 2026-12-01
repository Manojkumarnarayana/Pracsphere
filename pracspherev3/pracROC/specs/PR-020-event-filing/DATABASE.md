# PR-020-event-filing — DATABASE.md

## 1. Purpose

This document describes the database schema of **PR-020 — Event-Based Filings**: the tables, columns, keys, indexes and integrity rules as declared in the SQLAlchemy models and in migration `backend/migrations/versions/0020_event_filing.py`, and the gaps against the target design.

It reflects a static review of the working tree on 2026-10-03. The migration was not applied in this review.

---

## 2. Tables

| Table | Model | Purpose |
| --- | --- | --- |
| `event_filing_workspaces` | `EventFilingWorkspace` in `backend/app/models/event_filing_workspace.py` | One row per regulatory event of an entity |
| `event_filing_checklist_items` | `EventFilingChecklistItem` in `backend/app/models/event_filing_checklist_item.py` | Preparation steps of a workspace |
| `event_filing_history` | `EventFilingHistory` in `backend/app/models/event_filing_history.py` | Activity log of a workspace |

All rows are tenant scoped: each table has a non-null, indexed `tenant_id`.

All three models use `TimestampMixin` (`backend/app/models/base.py`), which adds `created_at` and `updated_at` (`DateTime(timezone=True)`, non-null, Python-side default `datetime.utcnow`, `updated_at` refreshed on update). The migration declares these two columns without a server default, and `id` without a server default; values are supplied by the ORM (`default=uuid.uuid4`).

---

## 3. `event_filing_workspaces`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key; ORM default `uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ON DELETE CASCADE`; indexed |
| `entity_id` | `UUID` | No | FK `entities.id`, `ON DELETE CASCADE`; indexed |
| `financial_year_id` | `UUID` | Yes | FK `entity_financial_years.id`, `ON DELETE SET NULL`; indexed |
| `compliance_item_id` | `UUID` | Yes | FK `compliance_items.id`, `ON DELETE SET NULL`; indexed |
| `event_type` | `VARCHAR(100)` | No | Free text, stored upper-case by the router |
| `event_category` | `VARCHAR(80)` | No | Free text, stored upper-case by the router |
| `event_date` | `DATE` | No | Date of the corporate event |
| `filing_due_date` | `DATE` | Yes | Caller-supplied |
| `form_code` | `VARCHAR(80)` | Yes | Free text, stored upper-case; not a foreign key |
| `workspace_status` | `VARCHAR(40)` | No | Server default `NOT_STARTED` |
| `readiness_status` | `VARCHAR(40)` | No | Server default `NOT_READY` |
| `related_reference_type` | `VARCHAR(80)` | Yes | Free text |
| `related_reference_id` | `VARCHAR(120)` | Yes | Free text; not a foreign key |
| `notes` | `TEXT` | Yes | |
| `created_at` | `TIMESTAMPTZ` | No | ORM default |
| `updated_at` | `TIMESTAMPTZ` | No | ORM default / on update |

Indexes: `ix_event_filing_workspaces_tenant_id`, `ix_event_filing_workspaces_entity_id`, `ix_event_filing_workspaces_financial_year_id`, `ix_event_filing_workspaces_compliance_item_id`.

---

## 4. `event_filing_checklist_items`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key; ORM default `uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ON DELETE CASCADE`; indexed |
| `workspace_id` | `UUID` | No | FK `event_filing_workspaces.id`, `ON DELETE CASCADE`; indexed |
| `code` | `VARCHAR(100)` | No | Stored upper-case; not unique |
| `title` | `VARCHAR(240)` | No | |
| `category` | `VARCHAR(80)` | No | Stored upper-case |
| `sort_order` | `INTEGER` | No | Server default `0` |
| `required` | `BOOLEAN` | No | Server default `true` |
| `completed` | `BOOLEAN` | No | Server default `false` |
| `status` | `VARCHAR(40)` | No | Server default `PENDING` |
| `related_reference_type` | `VARCHAR(80)` | Yes | Free text |
| `related_reference_id` | `VARCHAR(120)` | Yes | Free text; not a foreign key |
| `notes` | `TEXT` | Yes | |
| `created_at` | `TIMESTAMPTZ` | No | ORM default |
| `updated_at` | `TIMESTAMPTZ` | No | ORM default / on update |

Indexes: `ix_event_filing_checklist_items_tenant_id`, `ix_event_filing_checklist_items_workspace_id`.

---

## 5. `event_filing_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key; ORM default `uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ON DELETE CASCADE`; indexed |
| `workspace_id` | `UUID` | No | FK `event_filing_workspaces.id`, `ON DELETE CASCADE`; indexed |
| `event_type` | `VARCHAR(80)` | No | History event name (not the corporate event type) |
| `from_status` | `VARCHAR(40)` | Yes | |
| `to_status` | `VARCHAR(40)` | Yes | |
| `event_at` | `TIMESTAMPTZ` | Yes | Caller-supplied on manual rows; null on automatic rows |
| `user_id` | `UUID` | Yes | FK `users.id`, `ON DELETE SET NULL`; **not indexed** |
| `notes` | `TEXT` | Yes | |
| `created_at` | `TIMESTAMPTZ` | No | ORM default; the effective timestamp of automatic rows |
| `updated_at` | `TIMESTAMPTZ` | No | ORM default / on update |

Indexes: `ix_event_filing_history_tenant_id`, `ix_event_filing_history_workspace_id`.

Note the name collision: `event_filing_history.event_type` holds values such as `WORKSPACE_CREATED`, while `event_filing_workspaces.event_type` holds the corporate event (for example `DIRECTOR_APPOINTMENT`).

---

## 6. Keys and Relationships

```text
tenants ──< event_filing_workspaces >── entities
                 │   │
                 │   ├── entity_financial_years   (SET NULL)
                 │   └── compliance_items         (SET NULL)
                 │
                 ├──< event_filing_checklist_items   (CASCADE)
                 ├──< event_filing_history >── users (SET NULL)
                 │
                 ├──< filing_register.event_filing_workspace_id            (SET NULL, PR-021)
                 └──< share_capital_transactions.event_filing_workspace_id (SET NULL, PR-027)
```

| Constraint | Detail |
| --- | --- |
| Primary keys | `id` on each table, declared with `primary_key=True` on the column |
| Foreign keys | Declared with `sa.ForeignKeyConstraint` and no explicit name in the migration; the generated names were not inspected in a database in this review |
| Unique constraints | None |
| Check constraints | None |
| Composite indexes | None |

Inbound references from later migrations: `0021_filing_register.py` (`filing_register.event_filing_workspace_id`, index `ix_filing_register_event_filing_workspace_id`) and `0027_share_capital.py` (`share_capital_transactions.event_filing_workspace_id`, no index — reported as `INDEX_COVERAGE` in `docs/audits/pr055-database-integrity.md`).

No ORM `relationship()` is declared on any of the three models; the router joins by explicit `select()` filters.

---

## 7. Tenant Isolation

- `tenant_id` is present, non-null and indexed on all three tables.
- Child tables repeat `tenant_id` rather than deriving it through the workspace; the router sets it from `context.tenant.id` on every insert and filters on it in every query.
- The database does not enforce that a checklist item or history row has the same `tenant_id` as its workspace, nor that the workspace's `financial_year_id` / `compliance_item_id` belong to the same tenant and entity. That consistency rests on application code (`validate_links()`, called on create only).
- PostgreSQL row-level security is not used.

---

## 8. Status and Enumerated Values

No database enum or check constraint exists. Defaults and values found in code:

| Column | Default | Other values referenced in code |
| --- | --- | --- |
| `event_filing_workspaces.workspace_status` | `NOT_STARTED` | `FILED`, `COMPLETED`, `APPROVED`, `CANCELLED` (treated as closed by `EventFilingDashboardPage.tsx`; frontend comparisons only). `OVERDUE` is a display value computed in the browser, never stored |
| `event_filing_workspaces.readiness_status` | `NOT_READY` | `READY` (frontend comparisons only) |
| `event_filing_checklist_items.status` | `PENDING` | `COMPLETED` (written by the PAS-3 workspace checklist toggle in `frontend/src/pages/share-capital/Pas3WorkspacePage.tsx`) |
| `event_filing_history.event_type` | — | `WORKSPACE_CREATED`, `WORKSPACE_STATUS_CHANGED` |

---

## 9. History Table

`event_filing_history` is this module's own activity log; there is no central audit-log table or service (`backend/app/audit/*` are placeholders). Rows are inserted by the router and never updated or deleted through the API. The table has an `updated_at` column and no database-level protection against update or delete.

---

## 10. Integrity Gaps

1. **No unique constraint** on (`tenant_id`, `workspace_id`, `code`) for checklist items; duplicates are possible. Proposed: unique index `uq_event_filing_checklist_items_workspace_code` — Planned.
2. **No duplicate-event guard** on workspaces (same entity, event type, event date, form code). Proposed as an application-level warning rather than a hard constraint — Planned.
3. **Free-text statuses.** Proposed: check constraints or lookup tables once the status vocabulary is fixed — Planned.
4. **`event_filing_history.user_id` has no index** (reported as `LOW - INDEX_COVERAGE` in `docs/audits/pr055-database-integrity.md`).
5. **No composite index** for the main list query (`tenant_id`, `event_date`) or for due-date dashboards (`tenant_id`, `filing_due_date`, `workspace_status`) — Planned.
6. **`form_code` is not a foreign key** to `mca_form_definitions`; the form version that applied is not stored.
7. **`related_reference_id` is a string**, so links to directors, resolutions, charges or documents are not referentially checked.
8. **No assignment columns** (responsible user, reviewer, signatory) and no risk field, all of which the mock screen shows — Planned.
9. **No check that `filing_due_date` ≥ `event_date`.**
10. **Cross-row tenant consistency** is not enforced by the database (section 7).
11. **Timestamps use `datetime.utcnow`** (naive) into `TIMESTAMPTZ` columns; there is no server default, so rows inserted outside the ORM would fail the `NOT NULL` constraint.

---

## 11. Retention and Immutability

- Deleting a tenant or an entity cascades to its workspaces, and from there to checklist items and history. For compliance records this is a risk: the target is to block or soft-delete entities that have filing history — Planned.
- Deleting a financial year or compliance item nulls the link and keeps the workspace.
- Deleting a user nulls `event_filing_history.user_id`; the row remains but loses its actor.
- No filing evidence (forms, challans, acknowledgements) is stored in these tables; evidence immutability is owned by PR-013, PR-021 and PR-022.
- Target: history rows are append-only at the database level (no `UPDATE` / `DELETE` grant or a trigger), and each workspace records the compliance-rule version and form-definition version used to derive its form and due date — Planned.

---

## 12. Addendum A: Work Order and Playbook Tables (v1 built, migration 0061)

Status: **Built (v1)** in migration `0061_event_filing_work_orders` (single head, revises `0060_operational_plugin`). Context in [SPEC.md](SPEC.md) section 14.

v1 simplifications agreed 2026-10-05: playbooks live **in code** (`app/services/event_filing/playbooks.py`, versioned), so there are no `event_playbooks` or `event_playbook_steps` tables; there is **no approvals table**, the review decision is held on the workspace (`approved_by_id`, `approved_at`) and in `event_filing_history` and the audit log.

### 12.1 New table (Built)

| Table | Purpose | Key columns |
| --- | --- | --- |
| `event_filing_documents` | Every generated, uploaded or external document of a work order | `id`, `tenant_id`, `workspace_id`, `checklist_item_id` (set null), `folder` (`APPROVALS`/`DRAFTS`/`SIGNED`), `kind` (`GENERATED`/`SIGNED_COPY`/`EXTERNAL_APPROVAL`/`ACKNOWLEDGEMENT`), `template_code`, `template_version`, `title`, `version_no`, `status` (`DRAFT`/`PRINTED`/`SIGNED`/`SUPERSEDED`), `signs_document_id` (self FK), `document_id` (documents module, nullable), `merge_values` (JSON), `rendered_text`, `checksum` (SHA-256), `created_by_id`, `created_at`, `updated_at` |

Indexes: `tenant_id`, `workspace_id`, `checklist_item_id`.

### 12.2 Columns added to existing tables (Built)

| Table | Column | Notes |
| --- | --- | --- |
| `event_filing_workspaces` | `playbook_code`, `playbook_version` | Snapshot of the playbook used; null on ordinary workspaces |
| `event_filing_workspaces` | `client_id`, `client_engagement_id` | FK `clients` / `client_engagements`, set null; engagement optional; tenant and client checked in the handler |
| `event_filing_workspaces` | `assigned_user_id`, `reviewer_user_id` | FK `users`, set null; must be active tenant members |
| `event_filing_workspaces` | `inputs` (JSON, default `{}`) | Job inputs entered once; feed the merge |
| `event_filing_workspaces` | `approved_by_id`, `approved_at` | Set by the reviewer's APPROVE, cleared by REQUEST_CHANGES |
| `event_filing_checklist_items` | `step_code`, `step_type`, `guidance`, `depends_on_code`, `template_codes` (JSON), `form_code`, `folder` | Copied from the playbook step; null on ordinary checklist rows |
| `event_filing_checklist_items` | `enabled` (default true) | Evaluated from the job inputs (`enable_when_input`) |
| `event_filing_checklist_items` | `work_task_id` | FK `work_tasks`, set null; the My Work task of the step |
| `event_filing_checklist_items` | `completed_by_id`, `completed_at` | Who finished the step |

All new columns are nullable or defaulted, so existing workspaces keep working.

### 12.3 Rules (Built)

- `event_filing_documents` rows are append-only: regenerating a draft inserts a new row (next `version_no`) and marks the earlier ones of that template `SUPERSEDED`; a signed draft is marked `SIGNED` and linked from its signed copy. No endpoint updates `rendered_text`, `merge_values` or `checksum`, and none deletes a row. Uploaded files are stored through the documents module (a `documents` row plus version); the work order only references them.
- Every new row carries `tenant_id`; every reference to another tenant-owned table is validated in the handler.
- Status columns follow the vocabularies in SPEC section 14.3 and 14.4.

### 12.4 Planned (not built)

`event_playbooks`, `event_playbook_steps` (tenant-editable playbooks), `event_filing_approvals` (separate approval records) and the index `(tenant_id, assigned_user_id, workspace_status)` for My Work. Tenant-specific playbooks are a follow-up (OQ-WO-4).
