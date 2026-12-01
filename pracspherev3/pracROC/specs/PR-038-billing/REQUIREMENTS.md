# PR-038-billing — REQUIREMENTS.md

## 1. Purpose

Testable requirements for the billing module, each with its status against the working tree on 2026-10-03.
Module code `BIL`. Status is `Built` (verified by reading the source), `Partial` or `Planned`.

---

## 2. Scope

Covers `backend/app/models/billing_*.py`, `backend/migrations/versions/0038_billing.py`,
`backend/app/schemas/billing.py`, `backend/app/api/v1/billing.py`, `frontend/src/api/billing.ts`,
`frontend/src/pages/billing/*`, the related entries in `frontend/src/App.tsx` and
`frontend/src/app/navigation.ts`, and `backend/tests/test_billing_*.py`.

---

## 3. Database (`REQ-BIL-DB`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-BIL-DB-001 | The system must store invoices in `billing_invoices` with `tenant_id`, optional `entity_id`, `invoice_number`, `invoice_type`, bill-to fields, dates, `currency`, five `Numeric(18, 2)` money columns and `status`. | Built | `backend/app/models/billing_invoice.py` |
| REQ-BIL-DB-002 | `invoice_number` must be unique per tenant. | Built | `uq_billing_invoice_tenant_number` in model and migration |
| REQ-BIL-DB-003 | Invoice lines must be stored in `billing_invoice_lines` with quantity `Numeric(12, 3)`, `tax_rate` `Numeric(8, 4)` and money columns `Numeric(18, 2)`, cascading on invoice delete. | Built | `backend/app/models/billing_invoice_line.py` |
| REQ-BIL-DB-004 | Payments must be stored in `billing_payments` with amount, currency, method, references and `status`, cascading on invoice delete. | Built | `backend/app/models/billing_payment.py` |
| REQ-BIL-DB-005 | Invoice events must be stored in `billing_history` with `event_type`, `from_status`, `to_status`, `event_at`, related reference and notes. | Built | `backend/app/models/billing_history.py` |
| REQ-BIL-DB-006 | Every billing table must carry an indexed `tenant_id` FK to `tenants.id` with `ON DELETE CASCADE`. | Built | all four models; migration `ix_billing_*_tenant_id` |
| REQ-BIL-DB-007 | Money must never be stored or typed as float in this module. | Built | `Decimal` + `Numeric` in models and schemas |
| REQ-BIL-DB-008 | Invoice and payment `status` must be constrained to a fixed vocabulary (CHECK or enum). | Planned | columns are `String(40)` |
| REQ-BIL-DB-009 | Amount columns must be constrained non-negative (`quantity > 0`, `amount >= 0`). | Planned | no CHECK constraints |
| REQ-BIL-DB-010 | History rows must record the acting user (`user_id` FK `users.id`). | Planned | no actor column |
| REQ-BIL-DB-011 | Retainer and package definitions must be first-class tenant tables referenced by invoices. | Planned | no tables |

---

## 4. Backend (`REQ-BIL-BE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-BIL-BE-001 | Creating an invoice must upper-case `invoice_number`, `invoice_type`, `currency` and `status`, validate `entity_id` belongs to the tenant (400 otherwise) and map a duplicate number to 409. | Built | `billing.py:create_invoice` |
| REQ-BIL-BE-002 | Creating an invoice must write an `INVOICE_CREATED` history row with `to_status` and `related_reference_id = invoice_number`. | Built | `billing.py:create_invoice` |
| REQ-BIL-BE-003 | Updating an invoice must write `INVOICE_STATUS_CHANGED` with `from_status` / `to_status` whenever `status` changes. | Built | `billing.py:update_invoice` |
| REQ-BIL-BE-004 | A payment recorded with `apply_to_invoice=true` and status `RECEIVED` must add to `amount_paid`, subtract from `balance_due`, set `PAID` when balance is zero or below else `PART_PAID`, and write history, atomically. | Built | `billing.py:create_invoice_payment`; `test_billing_slice_payments.py` |
| REQ-BIL-BE-005 | A settling payment must be rejected with 400 when the invoice is `CANCELLED`, the amount is not positive, or the amount exceeds `balance_due`. | Built | `billing.py:create_invoice_payment` |
| REQ-BIL-BE-006 | Payments with any other status, or without the flag, must be recorded without changing the invoice. | Built | `billing.py` (`settles` false path) |
| REQ-BIL-BE-007 | The server must compute line `taxable_amount = quantity * unit_rate`, `tax_amount = taxable * tax_rate`, `total_amount`, and roll lines up into invoice `subtotal` / `tax_amount` / `total_amount` / `balance_due`. | Planned | amounts stored as submitted |
| REQ-BIL-BE-008 | The server must reject an invoice whose `total_amount != subtotal + tax_amount` or `balance_due != total_amount - amount_paid`. | Planned | no check |
| REQ-BIL-BE-009 | Invoice status transitions must follow a table (`DRAFT→ISSUED|CANCELLED`, `ISSUED→PART_PAID|PAID|OVERDUE|CANCELLED`, `PART_PAID→PAID|OVERDUE`, `OVERDUE→PART_PAID|PAID|CANCELLED`); others return 400. | Planned | any string accepted |
| REQ-BIL-BE-010 | `OVERDUE` must be derived when `due_date < today` and `balance_due > 0` for `ISSUED` / `PART_PAID` invoices. | Planned | not derived |
| REQ-BIL-BE-011 | Invoice numbers must be allocated from a tenant series (prefix + financial year + sequence) when the caller omits them. | Planned | caller must supply |
| REQ-BIL-BE-012 | GST bills must carry a tax breakdown (CGST / SGST or IGST, SAC per line) computed from versioned tenant billing rules; non-GST bills must carry zero tax. | Planned | free-text `invoice_type` |
| REQ-BIL-BE-013 | Lines must carry a fee category (`PROFESSIONAL`, `GOVERNMENT`, `ADDITIONAL`) and government-fee lines a pass-through flag. | Planned | only `service_code` |
| REQ-BIL-BE-014 | `PATCH` must not change `amount_paid` / `balance_due` directly once a payment exists. | Planned | all five money fields patchable |

---

## 5. API (`REQ-BIL-API`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-BIL-API-001 | The router must expose the 12 routes listed in `API.md` under `/api/v1/billing` with tag `billing`. | Built | `billing.py`; `router.py:128` |
| REQ-BIL-API-002 | `GET /billing/invoices` must support `q` (ilike on `invoice_number`, `bill_to_name`, `bill_to_gstin`, `external_reference`), `entity_id` and `status`. | Built | `billing.py:list_invoices` |
| REQ-BIL-API-003 | `GET /billing/payments` must join invoices, filter by `status`, `entity_id`, `date_from`, `date_to`, and accept `limit` (1–1000, default 200) and `offset`. | Built | `billing.py:list_payments` |
| REQ-BIL-API-004 | `GET /billing/lines` must accept `limit` (1–5000, default 1000) and `offset`. | Built | `billing.py:list_lines` |
| REQ-BIL-API-005 | Every list route must be bounded with `limit` / `offset` and return a total count or next cursor. | Partial | invoice list and per-invoice sub-lists are unbounded |
| REQ-BIL-API-006 | Create routes must return 201 and the `*Read` schema; errors must use the platform body (`detail` + `error`). | Built | `status_code=201`; `core/exceptions.py` |
| REQ-BIL-API-007 | Endpoints to issue, cancel and void an invoice and to add a credit note must exist. | Planned | only generic `PATCH` |

---

## 6. Frontend (`REQ-BIL-FE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-BIL-FE-001 | `#billing` must render the Billing Dashboard with counts, outstanding total, search and an invoice table linking to detail. | Built | `BillingDashboardPage.tsx`; `App.tsx:242` |
| REQ-BIL-FE-002 | `#billing/<uuid>` must render invoice details, lines, payments and history from the API. | Built | `BillingInvoiceDetailsPage.tsx`; `App.tsx:414-417` |
| REQ-BIL-FE-003 | `#billing/invoices` must render the Invoices list per `17.2 invoices.png`. | Planned | `InvoicesPage.tsx` is `PendingScreen` |
| REQ-BIL-FE-004 | The sidebar must show `Billing` with `Billing Dashboard` and `Invoices`. | Built | `navigation.ts:252-261` |
| REQ-BIL-FE-005 | Screens must use `Page`, `StatCard`, `SectionCard`, `StatusTag`, `QueryState` and `formatINR` per `DESIGN.md`. | Planned | pages use raw antd `Card` / `Statistic` and a mojibake rupee prefix |
| REQ-BIL-FE-006 | Screens must show loading, empty and error states. | Partial | details page shows "Loading invoice..." only; dashboard has none |
| REQ-BIL-FE-007 | Create Invoice, Add Line, Record Payment (with apply-to-invoice) and Change Status flows must exist and call the API. | Planned | `billing.ts` has no mutation functions |
| REQ-BIL-FE-008 | Dashboard must show billed / collected / outstanding / overdue cards, fee-category cards, trend chart and filters per the prompt. | Partial | four count cards plus an Outstanding total; no billed / collected or fee-category cards, no chart, no filters |

---

## 7. Security, audit, tenancy (`REQ-BIL-SEC`, `-AUD`, `-TEN`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-BIL-SEC-001 | All routes must require a Bearer JWT and `X-Tenant-ID`. | Built | `Depends(get_tenant_context)` on every handler |
| REQ-BIL-SEC-002 | Mutations must require `owner`, `admin` or `superuser` membership (403 otherwise). | Built | `billing.py:require_admin` |
| REQ-BIL-SEC-003 | Authorization must move to seeded `billing.read` / `billing.manage` permission codes via `require_permission_code`. | Planned | no codes in `backend/scripts/seed_permissions.py` |
| REQ-BIL-TEN-001 | Every query must filter on `context.tenant.id`; child routes must resolve the invoice within the tenant first. | Built | `get_invoice_or_404`; all `select()` calls |
| REQ-BIL-TEN-002 | `entity_id` must be validated against the tenant on create. | Built | `create_invoice` |
| REQ-BIL-TEN-003 | `client_reference_id` must be validated against PR-005 clients of the tenant when `client_reference_type = CLIENT`. | Planned | free text |
| REQ-BIL-AUD-001 | Invoice create, status change and payment must produce history rows. | Built | `billing.py` |
| REQ-BIL-AUD-002 | Line creation and non-status PATCH changes must produce history rows with field deltas. | Planned | none |
| REQ-BIL-AUD-003 | Billing mutations must also emit central audit events once PR-048 audit logging exists. | Planned | `backend/app/audit/*` placeholders |

---

## 8. Testing and documentation (`REQ-BIL-TEST`, `-DOC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-BIL-TEST-001 | Model construction tests for all four models. | Built | `backend/tests/test_billing_models.py` (4 tests) |
| REQ-BIL-TEST-002 | Handler tests for settlement, rejection and admin guard. | Built | `backend/tests/test_billing_slice_payments.py` |
| REQ-BIL-TEST-003 | Tenant-scoping assertions on tenant-wide list queries. | Built | `test_list_payments_is_one_tenant_scoped_bounded_query`, `test_list_lines_is_tenant_scoped_and_bounded` |
| REQ-BIL-TEST-004 | API tests through `TestClient` for every route, including 401 / 400 / 403 / 404 / 409. | Planned | none |
| REQ-BIL-TEST-005 | Frontend unit tests and a Playwright flow for dashboard → detail. | Planned | only `#billing` in `e2e/pr053-critical-navigation.spec.ts` |
| REQ-BIL-DOC-001 | This folder must hold the 12 standard documents reflecting the working tree. | Built | this review |

---

## 9. Traceability summary

Built: 30 · Partial: 3 · Planned: 22 (55 requirements). Planned items are proposals; names such as `billing.manage`,
`PROFESSIONAL` / `GOVERNMENT` / `ADDITIONAL` and the transition table do not exist in code yet.
