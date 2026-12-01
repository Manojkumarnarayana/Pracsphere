BEGIN;

-- Feature Upgrade 1, Part 05: cheque bounce handling (docs/architecture/FU1-05-CHEQUE-BOUNCE.md).
-- A returned cheque deposit ("CHQ Deposit Bounce/001127/...") is detected on import / classification / a scan, linked by cheque number to the
-- deposit it returns and to that deposit's billing receipt, and then handled by a person: the receipt is reversed (reverse_entry; invoice
-- allocations unwound, not deleted) and the bounce line is matched to the reversal; or, with no original found, the line is parked in suspense.
-- Re-runnable: every statement is IF NOT EXISTS, guarded, or an upsert. Identifiers are at most 63 characters.

CREATE TABLE IF NOT EXISTS bank_cheque_bounces (
  id varchar(36) PRIMARY KEY,
  organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
  legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
  bank_account_id varchar(36) NOT NULL REFERENCES bank_accounts(id),
  bounce_transaction_id varchar(36) NOT NULL REFERENCES bank_transactions(id),
  cheque_number varchar(20),
  matched_pattern varchar(80) NOT NULL,
  return_reason varchar(200),
  amount numeric(20,6) NOT NULL,
  currency varchar(3) NOT NULL,
  bounce_date date NOT NULL,
  -- what detection (or a person) linked: linked = the deposit and its posted receipt; no_receipt = the deposit, but no billing receipt to
  -- reverse; unlinked = no deposit found. link_reason says why, for the workbench.
  deposit_transaction_id varchar(36) REFERENCES bank_transactions(id),
  receipt_id varchar(36) REFERENCES receipts(id),
  customer_id varchar(36) REFERENCES customers(id),
  link_status varchar(12) NOT NULL,
  link_reason text NOT NULL,
  linked_by varchar(10) NOT NULL DEFAULT 'auto',
  detected_via varchar(10) NOT NULL,
  status varchar(20) NOT NULL DEFAULT 'open',
  -- the reversal request (kept while it waits for approval) and what it posted
  plan_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  reason text,
  reversal_date date,
  receipt_reversal_journal_id varchar(36) REFERENCES journals(id),
  booking_journal_id varchar(36) REFERENCES journals(id),
  booking_reversal_journal_id varchar(36) REFERENCES journals(id),
  suspense_journal_id varchar(36) REFERENCES journals(id),
  charge_amount numeric(20,6),
  charge_invoice_id varchar(36) REFERENCES invoices(id),
  bank_charge_transaction_id varchar(36) REFERENCES bank_transactions(id),
  bank_charge_journal_id varchar(36) REFERENCES journals(id),
  approval_request_id varchar(36) REFERENCES approval_requests(id),
  requested_by_user_id varchar(36) REFERENCES security_users(id),
  requested_at timestamptz,
  decided_by_user_id varchar(36) REFERENCES security_users(id),
  decided_at timestamptz,
  decision_note text,
  posted_by_user_id varchar(36) REFERENCES security_users(id),
  posted_at timestamptz,
  created_by_user_id varchar(36) REFERENCES security_users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_bank_cheque_bounces_amount CHECK (amount > 0),
  CONSTRAINT ck_bank_cheque_bounces_status CHECK (status IN ('open','pending_approval','reversed','parked','dismissed')),
  CONSTRAINT ck_bank_cheque_bounces_link CHECK (
    (link_status = 'linked' AND deposit_transaction_id IS NOT NULL AND receipt_id IS NOT NULL AND customer_id IS NOT NULL)
    OR (link_status = 'no_receipt' AND deposit_transaction_id IS NOT NULL AND receipt_id IS NULL)
    OR (link_status = 'unlinked' AND deposit_transaction_id IS NULL AND receipt_id IS NULL)
  ),
  CONSTRAINT ck_bank_cheque_bounces_linked_by CHECK (linked_by IN ('auto','manual')),
  CONSTRAINT ck_bank_cheque_bounces_via CHECK (detected_via IN ('import','classify','scan')),
  CONSTRAINT ck_bank_cheque_bounces_reversed CHECK (status <> 'reversed' OR (link_status = 'linked' AND receipt_reversal_journal_id IS NOT NULL)),
  CONSTRAINT ck_bank_cheque_bounces_pending CHECK (status <> 'pending_approval' OR (link_status = 'linked' AND approval_request_id IS NOT NULL)),
  CONSTRAINT ck_bank_cheque_bounces_parked CHECK (status <> 'parked' OR suspense_journal_id IS NOT NULL),
  CONSTRAINT ck_bank_cheque_bounces_dismissed CHECK (status <> 'dismissed' OR length(btrim(coalesce(reason, ''))) >= 3),
  CONSTRAINT ck_bank_cheque_bounces_charge CHECK (charge_amount IS NULL OR charge_amount > 0)
);

-- One bounce record per bank line (detection on import, classification and scans cannot record it twice).
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_cheque_bounces_line ON bank_cheque_bounces (bounce_transaction_id);
-- A deposit is returned at most once (a re-presented cheque is a new deposit); a dismissed record frees it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_cheque_bounces_deposit
  ON bank_cheque_bounces (deposit_transaction_id) WHERE deposit_transaction_id IS NOT NULL AND status <> 'dismissed';
-- A receipt is reversed for at most one bounce (pending or done).
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_cheque_bounces_receipt_live
  ON bank_cheque_bounces (receipt_id) WHERE receipt_id IS NOT NULL AND status IN ('pending_approval','reversed');
-- The bank's return charge line is booked for at most one bounce.
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_cheque_bounces_charge_line
  ON bank_cheque_bounces (bank_charge_transaction_id) WHERE bank_charge_transaction_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_bank_cheque_bounces_entity_status ON bank_cheque_bounces (legal_entity_id, status, bounce_date DESC);
CREATE INDEX IF NOT EXISTS ix_bank_cheque_bounces_receipt ON bank_cheque_bounces (receipt_id);

-- Permissions: the maker requests the reversal (and parks, links, dismisses, scans); the checker approves or rejects.
INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'bank.bounce.manage', 'Handle bounced cheques: reverse the receipt, park in suspense, link, dismiss (maker)'),
    (gen_random_uuid()::text, 'bank.bounce.approve', 'Approve or reject the reversal of a bounced cheque''s receipt (checker)')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'bank.bounce.manage'
WHERE source.code = 'bank.review'
ON CONFLICT (role_id, permission_id) DO NOTHING;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'bank.bounce.approve'
WHERE source.code = 'bank.reconcile'
ON CONFLICT (role_id, permission_id) DO NOTHING;

COMMIT;
