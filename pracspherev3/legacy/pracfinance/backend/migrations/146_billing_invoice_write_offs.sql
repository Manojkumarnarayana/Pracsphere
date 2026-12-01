BEGIN;

-- Feature Upgrade 1, Part 07: the receivables health panel on PracBilling's Overview (docs/architecture/FU1-07-RECEIVABLES-HEALTH-PANEL.md).
-- The panel itself is derived on every read (suspense balance, customers with no recent receipt, small open balances, billing outstanding
-- against the receivable ledger). The only stored change is the small-balance write-off: an invoice balance written off to a chosen ledger
-- account (Dr write-off account / Cr receivable), always maker-checker, undone only by a reversal journal.
-- Re-runnable: every statement is IF NOT EXISTS, guarded, or an upsert. Identifiers are at most 63 characters.

-- (a) What an invoice has had written off. balance_due = total - credit_total - amount_paid - write_off_total (invoicing_service.refresh_invoice_status).
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS write_off_total numeric(20,6) NOT NULL DEFAULT 0;

-- (b) One row per invoice written off. pending_approval -> posted -> reversed, or rejected. The amount is the invoice's whole balance when asked;
-- approval posts only if the balance is still exactly that.
CREATE TABLE IF NOT EXISTS billing_invoice_write_offs (
  id varchar(36) PRIMARY KEY,
  organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
  legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
  invoice_id varchar(36) NOT NULL REFERENCES invoices(id),
  customer_id varchar(36) NOT NULL REFERENCES customers(id),
  amount numeric(20,6) NOT NULL,
  currency varchar(3) NOT NULL,
  write_off_account_id varchar(36) NOT NULL REFERENCES accounts(id),
  receivable_account_id varchar(36) NOT NULL REFERENCES accounts(id),
  write_off_date date NOT NULL,
  reason text NOT NULL,
  status varchar(20) NOT NULL DEFAULT 'pending_approval',
  approval_request_id varchar(36) REFERENCES approval_requests(id),
  journal_id varchar(36) REFERENCES journals(id),
  reversal_journal_id varchar(36) REFERENCES journals(id),
  requested_by_user_id varchar(36) REFERENCES security_users(id),
  requested_at timestamptz NOT NULL DEFAULT now(),
  decided_by_user_id varchar(36) REFERENCES security_users(id),
  decided_at timestamptz,
  decision_note text,
  posted_at timestamptz,
  reversed_by_user_id varchar(36) REFERENCES security_users(id),
  reversed_at timestamptz,
  reverse_reason text,
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_billing_invoice_write_offs_status CHECK (status IN ('pending_approval','posted','rejected','reversed')),
  CONSTRAINT ck_billing_invoice_write_offs_amount CHECK (amount > 0),
  CONSTRAINT ck_billing_invoice_write_offs_reason CHECK (length(btrim(reason)) >= 3),
  CONSTRAINT ck_billing_invoice_write_offs_posted CHECK (status NOT IN ('posted','reversed') OR journal_id IS NOT NULL),
  CONSTRAINT ck_billing_invoice_write_offs_reversed CHECK (status <> 'reversed' OR reversal_journal_id IS NOT NULL)
);
-- An invoice has at most one live write-off (waiting or posted); a rejected or reversed one frees it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_billing_invoice_write_offs_live
  ON billing_invoice_write_offs (invoice_id) WHERE status IN ('pending_approval','posted');
CREATE INDEX IF NOT EXISTS ix_billing_invoice_write_offs_entity_status
  ON billing_invoice_write_offs (legal_entity_id, status, requested_at DESC);

-- (c) Permissions: the maker asks for a write-off, the checker approves, rejects and reverses (a reversal also needs accounting.reverse).
INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'billing.writeoff.request', 'Ask to write off small open invoice balances (maker)'),
    (gen_random_uuid()::text, 'billing.writeoff.approve', 'Approve, reject and reverse invoice balance write-offs (checker)')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'billing.writeoff.request'
WHERE source.code = 'billing.post'
ON CONFLICT (role_id, permission_id) DO NOTHING;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'billing.writeoff.approve'
WHERE source.code = 'accounting.reverse'
ON CONFLICT (role_id, permission_id) DO NOTHING;

COMMIT;
