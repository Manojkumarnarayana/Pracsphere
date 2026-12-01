BEGIN;

-- Feature Upgrade 5, Part 05 (5.1): chart of accounts hierarchy and account properties (docs/architecture/FU5-05-COA-OPENING-TB-BACKEND.md).
--
--   account_groups   a tree per company: kind group | sub_group, the account type of the branch (a child has its parent's type), an optional
--                    Schedule III head (one of app/modules/financials/heads.py HEADS, checked by the application: no second list here),
--                    sort_order, active. seed_key marks the rows the default tree made ('type:<account_type>', 'unmapped:<account_type>',
--                    'head:<account_type>:<head>') so seeding is idempotent; rows a person adds have none.
--   accounts         gain group_id, normal_balance (debit | credit; back-filled from account_type, a trigger fills it on insert when NULL),
--                    is_control + control_module (a sub-ledger control account: a manual journal may not post to it), gst_tag, tds_tag,
--                    cost_centre_required (a manual journal line on it needs a cost_centre dimension).
--
-- The default tree and the control / tax flags are seeded by the application (app/accounting/accounts/hierarchy.py seed_entity), once per
-- company, because the Schedule III heads and the PracFinancials mapping are read in Python. Re-runnable: IF NOT EXISTS, DROP ... IF EXISTS + ADD.

CREATE TABLE IF NOT EXISTS account_groups (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    parent_id varchar(36) REFERENCES account_groups(id),
    code varchar(80) NOT NULL,
    name varchar(200) NOT NULL,
    kind varchar(12) NOT NULL DEFAULT 'sub_group',
    account_type varchar(20) NOT NULL,
    schedule_iii_head varchar(40),
    sort_order integer NOT NULL DEFAULT 0,
    active boolean NOT NULL DEFAULT true,
    seed_key varchar(80),
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_account_groups_entity_code UNIQUE (legal_entity_id, code),
    CONSTRAINT ck_account_groups_kind CHECK (kind IN ('group', 'sub_group')),
    CONSTRAINT ck_account_groups_account_type CHECK (account_type IN ('asset', 'liability', 'equity', 'income', 'expense')),
    CONSTRAINT ck_account_groups_not_own_parent CHECK (parent_id IS NULL OR parent_id <> id)
);
CREATE INDEX IF NOT EXISTS ix_account_groups_entity_parent ON account_groups (legal_entity_id, parent_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_account_groups_entity_seed_key ON account_groups (legal_entity_id, seed_key) WHERE seed_key IS NOT NULL;

ALTER TABLE accounts ADD COLUMN IF NOT EXISTS group_id varchar(36) REFERENCES account_groups(id);
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS normal_balance varchar(6);
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS is_control boolean NOT NULL DEFAULT false;
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS control_module varchar(16);
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS gst_tag varchar(24);
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS tds_tag varchar(24);
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS cost_centre_required boolean NOT NULL DEFAULT false;
CREATE INDEX IF NOT EXISTS ix_accounts_group_id ON accounts (group_id) WHERE group_id IS NOT NULL;

UPDATE accounts SET normal_balance = CASE WHEN account_type IN ('asset', 'expense') THEN 'debit' ELSE 'credit' END WHERE normal_balance IS NULL;

CREATE OR REPLACE FUNCTION accounts_default_normal_balance() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.normal_balance IS NULL THEN
        NEW.normal_balance := CASE WHEN NEW.account_type IN ('asset', 'expense') THEN 'debit' ELSE 'credit' END;
    END IF;
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS trg_accounts_default_normal_balance ON accounts;
CREATE TRIGGER trg_accounts_default_normal_balance BEFORE INSERT OR UPDATE OF normal_balance ON accounts
    FOR EACH ROW EXECUTE FUNCTION accounts_default_normal_balance();

ALTER TABLE accounts ALTER COLUMN normal_balance SET NOT NULL;
ALTER TABLE accounts DROP CONSTRAINT IF EXISTS ck_accounts_normal_balance;
ALTER TABLE accounts ADD CONSTRAINT ck_accounts_normal_balance CHECK (normal_balance IN ('debit', 'credit'));
ALTER TABLE accounts DROP CONSTRAINT IF EXISTS ck_accounts_control_module;
ALTER TABLE accounts ADD CONSTRAINT ck_accounts_control_module CHECK (
    (is_control AND control_module IN ('BANK', 'CASH', 'BILLING', 'PAYABLES', 'EXPENSES', 'INVENTORY', 'ASSETS', 'TAX'))
    OR (NOT is_control AND control_module IS NULL)
);

COMMIT;
