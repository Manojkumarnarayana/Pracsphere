BEGIN;

CREATE TABLE bank_accounts (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    ledger_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    name varchar(200) NOT NULL,
    bank_name varchar(160),
    account_number_masked varchar(64),
    currency varchar(3) NOT NULL DEFAULT 'INR',
    active boolean NOT NULL DEFAULT true,
    UNIQUE (legal_entity_id, name)
);
CREATE INDEX ix_bank_accounts_organisation_id ON bank_accounts(organisation_id);
CREATE INDEX ix_bank_accounts_legal_entity_id ON bank_accounts(legal_entity_id);

CREATE TABLE bank_statements (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    bank_account_id varchar(36) NOT NULL REFERENCES bank_accounts(id),
    source_filename varchar(255),
    source_type varchar(40) NOT NULL DEFAULT 'manual',
    statement_start date,
    statement_end date,
    opening_balance numeric(20,6),
    closing_balance numeric(20,6),
    currency varchar(3) NOT NULL,
    content_fingerprint varchar(64) NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (bank_account_id, content_fingerprint)
);
CREATE INDEX ix_bank_statements_bank_account_id ON bank_statements(bank_account_id);

CREATE TABLE bank_transactions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    bank_account_id varchar(36) NOT NULL REFERENCES bank_accounts(id),
    statement_id varchar(36) NOT NULL REFERENCES bank_statements(id),
    transaction_date date NOT NULL,
    value_date date,
    description text NOT NULL,
    reference varchar(180),
    amount numeric(20,6) NOT NULL,
    currency varchar(3) NOT NULL,
    transaction_fingerprint varchar(64) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'staged',
    category varchar(120),
    is_bank_charge boolean NOT NULL DEFAULT false,
    matched_source_type varchar(80),
    matched_source_id varchar(120),
    journal_id varchar(36) REFERENCES journals(id),
    reconciled_at timestamptz,
    CHECK (amount <> 0),
    CHECK (status IN ('staged','reviewed','matched','posted','reconciled','ignored')),
    UNIQUE (bank_account_id, transaction_fingerprint)
);
CREATE INDEX ix_bank_transactions_bank_account_id ON bank_transactions(bank_account_id);
CREATE INDEX ix_bank_transactions_statement_id ON bank_transactions(statement_id);
CREATE INDEX ix_bank_transactions_transaction_date ON bank_transactions(transaction_date);

CREATE TABLE bank_reconciliations (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    bank_account_id varchar(36) NOT NULL REFERENCES bank_accounts(id),
    statement_date date NOT NULL,
    statement_balance numeric(20,6) NOT NULL,
    ledger_balance numeric(20,6) NOT NULL,
    difference numeric(20,6) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'draft',
    completed_at timestamptz,
    CHECK (status IN ('draft','completed','reopened'))
);
CREATE INDEX ix_bank_reconciliations_bank_account_id ON bank_reconciliations(bank_account_id);

COMMIT;
