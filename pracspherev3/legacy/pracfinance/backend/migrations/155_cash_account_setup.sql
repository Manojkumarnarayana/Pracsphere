BEGIN;

-- Feature Upgrade 2, Part 09 (B12): cash account setup (docs/architecture/FU2-09-CASH-ACCOUNTS-AND-CREDIT-TERMS.md; data model approved in
-- prompts/featureupgrade2/03A-APPROVED-DATA-MODEL.md, section B12, with the user's decision 14 of 2026-10-20: the existing permission cash.post).
--
-- cash_accounts (migration 006) had no custodian, opening date or creator, and nothing stopped two live cash accounts on one ledger. The opening
-- balance is NOT stored: it is derived from the ledger (the balance at opened_on - 1), so it cannot disagree with the books. "The ledger is
-- already a bank account's" spans two tables and stays a service check (modules/cash/setup_service.py).
--
-- Re-runnable: ADD COLUMN IF NOT EXISTS, CREATE INDEX IF NOT EXISTS inside a guarded block. Identifiers are at most 63 characters.

ALTER TABLE cash_accounts ADD COLUMN IF NOT EXISTS custodian varchar(160);
ALTER TABLE cash_accounts ADD COLUMN IF NOT EXISTS opened_on date;
ALTER TABLE cash_accounts ADD COLUMN IF NOT EXISTS created_by_user_id varchar(36) REFERENCES security_users(id);
ALTER TABLE cash_accounts ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now();

-- One live (active) cash account per ledger account. Created only when no ledger already has two active cash accounts; otherwise the
-- duplicates are left for a person to deactivate (the service check refuses a new one either way) and the index is created on a later run.
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM cash_accounts WHERE active GROUP BY ledger_account_id HAVING count(*) > 1) THEN
    RAISE NOTICE 'uq_cash_accounts_ledger_live not created: a ledger account has more than one active cash account; deactivate the extras and run 155 again';
  ELSE
    CREATE UNIQUE INDEX IF NOT EXISTS uq_cash_accounts_ledger_live ON cash_accounts (ledger_account_id) WHERE active;
  END IF;
END
$$;

COMMIT;
