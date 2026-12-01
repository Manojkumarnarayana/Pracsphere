BEGIN;

-- Feature Upgrade 2, Part 10 (B16): walk-in GST on suspense clears (docs/architecture/FU2-10-WALK-IN-GST.md; data model approved in
-- prompts/featureupgrade2/03A-APPROVED-DATA-MODEL.md, section B16, with the user's decisions 2, 3, 4 and 14 of 2026-10-20).
--
-- FU1-03 cleared small walk-in UPI credits by reclassifying them to a retail sales ledger with no GST. From now on (setting
-- walkin_clear_mode = consolidated_invoice, the default) the walk-in bulk clear issues one consolidated B2C tax invoice per day (or per month,
-- by setting) to the company's walk-in customer, GST split out of the gross, and each bank line's clear settles that invoice:
-- Dr Suspense / Cr Receivable, one journal and one receipt_allocations row (source_type 'bank.suspense-clear') per line, no receipt document.
-- The FU1 reclass path survives only as walkin_clear_mode = reclass.
--
--   invoices.consolidation_kind   b2c_daily | b2c_monthly; NULL = an ordinary invoice
--   invoices.consolidation_from/to the day (daily: from = to) or the month the invoice consolidates
--   invoices.consolidation_seq    1, 2 ... a later batch for a period that already has a live invoice gets the next one (a posted invoice is
--                                 never "added to")
--   bank_suspense_clears.invoice_id the consolidated invoice a walkin_invoice clear settles
--
-- This rewrites the clear type / shape CHECKs and the batch type CHECK of 152, so it must run after 152.
-- No new permission (decision 14): bank.suspense.clear (maker; billing.post checked by the service), bank.suspense.approve (checker).
-- Re-runnable: ADD COLUMN IF NOT EXISTS, DROP CONSTRAINT IF EXISTS + ADD, CREATE INDEX IF NOT EXISTS. Identifiers are at most 63 characters.

-- (a) invoices: what a consolidated invoice consolidates
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS consolidation_kind varchar(12);
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS consolidation_from date;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS consolidation_to date;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS consolidation_seq smallint;

ALTER TABLE invoices DROP CONSTRAINT IF EXISTS ck_invoices_consolidation;
ALTER TABLE invoices ADD CONSTRAINT ck_invoices_consolidation CHECK (
     (consolidation_kind IS NULL AND consolidation_from IS NULL AND consolidation_to IS NULL AND consolidation_seq IS NULL)
  OR (consolidation_kind IN ('b2c_daily','b2c_monthly') AND consolidation_from IS NOT NULL AND consolidation_to IS NOT NULL
      AND consolidation_from <= consolidation_to AND consolidation_seq >= 1
      AND (consolidation_kind <> 'b2c_daily' OR consolidation_from = consolidation_to))
);

-- one live consolidated invoice per customer, kind, period start and sequence (a void one frees its slot)
CREATE UNIQUE INDEX IF NOT EXISTS uq_invoices_consolidation_live
  ON invoices (legal_entity_id, customer_id, consolidation_kind, consolidation_from, consolidation_seq)
  WHERE consolidation_kind IS NOT NULL AND status <> 'void';

-- (b) bank_suspense_clears: the walk-in invoice clear
ALTER TABLE bank_suspense_clears ADD COLUMN IF NOT EXISTS invoice_id varchar(36) REFERENCES invoices(id);

ALTER TABLE bank_suspense_clears DROP CONSTRAINT IF EXISTS ck_bank_suspense_clears_type;
ALTER TABLE bank_suspense_clears ADD CONSTRAINT ck_bank_suspense_clears_type
  CHECK (clear_type IN ('customer_receipt','reclass','director_receipt','supplier_payment','director_loan','staff_advance','walkin_invoice'));

ALTER TABLE bank_suspense_clears DROP CONSTRAINT IF EXISTS ck_bank_suspense_clears_shape;
ALTER TABLE bank_suspense_clears ADD CONSTRAINT ck_bank_suspense_clears_shape CHECK (
     (clear_type = 'customer_receipt' AND direction = 'credit' AND customer_id IS NOT NULL AND bank_transaction_id IS NOT NULL AND suspense_account_id IS NOT NULL)
  OR (clear_type = 'reclass' AND target_account_id IS NOT NULL AND bank_transaction_id IS NOT NULL AND suspense_account_id IS NOT NULL
      AND length(btrim(coalesce(reason, ''))) >= 3)
  OR (clear_type = 'director_receipt' AND direction = 'credit' AND customer_id IS NOT NULL AND target_account_id IS NOT NULL AND bank_transaction_id IS NULL)
  OR (clear_type = 'supplier_payment' AND direction = 'debit' AND supplier_id IS NOT NULL AND bank_transaction_id IS NOT NULL AND suspense_account_id IS NOT NULL)
  OR (clear_type = 'director_loan' AND direction = 'debit' AND target_account_id IS NOT NULL AND bank_transaction_id IS NOT NULL AND suspense_account_id IS NOT NULL)
  OR (clear_type = 'staff_advance' AND direction = 'debit' AND target_account_id IS NOT NULL AND bank_transaction_id IS NOT NULL AND suspense_account_id IS NOT NULL
      AND length(btrim(coalesce(counterparty_label, ''))) >= 2)
  OR (clear_type = 'walkin_invoice' AND direction = 'credit' AND customer_id IS NOT NULL AND bank_transaction_id IS NOT NULL AND suspense_account_id IS NOT NULL)
);

-- a posted (or reversed) walk-in clear names the invoice it settled; a pending one does not have it yet (pending writes nothing)
ALTER TABLE bank_suspense_clears DROP CONSTRAINT IF EXISTS ck_bank_suspense_clears_walkin_inv;
ALTER TABLE bank_suspense_clears ADD CONSTRAINT ck_bank_suspense_clears_walkin_inv
  CHECK (clear_type <> 'walkin_invoice' OR status NOT IN ('posted','reversed') OR invoice_id IS NOT NULL);

CREATE INDEX IF NOT EXISTS ix_bank_suspense_clears_invoice ON bank_suspense_clears (invoice_id) WHERE invoice_id IS NOT NULL;

-- (c) the walk-in bulk selection in invoice mode is one batch of type walkin_invoice (one approval)
ALTER TABLE bank_suspense_clear_batches DROP CONSTRAINT IF EXISTS ck_bank_suspense_clear_batches_type;
ALTER TABLE bank_suspense_clear_batches ADD CONSTRAINT ck_bank_suspense_clear_batches_type CHECK (clear_type IN ('walkin_reclass','reclass','walkin_invoice'));

COMMIT;
