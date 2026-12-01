# PR-038-billing — DATABASE.md

## 1. Purpose

Schema of the four billing tables as defined by the SQLAlchemy models in `backend/app/models/` and
created by `backend/migrations/versions/0038_billing.py`, with keys, indexes, tenant isolation, status
vocabulary and integrity gaps. Verified against the working tree on 2026-10-03; no database was inspected.

---

## 2. Table list

| Table | Model file | Class | Rows represent |
| --- | --- | --- | --- |
| `billing_invoices` | `backend/app/models/billing_invoice.py` | `BillingInvoice` | One invoice per tenant / number |
| `billing_invoice_lines` | `backend/app/models/billing_invoice_line.py` | `BillingInvoiceLine` | Service / fee lines of an invoice |
| `billing_payments` | `backend/app/models/billing_payment.py` | `BillingPayment` | Receipts against an invoice |
| `billing_history` | `backend/app/models/billing_history.py` | `BillingHistory` | Event log per invoice |

`backend/app/models/billing.py` is a one-line legacy scaffold and defines no table. All four classes mix in
`TimestampMixin` from `backend/app/models/base.py` (`created_at`, `updated_at`, `DateTime(timezone=True)`,
Python default `datetime.utcnow`; the migration adds `server_default now()`).

---

## 3. `billing_invoices`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK, `uuid4` |
| `tenant_id` | UUID | no | FK `tenants.id` ON DELETE CASCADE, indexed |
| `entity_id` | UUID | yes | FK `entities.id` ON DELETE SET NULL, indexed |
| `invoice_number` | varchar(100) | no | upper-cased by the router; unique per tenant |
| `invoice_type` | varchar(60) | no | `SERVICE` (server_default) |
| `client_reference_type` | varchar(80) | yes | free text |
| `client_reference_id` | varchar(180) | yes | free text, no FK |
| `bill_to_name` | varchar(280) | no | |
| `bill_to_gstin` | varchar(30) | yes | no format check |
| `bill_to_email` | varchar(240) | yes | |
| `bill_to_address` | text | yes | |
| `issue_date` | date | yes | |
| `due_date` | date | yes | indexed |
| `currency` | varchar(10) | no | `INR` |
| `subtotal` | numeric(18,2) | no | `0` |
| `tax_amount` | numeric(18,2) | no | `0` |
| `total_amount` | numeric(18,2) | no | `0` |
| `amount_paid` | numeric(18,2) | no | `0` |
| `balance_due` | numeric(18,2) | no | `0` |
| `status` | varchar(40) | no | `DRAFT`, indexed |
| `document_reference` | varchar(180) | yes | string pointer, no FK to documents |
| `external_reference` | varchar(180) | yes | |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Constraints: `pk_billing_invoices`; `uq_billing_invoice_tenant_number (tenant_id, invoice_number)` (declared
in both model and migration); FKs `tenant_id → tenants.id` CASCADE, `entity_id → entities.id` SET NULL.
Indexes (migration names): `ix_billing_invoices_tenant_id`, `ix_billing_invoices_entity_id`,
`ix_billing_invoices_status`, `ix_billing_invoices_due_date`.

---

## 4. `billing_invoice_lines`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE, indexed |
| `invoice_id` | UUID | no | FK `billing_invoices.id` CASCADE, indexed |
| `service_code` | varchar(100) | yes | free text |
| `description` | varchar(320) | no | |
| `quantity` | numeric(12,3) | no | `1` |
| `unit_rate` | numeric(18,2) | no | `0` |
| `taxable_amount` | numeric(18,2) | no | `0` |
| `tax_rate` | numeric(8,4) | no | `0` (percentage as sent; no convention enforced) |
| `tax_amount` | numeric(18,2) | no | `0` |
| `total_amount` | numeric(18,2) | no | `0` |
| `sort_order` | integer | no | `0` |
| `reference_type` | varchar(80) | yes | |
| `reference_id` | varchar(180) | yes | |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_billing_invoice_lines_tenant_id`, `ix_billing_invoice_lines_invoice_id`. No unique constraint
on `(invoice_id, sort_order)`.

---

## 5. `billing_payments`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE, indexed |
| `invoice_id` | UUID | no | FK `billing_invoices.id` CASCADE, indexed |
| `payment_reference` | varchar(160) | yes | not unique |
| `payment_date` | date | yes | |
| `amount` | numeric(18,2) | no | `0` |
| `currency` | varchar(10) | no | `INR` |
| `payment_method` | varchar(80) | yes | upper-cased by router |
| `bank_reference` | varchar(180) | yes | |
| `status` | varchar(40) | no | `PENDING`, indexed |
| `external_reference` | varchar(180) | yes | |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_billing_payments_tenant_id`, `ix_billing_payments_invoice_id`, `ix_billing_payments_status`.

---

## 6. `billing_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | UUID | no | PK |
| `tenant_id` | UUID | no | FK `tenants.id` CASCADE, indexed |
| `invoice_id` | UUID | no | FK `billing_invoices.id` CASCADE, indexed |
| `event_type` | varchar(80) | no | `INVOICE_CREATED`, `INVOICE_STATUS_CHANGED`, `PAYMENT_RECORDED`, or manual |
| `from_status` | varchar(40) | yes | |
| `to_status` | varchar(40) | yes | |
| `event_at` | timestamptz | yes | NULL for rows the router writes automatically |
| `related_reference_type` | varchar(80) | yes | `INVOICE_NUMBER` or `PAYMENT` for automatic rows |
| `related_reference_id` | varchar(180) | yes | invoice number or payment id (string) |
| `notes` | text | yes | |
| `created_at`, `updated_at` | timestamptz | no | `now()` |

Indexes: `ix_billing_history_tenant_id`, `ix_billing_history_invoice_id`. No actor column.

---

## 7. Tenant isolation

`tenant_id` is present, NOT NULL, FK-cascaded and indexed on all four tables. Child tables duplicate the
tenant id rather than relying on the invoice's, and every router query filters on it. Deleting a tenant
cascades to all billing rows; deleting an entity nulls `entity_id` but keeps the invoice.

---

## 8. Status and enum values

No PostgreSQL enum or CHECK constraint exists. Values seen in code: invoice `DRAFT`, `PART_PAID`, `PAID`,
`CANCELLED` (router), `ISSUED`, `OVERDUE` (frontend / reports); payment `PENDING`, `RECEIVED`; invoice type
`SERVICE`. The original stub's full vocabulary (`ISSUED`, `OVERDUE`, payment `FAILED`, `REFUNDED`, `CANCELLED`)
is the target and should be enforced by a CHECK constraint in a later migration.

---

## 9. History tables

`billing_history` is the only history table; it is append-only by convention (no update or delete route)
but nothing at the database level prevents updates. It records status transitions and payment events, not
field-level deltas.

---

## 10. Integrity gaps

1. Model / migration drift: the models declare `index=True` only on `tenant_id`, `entity_id` and `invoice_id`;
   the migration also creates `ix_billing_invoices_status`, `ix_billing_invoices_due_date` and
   `ix_billing_payments_status`. Autogenerate would propose dropping them. Add `index=True` to the models.
2. No CHECK constraints: negative amounts, zero quantity and `total != subtotal + tax` are accepted.
3. `client_reference_id` and `document_reference` are free text, not FKs to `clients` or document tables.
4. Status columns are free text (see §8).
5. `created_at` uses a naive `datetime.utcnow` Python default on a timezone-aware column (platform-wide pattern).
6. No `(tenant_id, status)` or `(tenant_id, due_date)` composite index; the dashboard query filters on tenant and
   orders by `issue_date`, which has no index.
7. No actor / `user_id` on `billing_history`; no `event_at` default.

---

## 11. Retention and immutability

Invoices are financial records; the target is no hard delete after `ISSUED` (no delete route exists today,
so this holds by omission), append-only history, and `CANCELLED` instead of deletion. Payment rows should be
immutable once `RECEIVED`; today nothing prevents a future PATCH route from editing them. Retention period
for issued invoices should follow the tenant's statutory bookkeeping requirement and be configurable; no
retention logic exists.
