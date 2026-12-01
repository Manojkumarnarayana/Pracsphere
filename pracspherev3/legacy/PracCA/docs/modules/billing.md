# Billing

**Status:** Implemented

### 5.5 Billing (56 routes)

Base file: `internal/billing/routes.go` — scheduler in `internal/billing/scheduler.go` (`ProcessDueRecurringProfiles`, daily).

| Method | Route | Auth | Purpose |
|--------|-------|------|---------|
| POST/GET/PUT/DELETE | `.../invoices` | `billing.*` | Invoice CRUD |
| POST | `.../invoices/{invoiceId}/convert` | `billing.update` | Proforma → invoice |
| GET | `.../invoices/export` | `billing.view` / `reports.export` | Export CSV / XLSX / PDF (`format=csv` \| `xlsx` \| `pdf`; same list filters; up to 10k rows) |
| GET | `.../billing/dashboard` | `billing.view` | Billing dashboard |
| GET | `.../dashboard/sales` | JWT | Sales dashboard |
| GET | `.../billing/ledger` | `billing.view` | Client ledger |
| GET | `.../billing/ledger/export` | `billing.view` / `reports.export` | Ledger export |
| POST/GET | `.../payments` | `billing.*` | Payments |
| POST/GET/PATCH | `.../credit-notes`, `.../debit-notes` | `billing.*` | Credit/debit notes |
| POST/GET/PATCH | `.../opening-balances` | `billing.*` | Opening balances |
| GET | `.../opening-balances/export` | `billing.view` / `reports.export` | List XLSX export (`opening_number` filter optional) |
| GET | `.../opening-balances/{openingBalanceId}/preview` | `billing.view` | Opening balance voucher preview JSON |
| GET | `.../opening-balances/{openingBalanceId}/export` | `billing.view` / `reports.export` | Single opening balance PDF (`format=pdf`) |
| POST/GET/POST | `.../ledger-adjustments` | `billing.*` | Ledger adjustments |
| GET | `.../challans` | `billing.view` | Challans |
| GET/POST | `.../billing/reported-transactions` | `billing.*` | Reported transactions |
| GET | `.../billing/aging` | `billing.view` | Client outstanding aging (`?as_of=YYYY-MM-DD`) |
| GET | `.../billing/aging/export` | `billing.view` / `reports.export` | Aging CSV/XLSX export |
| GET | `.../billing/invoices/{invoiceId}/preview` | `billing.view` | GST-aware invoice preview (CGST/SGST/IGST split) |
| GET | `.../billing/invoices/{invoiceId}/export` | `billing.view` / `reports.export` | Single formatted tax invoice PDF (`format=pdf`) |
| POST | `.../billing/invoices/{invoiceId}/receipt` | `billing.create` | Receipt voucher generation |
| POST | `.../billing/invoices/{invoiceId}/submit-for-approval` | `billing.create` | Submit invoice to approvals inbox |
| GET/POST | `.../billing/recurring-profiles` | `billing.view` / `billing.create` | List / create recurring invoice profiles |
| PUT | `.../billing/recurring-profiles/{id}` | `billing.update` | Update recurring profile |
| PATCH | `.../billing/recurring-profiles/{id}/status` | `billing.update` | Pause / activate profile (`active` \| `paused`) |
| GET/POST | `.../billing/payment-followups` | `billing.view` / `billing.create` | List / schedule payment follow-ups |
| PATCH | `.../billing/payment-followups/{id}/status` | `billing.update` | Complete / cancel follow-up (`planned` \| `completed` \| `cancelled`) |
| GET | `.../billing/financial-controls` | `billing.view` | Pending discount approvals, write-offs, reversals |
| GET | `.../billing/write-offs`, `.../payment-reversals` | `billing.view` | Financial control lists |
| POST | `.../billing/invoices/{invoiceId}/discount-approval` | `billing.update` | Request discount approval |
| POST | `.../billing/invoices/{invoiceId}/write-off` | `billing.writeoff` | Request write-off |
| POST | `.../billing/payments/{paymentId}/reverse` | `billing.update` | Request payment reversal |
| POST | `.../billing/credit-notes/{id}/approval` | `billing.approve` / `approvals.approve` | Credit note approval |
| GET/POST | `.../billing/ledger-reconciliation` | `billing.view` / `billing.update` | Ledger reconciliation runs |
| GET/PATCH/POST | `.../billing/ledger-reconciliation/{id}`, `.../items/{itemId}/status`, `.../finalize` | `billing.*` | Reconciliation detail, item status, notes, finalize |
| GET/POST | `.../fee-quotes` | `billing.view` / `billing.create` | List / create fee quotes (estimates) |
| GET/PUT | `.../fee-quotes/{id}` | `billing.view` / `billing.update` | Get / update draft quote |
| PATCH | `.../fee-quotes/{id}/status` | `billing.update` | Status transitions + discount approval decision |
| POST | `.../fee-quotes/{id}/convert` | `billing.update` | Convert accepted quote → proforma or invoice |
| POST | `.../fee-quotes/{id}/send-email` | `billing.update` | Email quote to client (mail client integration) |

#### Fee quotes (migration `140_fee_quotes.sql`)

**Status:** **Implemented** — org-scoped fee quote / estimate builder separate from billing proforma/invoices (`fee_quotes`, `fee_quote_items`, `fee_quote_approvals`). Registered in `internal/feequotes/routes.go`.

| Table | Purpose |
|-------|---------|
| `fee_quotes` | Quote header (client, dates, status, totals, conversion link to `invoices`) |
| `fee_quote_items` | Service line items (optional `service_id`, SAC, qty, rate, discount, tax) |
| `fee_quote_approvals` | Discount approval workflow (links to `approval_requests` when threshold exceeded) |

**Statuses:** `draft` → `sent` → `accepted` \| `rejected` → `converted`. **Discount approval** auto-created when discount ≥ **10%** or **₹5000** (`DiscountApprovalPercentThreshold` / `DiscountApprovalAmountThreshold`).

**Frontend:** `FeeQuotesPage`, `FeeQuoteBuilderPage`, `FeeQuoteDetailPage` at `/billing/fee-quotes`, `/billing/fee-quotes/new`, `/billing/fee-quotes/:quoteId`; API `frontend/src/api/feeQuotes.ts`; line items use org **service catalog** (`useOrgServices` in `FeeQuoteItemsTable.tsx`). Nav: Billing → **Fee Quotes** (transaction code **BILLFQ**).

**July 2026 fixes:** (1) `GET .../fee-quotes` **500** — `quoteSelectBase` referenced non-existent `users.display_name`; creator name now `COALESCE(NULLIF(TRIM(u.username), ''), u.email, '')`; approval list uses same for requester/approver; (2) `POST .../fee-quotes` **500** after insert — `GetQuoteByID` scanned `timestamptz` `created_at`/`updated_at` into Go `string` fields; SQL now casts `::TEXT` (approvals query too). Verified: `go test ./internal/feequotes/...` (incl. `TestListQuotesLive`, `TestCreateQuoteLive`).

#### Billing enterprise (migration `101_billing_enterprise.sql`)

| Table | Purpose |
|-------|---------|
| `billing_recurring_profiles` | Recurring invoice schedules (frequency, amounts, `auto_submit_approval`) |
| `billing_payment_followups` | Payment reminder timeline per client/invoice |
| `billing_invoice_sequences` | Org-scoped invoice numbering (reserved; numbering still uses `MAX(invoice_number)` today) |
| `payments.invoice_id` | Links confirmed payments to invoices for aging |

**Aging buckets:** 0–30, 31–60, 61–90, 90+ days (days overdue from due date as of `as_of`, default today).

**Aging calculation:** `outstanding = max(0, invoice.total − sum(confirmed payments where payments.invoice_id = invoice.id))`. Includes only `invoice_type = 'invoice'` with status not in `paid|cancelled|draft|converted` and due on or before `as_of`.

**GST preview:** Taxable value = `amount − discount`; interstate (org vs client GST state codes) → IGST; intrastate → CGST/SGST 50/50 split; round-off = `total − (taxable + tax)`; amount in words via `amountInWordsINR`.

**Recurring scheduler:** Daily job generates invoices for due profiles; optional `auto_submit_approval` creates a reported transaction for the approvals module.

**Invoice numbering:** New invoices use `organisation_settings.invoice_prefix` + atomic `invoice_next_number` increment (configured at `PUT .../settings/numbering`). Proforma/quotation types still use hardcoded `PF` prefix.

**Audit:** Recurring profile creation, recurring invoice generation, and receipt voucher creation are recorded via `auditpkg.Record` (`ModuleBilling`).

**Frontend:** `BillingDashboardPage`, `BillingAgingPage`, `RecurringInvoicesPage`, `PaymentFollowupsPage`, `InvoiceListPage`, `ReceiptPage`, `LedgerPage`, `OpeningBalancePage`, `InvoicePreviewDrawer`, `OpeningBalancePreviewDrawer`, `ReceiptVoucherModal`, `CreateReceiptModal`, `ReceiptDetailDrawer` — API clients `frontend/src/api/billingDashboard.ts`, `billing.ts`, `payments.ts`, `ledger.ts`, `openingBalances.ts`; routes **`/billing/dashboard`**, `/billing/aging`, `/billing/recurring-invoices`, `/billing/payment-followups`, `/billing/invoices/*`, **`/billing/receipt`**, **`/billing/ledger`**, **`/billing/opening-balance`**; keyboard shortcuts **B→G**, **B→U**, **B→F**, **B→R**, **B→L**, **B→O**.

**Billing dashboard (`BillingDashboardPage.tsx`, `/billing/dashboard`):** FY-scoped estimated earnings, chart series, income summary, recent billing/receiving, service revenue, top outstanding clients — `GET .../billing/dashboard?from=&to=&fiscal_year_start=`. **July 2026:** dashboard SQL excludes **`draft`** and **`cancelled`** invoices from **Estimated Earnings**, chart, and `SumInvoices` totals (`dashboard.go`, `opening_balances.go`); **Recent Billing** panel lists issued invoices including **draft** (for visibility) via `RecentInvoices` (`invoice_type = 'invoice'`, excludes `cancelled` only). New invoices from **Create Invoice** now save as **`sent`** (was `draft`) so they appear in earnings immediately (`InvoicePage.tsx`). **Caveats:** metrics are scoped to **top-bar `orgId`** and selected **FY** — invoice **Branch** org must match top-bar org; proforma saves remain `draft` / `quotation` type and do not affect invoice dashboard totals.

**Invoice list (`InvoiceListPage.tsx`, `/billing/invoices/*`):** tabbed views (all / paid / pending / cancelled), filters (service, client, FY, branch), formatted tax invoice preview drawer, receipt voucher modal. **July 2026:** **Actions** column first (fixed left) with **View Invoice**; `InvoicePreviewDrawer` renders `InvoiceDocument` (shareable tax invoice layout) with toolbar — **Print** (iframe, invoice-only), **PDF** download (`GET .../billing/invoices/{id}/export?format=pdf` via `buildTaxInvoicePDF` in `invoice_preview_export.go`), **Excel** (list export filtered by invoice number), **Email** / **WhatsApp** (`invoiceDocumentActions.ts` + client contact lookup); list toolbar **Export PDF** still uses `GET .../invoices/export?format=pdf` (landscape table via `buildInvoicePDF` in `export.go`); antd 6 — `destroyOnHidden`, `App.useApp().message`. Verified: `go test ./internal/billing/... -run TestBuildTaxInvoicePDF`.

**Create invoice / proforma (`InvoicePage.tsx`, `ProformaPage.tsx`, `/billing/invoice/add`, `/billing/proforma/add`):** SAP-style section tabs via `BillingSectionTabBar` (`mode="create"` shows Header → Line Items → Tax → Payments → Notes → Attachments only). **July 2026:** client dropdown loads for selected **branch** org (not only topbar `orgId`); client load errors surfaced on field; line-item **Particular** uses org **service catalog** (`useOrgServices` / `hooks/useOrgServices.ts`) with SAC/price auto-fill from service master (replaces hardcoded service list); **Save & Next** validates current tab (`validateInvoiceFormTab`) and advances (`billingInvoiceTabNav.ts`); final **Save** creates invoice against branch org with **`status: 'sent'`** (counts on billing dashboard; pending list still includes `draft`/`sent`/`overdue`). Proforma create remains `status: 'draft'`, `invoice_type: 'quotation'`.

**Receipt list (`ReceiptPage.tsx`, `/billing/receipt`):** tabbed views (confirmed payments, cancelled, pending/approved approval queues), FY / client / branch filters, paginated table with totals. **July 2026:** toolbar **+** opens `CreateReceiptModal` (`POST .../payments` via `frontend/src/api/payments.ts`; gated on `billing.create`); row **View** opens `ReceiptDetailDrawer` (receipt number, status, client, branch, date, amount, discount, mode, reference, remarks — uses list row data, no extra GET); antd 6 — `CreateReceiptModal` / `ReceiptDetailDrawer` use `destroyOnHidden`; create success toast via `App.useApp().message`. **Note:** PDF/Excel toolbar buttons on this page remain placeholders.

**Client ledger (`LedgerPage.tsx`, `/billing/ledger`):** unified debit/credit view (opening balances, invoices, receipts, credit/debit notes, adjustments) with client / branch / FY filters, running balance, pagination, CSV/XLSX export (`GET .../billing/ledger/export`). **July 2026:** `GET .../billing/ledger` returned **500** (`could not determine data type of parameter $2`) — `fetchRawLedgerRows` passed unused `fiscal_year_start` as `$2` while SQL only used `$1`, `$3`–`$7`; fiscal year already applied via `applyFiscalYearDefaults` (`from`/`to`); removed orphan `$2` and renumbered placeholders in `ledgerUnionQuery`; `LedgerPage` uses `App.useApp().message` (not static `message`). Verified: `go test ./internal/billing/... -run TestListLedgerLive`.

**Opening balance list (`OpeningBalancePage.tsx`, `/billing/opening-balance`):** tabbed views (active / cancelled), client / branch filters, list XLSX export. **July 2026:** invoice-like **View** flow — **Actions** column first; `OpeningBalancePreviewDrawer` loads `GET .../opening-balances/{id}/preview`, renders `OpeningBalanceDocument` (voucher layout reusing `invoiceDocument.css`); toolbar — **Print** (`printOpeningBalanceDocument.tsx`), **PDF** (`GET .../opening-balances/{id}/export?format=pdf`), **Excel** (list export with `opening_number` filter), **Email** / **WhatsApp** (`openingBalanceDocumentActions.ts`); replaces basic view modal. Backend: `opening_balance_preview.go`, `opening_balance_preview_export.go`, `GetOpeningBalanceListItem`. Verified: `go test ./internal/billing/... -run TestBuildOpeningBalancePDF`.

---
