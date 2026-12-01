# PR-038-billing — CHECKLIST.md

## 1. Purpose

Implementation checklist for PR-038 Billing. A box is ticked `- [x]` only when the item was verified by opening
the source file in the working tree on 2026-10-03 (existence or static content). Runtime items (migrations,
tests, type-check, build, manual smoke, sign-off) and target-state items stay `- [ ]` until someone executes or
builds them. Requirement IDs refer to `REQUIREMENTS.md`; the status words match `README.md` and `SPEC.md`.

---

## 2. Database and migration

- [x] `backend/migrations/versions/0038_billing.py` exists with `revision = "0038_billing"`, `down_revision = "0037_communications"`.
- [x] `upgrade()` creates `billing_invoices`, `billing_invoice_lines`, `billing_payments`, `billing_history` in that order.
- [x] `downgrade()` drops the four tables in reverse order (`billing_history` first, `billing_invoices` last).
- [x] Unique constraint `uq_billing_invoice_tenant_number` on (`tenant_id`, `invoice_number`) is declared in both the model and the migration.
- [x] Eleven indexes are created: `ix_billing_invoices_{tenant_id,entity_id,status,due_date}`, `ix_billing_invoice_lines_{tenant_id,invoice_id}`, `ix_billing_payments_{tenant_id,invoice_id,status}`, `ix_billing_history_{tenant_id,invoice_id}`.
- [x] Foreign keys: `tenant_id → tenants.id ondelete=CASCADE` on all four tables; `entity_id → entities.id ondelete=SET NULL`; `invoice_id → billing_invoices.id ondelete=CASCADE` on lines, payments, history.
- [x] Money columns are `Numeric(18, 2)` with server default `"0"`; `quantity` is `Numeric(12, 3)` default `"1"`; `tax_rate` is `Numeric(8, 4)`; no float column anywhere in the module.
- [x] Server defaults: `invoice_type = "SERVICE"`, `currency = "INR"`, invoice `status = "DRAFT"`, payment `status = "PENDING"`, `sort_order = 0`; `created_at` / `updated_at` default `now()`.
- [x] `backend/app/models/billing.py` is a one-line legacy comment and defines no table (not registered in `models/__init__.py`).
- [ ] `alembic upgrade head` applied on a development database (runtime — not executed in this review).
- [ ] `alembic downgrade -1` from `0038_billing` verified (runtime — not executed).
- [ ] Planned: CHECK constraints or model validators for `total_amount = subtotal + tax_amount` and `balance_due = total_amount - amount_paid` (`REQ-BIL-DB-*`, none exist).
- [ ] Planned: fixed vocabularies for `status`, `invoice_type`, `payment_method` (today all are free-text `String`).
- [ ] Planned: retainer / package / fee-category tables and a per-tenant invoice-number sequence (`REQ-BIL-DB-011`).

---

## 3. Models and schemas

- [x] `backend/app/models/billing_invoice.py` — `BillingInvoice`, `__tablename__ = "billing_invoices"`, 23 declared columns plus `TimestampMixin` (`created_at`, `updated_at`).
- [x] `backend/app/models/billing_invoice_line.py` — `BillingInvoiceLine`, `billing_invoice_lines`, line amounts `unit_rate`, `taxable_amount`, `tax_rate`, `tax_amount`, `total_amount`.
- [x] `backend/app/models/billing_payment.py` — `BillingPayment`, `billing_payments`, `amount`, `currency`, `payment_method`, `bank_reference`, `status`.
- [x] `backend/app/models/billing_history.py` — `BillingHistory`, `billing_history`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`; no `user_id` column.
- [x] All four models imported in `backend/app/models/__init__.py` (lines 228–231).
- [x] `backend/app/schemas/billing.py` defines `BillingInvoiceCreate` / `Update` / `Read`, `BillingInvoiceLineCreate` / `Read`, `BillingPaymentCreate` / `Read`, `BillingHistoryCreate` / `Read`, `BillingPaymentListItem`.
- [x] Monetary schema fields are `Decimal` (defaults `Decimal("0")`, `quantity` default `Decimal("1")`); `BillingPaymentCreate.amount` is required.
- [x] `BillingInvoiceCreate.bill_to_name` requires `min_length=2`; `invoice_number` requires `min_length=1`; string lengths mirror the column widths.
- [x] `BillingInvoiceUpdate` exposes only dates, the five money fields, `status`, `document_reference`, `external_reference`, `notes` (bill-to fields and `entity_id` are not updatable).
- [ ] Planned: `Literal` / enum typing for `status`, `invoice_type`, `payment_method`; GSTIN format validator on `bill_to_gstin`; email validator on `bill_to_email`.

---

## 4. Router and business rules (`backend/app/api/v1/billing.py`)

- [x] Router registered in `backend/app/api/router.py` (`billing_router`, prefix `settings.api_prefix` = `/api/v1`), tag `billing`.
- [x] Twelve routes declared, in order: `GET/POST /billing/invoices`, `GET/PATCH /billing/invoices/{invoice_id}`, `GET/POST .../lines`, `GET/POST .../payments`, `GET /billing/payments`, `GET /billing/lines`, `GET/POST .../history`.
- [x] `get_invoice_or_404` scopes every per-invoice route by `tenant_id` and raises 404 `Billing invoice not found`.
- [x] `create_invoice` validates `entity_id` against `Entity.tenant_id` (400 `Invalid entity`), upper-cases `invoice_number`, `invoice_type`, `currency`, `status`, maps `IntegrityError` to 409 `Invoice number already exists`, writes `INVOICE_CREATED` history.
- [x] `update_invoice` applies `model_dump(exclude_unset=True)`, upper-cases `status`, writes `INVOICE_STATUS_CHANGED` only when the status changed.
- [x] `create_invoice_payment` with `apply_to_invoice=true` and status in `SETTLING_PAYMENT_STATUSES = {"RECEIVED"}` rejects `CANCELLED` invoices, `amount <= 0` and `amount > balance_due` (all 400), then updates `amount_paid`, `balance_due` and sets `PAID` / `PART_PAID` in the same transaction.
- [x] Every payment write records `PAYMENT_RECORDED` history; settlement that changes status adds `INVOICE_STATUS_CHANGED` with `related_reference_type = "PAYMENT"`.
- [x] `list_payments` joins `billing_invoices`, filters both tables by tenant, supports `status`, `entity_id`, `date_from`, `date_to`, `limit` (1–1000, default 200), `offset`.
- [x] `list_lines` is tenant-scoped and bounded (`limit` 1–5000, default 1000).
- [x] `list_invoices` supports `q` (ILIKE on `invoice_number`, `bill_to_name`, `bill_to_gstin`, `external_reference`), `entity_id`, `status` (upper-cased), ordered by `issue_date desc nullslast, created_at desc`.
- [x] Confirmed absent: no computation of line or invoice totals, no consistency check between `subtotal`, `tax_amount`, `total_amount`, `amount_paid`, `balance_due`; amounts are persisted exactly as submitted (`REQ-BIL-BE-007/008` Planned).
- [x] Confirmed absent: no status vocabulary or transition table; `OVERDUE` is never derived from `due_date` (`REQ-BIL-BE-009/010` Planned).
- [x] Confirmed absent: no invoice-number generator, no GST / non-GST bill type, no CGST / SGST / IGST split, no fee category, retainer or package logic (`REQ-BIL-BE-011/012/013` Planned).
- [ ] Planned: bound `list_invoices`, `list_invoice_lines`, `list_invoice_payments`, `list_invoice_history` with `limit` / `offset` (PR-057 `UNBOUNDED_QUERY` / `PAGINATION` findings on this module, `docs/audits/pr057-performance-query-hardening.md`).
- [ ] Planned: service layer (proposed `backend/app/services/billing_service.py`, see `BACKEND.md` §11), repository and domain events — none exist.

---

## 5. Security, tenancy and audit

- [x] Every handler depends on `get_tenant_context` (Bearer JWT via `get_current_user` plus `X-Tenant-ID`).
- [x] Mutations (`create_invoice`, `update_invoice`, `create_invoice_line`, `create_invoice_payment`, `create_invoice_history`) call the local `require_admin`, allowing `owner`, `admin`, `superuser`; reads need membership only.
- [x] All `select()` statements filter on `context.tenant.id`; child rows additionally filter by `invoice_id` after the tenant-scoped parent lookup.
- [x] Cross-tenant `entity_id` is rejected on create; `client_reference_id`, `reference_id`, `related_reference_id` are free text and not validated (`REQ-BIL-TEN-003` Planned).
- [x] History rows are the only audit trail; they carry no actor and automatic rows leave `event_at` NULL; `backend/app/audit/*` are placeholders, so no central audit event is emitted (`REQ-BIL-AUD-003` Planned).
- [x] No `billing.*` permission code exists in `backend/scripts/seed_permissions.py`; `require_permission_code` (PR-047) is not used by this router (`REQ-BIL-SEC-003` Planned).
- [x] PR-056 report records the `require_admin` guard as an INFO `AUTHORIZATION` finding ("confirm this is intentional") in `docs/audits/pr056-security-auth-hardening.md`.
- [ ] Planned: `billing.read` / `billing.manage` codes seeded and enforced; maker-checker on invoice issue and cancellation.
- [ ] Planned: history rows record `user_id` and `event_at` for automatic events; PII fields (`bill_to_email`, `bill_to_address`, `bill_to_gstin`) covered by the PR-048 audit and data-retention rules.

---

## 6. Frontend

- [x] `frontend/src/api/billing.ts` exports types `BillingInvoice`, `BillingInvoiceLine`, `BillingPayment`, `BillingHistory` and read functions `listBillingInvoices`, `getBillingInvoice`, `listBillingInvoiceLines`, `listBillingPayments`, `listBillingHistory` over `apiClient` (`/api/v1/billing/...`); no mutation functions, no tenant-wide `/billing/payments` or `/billing/lines` client.
- [x] `frontend/src/App.tsx` routes: `#billing` → `BillingDashboardPage` (line 242), `#billing/invoices` → `InvoicesPage` (line 243), pattern `^#billing/<uuid>$` → `BillingInvoiceDetailsPage invoiceId` (lines 414–417).
- [x] `frontend/src/app/navigation.ts` key `billing`, label `Billing`, icon `Receipt`, children `Billing Dashboard` (`#billing`) and `Invoices` (`#billing/invoices`) (lines 252–261).
- [x] `BillingDashboardPage.tsx` is wired: `listBillingInvoices({ q })` on mount and on search; five `Statistic` cards (Invoices, Issued, Part Paid, Overdue, Outstanding) computed client-side; antd `Table` with 12 rows per page; invoice cell navigates to `#billing/<id>`.
- [x] `BillingInvoiceDetailsPage.tsx` is wired, read-only: four parallel fetches on mount; `Descriptions` block, Invoice Lines, Payments and Activity History tables; shows `Loading invoice...` until the invoice resolves.
- [x] `InvoicesPage.tsx` renders `<PendingScreen title="Invoices" />` — designed-but-not-wired placeholder for `17.2 invoices.png`.
- [x] Confirmed defect: `BillingDashboardPage.tsx:79` renders a three-character mojibake (the UTF-8 bytes of `₹` decoded as Windows-1252) as the Outstanding prefix instead of the rupee sign.
- [x] Confirmed absent: no error / empty states, no `Page` / `StatCard` / `SectionCard` / `StatusTag` / `QueryState` primitives, no `formatINR`, no permission-aware controls, no create / edit / record-payment / change-status forms (`REQ-BIL-FE-005/006/007` Planned or Partial).
- [x] PR-058 findings on these two pages (LOW: `LOADING_STATE`, `ERROR_STATE`, `RAW_IDENTIFIER`, `RESPONSIVE` with `maxWidth: 1450` / `1350`) recorded in `docs/audits/pr058-frontend-ux-accessibility.md`.
- [x] Mock screens present: `specs/mockscreens/17-billing/17.1 billing-dashboard.png`, `17.2 invoices.png`; prompts `specs/mockscreens/prompts/17-billing/{billing-dashboard,invoices}.md`; `DESIGN.md` §8 lists `17-billing | billing-dashboard D, invoices L`.
- [ ] Planned: Invoices list screen wired per the `invoices.md` prompt (filters Client / Date Range / Status / Service; actions Create Invoice, Open Invoice, Send Invoice, Record Payment, Download PDF).
- [ ] Planned: dashboard cards for Billed / Collected / Outstanding / Overdue, fee-category cards, billing and collections trend chart, filters per `billing-dashboard.md`.
- [ ] `npx tsc --noEmit` and `npm run build` (runtime — not executed in this review).

---

## 7. Tests

- [x] `backend/tests/test_billing_models.py` — `test_billing_invoice_is_tenant_scoped`, `test_billing_line_links_invoice`, `test_billing_payment_links_invoice`, `test_billing_history_links_invoice` (model construction only).
- [x] `backend/tests/test_billing_slice_payments.py` — nine handler tests against `FakeSession`: part / full settlement and history, not-applied and `PENDING` payments, parametrised 400 rejections (`0`, `-5`, `1180.01`), cancelled invoice, 403 for `member`, tenant-bound and `LIMIT` assertions for `list_payments` and `list_lines`.
- [x] `backend/tests/billing_slice_fakes.py` — shared `FakeSession`, `FakeResult`, `make_context`, `compiled`, `sql`, `tenant_bound`; also imported by `test_billing_slice_communications.py` (PR-037) and `test_billing_slice_reports.py` (PR-039), which do not exercise the billing router.
- [x] `frontend/e2e/pr053-critical-navigation.spec.ts` lists `#billing` among the hashes it visits; no other frontend test references billing.
- [ ] `python -m pytest tests/test_billing_models.py tests/test_billing_slice_payments.py -q` (runtime — not executed).
- [ ] Planned: `TestClient` API tests for all 12 routes including 400 / 401 / 403 / 404 / 409 / 422 (`REQ-BIL-TEST-004`).
- [ ] Planned: `test_billing_tenant_isolation.py` covering invoice, line, payment and history reads across two tenants.
- [ ] Planned: frontend unit tests for both wired pages and a Playwright dashboard → detail flow (`REQ-BIL-TEST-005`).

---

## 8. Documentation

- [x] The 12 standard files exist in `specs/PR-038-billing/`: README, SPEC, REQUIREMENTS, ACCEPTANCE, API, DATABASE, FRONTEND, BACKEND, SECURITY, TESTING, MIGRATION, CHECKLIST.
- [x] `README.md` Known Gaps (9 items) match the Planned / Partial items in this checklist and in `REQUIREMENTS.md` §9.
- [x] `ACCEPTANCE.md` status is `⬜ NOT ACCEPTED` with an empty sign-off table.
- [x] Links use canonical folder names (`PR-037-communications`, `PR-039-mis-reports`, `PR-040-client-portal`, `PR-047-enterprise-rbac`) and the `docs/` targets exist.
- [ ] Planned: update `docs/` references and this folder when totals computation, status vocabulary and permission codes land.

---

## 9. Acceptance

- [ ] Verification commands in `ACCEPTANCE.md` §5 executed and evidence captured.
- [ ] Manual smoke script in `TESTING.md` §6 executed against a local stack.
- [ ] Target criteria in `ACCEPTANCE.md` §4.5 met (totals, statuses, numbering, permissions, bounded lists, wired Invoices screen, mutation flows, API tests).
- [ ] `ACCEPTANCE.md` §7 sign-off table completed by the reviewers.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
