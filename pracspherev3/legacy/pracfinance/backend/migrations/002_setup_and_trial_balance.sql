BEGIN;

CREATE TABLE financial_years (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(80) NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    CHECK (end_date >= start_date),
    UNIQUE (legal_entity_id, start_date, end_date)
);
CREATE INDEX ix_financial_years_legal_entity_id ON financial_years(legal_entity_id);

ALTER TABLE periods ADD COLUMN financial_year_id varchar(36) NULL REFERENCES financial_years(id);
CREATE INDEX ix_periods_financial_year_id ON periods(financial_year_id);

ALTER TABLE accounts ADD COLUMN account_type varchar(20);
UPDATE accounts SET account_type = 'asset' WHERE account_type IS NULL;
ALTER TABLE accounts ALTER COLUMN account_type SET NOT NULL;
ALTER TABLE accounts ADD CONSTRAINT ck_accounts_account_type
    CHECK (account_type IN ('asset', 'liability', 'equity', 'income', 'expense'));

COMMIT;
