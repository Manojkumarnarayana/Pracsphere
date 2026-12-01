# PR-038-billing — README.md

## Overview

PR-038 gives PracROC a tenant-scoped billing foundation for professional-services firms: invoices with
bill-to and GSTIN details, service lines, payment records, running paid / balance figures and an
invoice-level activity history. The master plan asks the batch to cover GST and non-GST bills,
professional, government and additional fees, retainers and package billing. What exists today is a
generic invoice / line / payment / history store with free-text `invoice_type`, `service_code` and status
columns, a settlement rule for received payments, two wired screens and one placeholder screen. Tax and
totals are stored as submitted by the caller; nothing computes GST, rolls lines up into the invoice or
generates invoice numbers.

This folder was expanded on 2026-10-03 by a static review of the working tree. Nothing was executed.

---

## Specification ID

`PR-038-billing` — module code `BIL` (requirement IDs `REQ-BIL-*`). Generator script `scripts/P038.ps1`;
migration revision `0038_billing`.

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Invoice, line, payment, history tables | Built | `backend/app/models/billing_invoice.py`, `billing_invoice_line.py`, `billing_payment.py`, `billing_history.py` |
| Migration | Built | `backend/migrations/versions/0038_billing.py` |
| Pydantic schemas | Built | `backend/app/schemas/billing.py` |
| REST router (12 routes) | Built | `backend/app/api/v1/billing.py`, registered in `backend/app/api/router.py` |
| Payment settlement (`apply_to_invoice`) | Built | `backend/app/api/v1/billing.py:create_invoice_payment` |
| Server-side tax / total computation | Planned | none — amounts are stored as submitted |
| Invoice numbering sequence | Planned | none — caller supplies `invoice_number`, uniqueness enforced per tenant |
| GST / non-GST bill types, fee categories, retainers, packages | Partial | only free-text `invoice_type` and `service_code` slots exist |
| Overdue detection | Planned | none — `OVERDUE` is only a value a caller may set |
| Billing Dashboard screen | Built (wired) | `frontend/src/pages/billing/BillingDashboardPage.tsx` |
| Invoice Details screen | Built (wired, read-only) | `frontend/src/pages/billing/BillingInvoiceDetailsPage.tsx` |
| Invoices list screen | Planned (placeholder) | `frontend/src/pages/billing/InvoicesPage.tsx` renders `PendingScreen` |
| Frontend create / edit / record-payment flows | Planned | `frontend/src/api/billing.ts` has read functions only |
| Permission codes for billing | Planned | none in `backend/scripts/seed_permissions.py`; router uses local `require_admin` |
| Tests | Partial | `backend/tests/test_billing_models.py`, `backend/tests/test_billing_slice_payments.py` |

---

## Scope

- Billing invoices with tenant-unique invoice number, optional entity link, free-text client reference,
  bill-to name / GSTIN / email / address, issue and due dates, currency.
- Monetary columns `subtotal`, `tax_amount`, `total_amount`, `amount_paid`, `balance_due` as `Numeric(18, 2)`.
- Invoice lines with `service_code`, description, quantity, unit rate, taxable amount, tax rate, tax amount, total.
- Payment records with reference, date, amount, method, bank reference, status; optional settlement into the invoice.
- Invoice history rows written automatically on create, status change and payment, plus manual entries.
- Tenant-scoped list / read / create / update APIs, including tenant-wide payment and line listings.
- Billing Dashboard and Invoice Details screens; sidebar entries; hash routes.
- Alembic migration and model-level / handler-level tests.

## Out of Scope

- Payment-gateway processing, bank reconciliation, accounting-ledger posting, e-invoicing (IRN) and GSTR filing.
- Statutory GST computation (CGST / SGST / IGST split, SAC codes, place of supply). The target design keeps
  rates in configurable rules; the current code stores whatever the caller sends.
- Invoice PDF generation, sending invoices by email (PR-037 owns communications), client-portal billing views (PR-040).
- Retainer and package contracts as first-class records.

---

## Dependencies

Upstream: PR-001 foundation, PR-002 authentication (`get_current_user`), PR-003 tenancy
(`get_tenant_context`, `X-Tenant-ID`), PR-006 entity master (`entities.id` FK), PR-005 client management
(client references are stored as free text, not as FKs), PR-037 communications (preceding migration
`0037_communications`).

Downstream: PR-039 MIS reports (`backend/app/services/reports/engine.py` exposes a `BILLING` report source
over `BillingInvoice`; `backend/app/services/reports/company_mis.py` sums `balance_due` per entity, excluding
`DRAFT` and `CANCELLED`), PR-040 client portal (`client_portal_entity_access.can_view_billing` flag exists;
no portal billing read is built), PR-047 enterprise RBAC (target replacement for `require_admin`),
PR-048 audit (target central audit log).

---

## As-Built Implementation Map

| Layer | Path |
| --- | --- |
| Models | `backend/app/models/billing_invoice.py`, `backend/app/models/billing_invoice_line.py`, `backend/app/models/billing_payment.py`, `backend/app/models/billing_history.py` (registered in `backend/app/models/__init__.py`) |
| Legacy scaffold | `backend/app/models/billing.py` — one-line comment, no table |
| Migration | `backend/migrations/versions/0038_billing.py` (`0038_billing`, revises `0037_communications`) |
| Schemas | `backend/app/schemas/billing.py` |
| Router | `backend/app/api/v1/billing.py` (tag `billing`, mounted under `/api/v1` by `backend/app/api/router.py`) |
| Frontend pages | `frontend/src/pages/billing/BillingDashboardPage.tsx` (wired), `BillingInvoiceDetailsPage.tsx` (wired), `InvoicesPage.tsx` (`PendingScreen`) |
| Frontend API client | `frontend/src/api/billing.ts` |
| Routes / navigation | `frontend/src/App.tsx` (`#billing`, `#billing/invoices`, `#billing/<id>`), `frontend/src/app/navigation.ts` (key `billing`) |
| Tests | `backend/tests/test_billing_models.py`, `backend/tests/test_billing_slice_payments.py`, shared fakes `backend/tests/billing_slice_fakes.py` |
| Generator script | `scripts/P038.ps1` |

---

## Known Gaps

Updated 2026-10-31 (GST engine, migration `0085_billing_gst`).

Now built:

- **GST computation.** `backend/app/services/billing/gst.py` taxes every line from its SAC code using the rate table in
  `compliance-rules/gst/gst-rates.parameters.json` (versioned, `review_status: PENDING_PROFESSIONAL_REVIEW`). Supplier state comes
  from the firm's GSTIN (Settings > Organisation); place of supply from the client's GSTIN, else a state chosen on the invoice,
  else the linked company's GSTIN, registered address or client address. Same state: CGST + SGST at half the rate each; otherwise
  IGST. Each line's tax is rounded to the paisa (half up) and the invoice totals are the sums of the rounded lines. Lines marked
  `NON_GST` (government fees recovered at actuals) carry no tax and no SAC. Amounts sent by a caller are ignored; the server computes
  them on every draft change. `POST /billing/gst/preview` and `GET /billing/gst/sac-rates` serve the create form.
- **Totals in words** (`amount_in_words` on the invoice) reuse the Indian-numbering helper of the capital increase pack.
- **Numbering.** Drafts carry a `DRAFT-...` placeholder. Issuing (`POST /billing/invoices/{id}/issue`, or `status: ISSUED` on create /
  PATCH) takes the next number from `billing_invoice_series` (per tenant, prefix and financial year, row-locked), formatted
  `PREFIX/2026-27/0001` as in Settings > Billing, starting after any number already used in the series and never below
  `next_invoice_number`; numbers longer than the rule-file limit (16, CGST rule 46) are refused. Callers can no longer supply numbers.
- **Lock.** An issued invoice cannot change lines, parties, dates, notes or amounts (409); only cancellation (before any payment) and
  the internal references remain. Payments need an issued invoice. **There is no credit note model**, so a wrong issued invoice is
  cancelled and re-raised; its number stays used.
- **Print.** `GET /billing/invoices/{id}/print` returns `{title, html, css}` laid out like the other papers (`paper_html`), with the
  firm's letterhead, rule 46 particulars, CGST/SGST or IGST columns, totals, words and bank details; the browser prints it to PDF.
- **Frontend.** The create form shows SAC, treatment, place of supply and a live server-computed tax breakdown and saves as draft or
  issues; the invoice page shows the tax split, place of supply and words, issues the invoice and opens the print preview.
- Tests: `backend/tests/test_billing_gst.py` (engine and API), `frontend/src/pages/billing/gstDisplay.test.ts`.

Still open:

1. No credit / debit notes, e-invoicing (IRN / QR), reverse charge, exempt or zero-rated supplies, advance receipts, TDS on receipts
   or GSTR-1 export. SAC rates other than the seeded professional-services codes must be added to the rule file first.
2. `BillingSettings.default_gst_rate` is still a tenant setting but is no longer used for computing tax.
3. Status values are only partly validated: create takes `DRAFT` / `ISSUED`; PATCH allows `ISSUED`, `SENT`, `OVERDUE`, `CANCELLED`.
   `OVERDUE` is still never derived on the server.
4. Retainers, packages, government / additional fee categories remain free-text `invoice_type` values.
5. `list_invoices` and per-invoice listings are unbounded; history rows carry no actor (`issued_by_user_id` is on the invoice).
6. Invoices created before migration 0080 keep their stored amounts (`tax_regime UNKNOWN`) until a draft is edited.
7. The print uses the firm details from Settings; there is no logo upload for the firm itself.

---

## Mock Screens

| Screen | Image | Prompt | Built page |
| --- | --- | --- | --- |
| Billing Dashboard (archetype D) | `specs/mockscreens/17-billing/17.1 billing-dashboard.png` | `specs/mockscreens/prompts/17-billing/billing-dashboard.md` | `BillingDashboardPage.tsx` (partial: five stat cards and a table; no fee-category cards, charts, filters or actions) |
| Invoices (archetype L) | `specs/mockscreens/17-billing/17.2 invoices.png` | `specs/mockscreens/prompts/17-billing/invoices.md` | `InvoicesPage.tsx` (`PendingScreen`) |

`DESIGN.md` §8 lists `17-billing | billing-dashboard D, invoices L`. There is no mock for the invoice detail record screen.

---

## Document Index

| File | Content |
| --- | --- |
| `README.md` | This overview, status, gaps and map |
| `SPEC.md` | Domain model, lifecycles, architecture, platform-rule compliance, definition of done |
| `REQUIREMENTS.md` | `REQ-BIL-*` requirements with Built / Partial / Planned status |
| `ACCEPTANCE.md` | Acceptance criteria, verification commands, sign-off table (not accepted) |
| `API.md` | All 12 routes with parameters, bodies, responses and error behaviour |
| `DATABASE.md` | Four tables, columns, keys, indexes, integrity gaps |
| `FRONTEND.md` | Routes, sidebar, each screen as built, mock mapping, gaps |
| `BACKEND.md` | Module layout, every handler and helper, rules enforced, planned service layer |
| `SECURITY.md` | Authentication, tenant isolation, authorization matrix, PII, threats |
| `TESTING.md` | Test inventory, coverage gaps, planned tests, commands |
| `MIGRATION.md` | Revision `0038_billing`, objects created, downgrade, commands |
| `CHECKLIST.md` | Implementation checklist with verified items ticked |

---

## Related Documentation

- `../PR-037-communications/README.md` — preceding batch and invoice-sending channel.
- `../PR-039-mis-reports/README.md` — consumer of `billing_invoices` for reports.
- `../PR-040-client-portal/README.md` — `can_view_billing` flag.
- `../PR-047-enterprise-rbac/README.md` — permission-code model that should replace `require_admin`.
- `../../docs/api/errors.md`, `../../docs/api/pagination.md`, `../../docs/database/tenancy.md`,
  `../../docs/security/authorization.md`, `../../docs/security/audit-logging.md`.
- Root `DESIGN.md` (design system) and root `SECURITY.md` (platform security posture).
