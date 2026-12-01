BEGIN;

-- Feature Upgrade 6, Part 01, item 1.1: account roles (docs/architecture/FU6-01-BILL-LINES-AND-ACCOUNT-ROLES.md).
--
-- accounts.account_type says only asset/liability/equity/income/expense. The bill-line guard and the FU6 filters need to know which accounts are
-- trade payables, supplier advances, stock, capital work in progress, prepaid, TDS payable, GST RCM payable and revaluation reserve. These are
-- functional roles per company (the same account can hold more than one), not account subtypes. Bank/cash stay derived from their mapping tables
-- and asset-class accounts from asset_classes (app/accounting/account_roles.py: control_accounts).
--
-- Numbered 164 (was 170 on the FU6 branch; renumbered after FU5's 157-163 at the merge).
-- Re-runnable: CREATE TABLE/INDEX IF NOT EXISTS, backfills use ON CONFLICT DO NOTHING. Identifiers are at most 63 characters.

CREATE TABLE IF NOT EXISTS account_roles (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    account_id varchar(36) NOT NULL REFERENCES accounts(id),
    role varchar(40) NOT NULL,
    created_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_account_roles_entity_account_role UNIQUE (legal_entity_id, account_id, role),
    CONSTRAINT ck_account_roles_role CHECK (role IN (
        'trade_payables', 'supplier_advance', 'stock', 'cwip', 'prepaid', 'tds_payable', 'gst_rcm_payable', 'revaluation_reserve'
    ))
);
CREATE INDEX IF NOT EXISTS ix_account_roles_entity_role ON account_roles (legal_entity_id, role);

-- Backfill: every payable account a supplier bill already uses is a trade payables account of that company.
INSERT INTO account_roles (id, organisation_id, legal_entity_id, account_id, role)
SELECT gen_random_uuid()::text, le.organisation_id, b.legal_entity_id, b.payable_account_id, 'trade_payables'
FROM (SELECT DISTINCT legal_entity_id, payable_account_id FROM supplier_bills WHERE payable_account_id IS NOT NULL) b
JOIN legal_entities le ON le.id = b.legal_entity_id
JOIN accounts a ON a.id = b.payable_account_id AND a.legal_entity_id = b.legal_entity_id
ON CONFLICT ON CONSTRAINT uq_account_roles_entity_account_role DO NOTHING;

-- Backfill: every inventory account of an item is a stock account of that company.
INSERT INTO account_roles (id, organisation_id, legal_entity_id, account_id, role)
SELECT gen_random_uuid()::text, le.organisation_id, i.legal_entity_id, i.inventory_account_id, 'stock'
FROM (SELECT DISTINCT legal_entity_id, inventory_account_id FROM inventory_items WHERE inventory_account_id IS NOT NULL) i
JOIN legal_entities le ON le.id = i.legal_entity_id
JOIN accounts a ON a.id = i.inventory_account_id AND a.legal_entity_id = i.legal_entity_id
ON CONFLICT ON CONSTRAINT uq_account_roles_entity_account_role DO NOTHING;

COMMIT;
