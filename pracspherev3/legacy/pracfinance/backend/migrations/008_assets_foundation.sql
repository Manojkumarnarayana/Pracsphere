BEGIN;

CREATE TABLE asset_classes (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    code varchar(40) NOT NULL,
    name varchar(160) NOT NULL,
    asset_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    accumulated_depreciation_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    depreciation_expense_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    disposal_gain_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    disposal_loss_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    default_useful_life_months integer NOT NULL,
    depreciation_method varchar(32) NOT NULL DEFAULT 'straight_line',
    UNIQUE (legal_entity_id, code),
    CHECK (default_useful_life_months > 0),
    CHECK (depreciation_method IN ('straight_line'))
);
CREATE INDEX ix_asset_classes_organisation_id ON asset_classes(organisation_id);
CREATE INDEX ix_asset_classes_legal_entity_id ON asset_classes(legal_entity_id);

CREATE TABLE assets (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    asset_class_id varchar(36) NOT NULL REFERENCES asset_classes(id),
    asset_number varchar(80) NOT NULL,
    name varchar(200) NOT NULL,
    acquisition_date date NOT NULL,
    capitalisation_date date NOT NULL,
    acquisition_cost numeric(20,6) NOT NULL,
    residual_value numeric(20,6) NOT NULL DEFAULT 0,
    useful_life_months integer NOT NULL,
    location varchar(160),
    custodian varchar(160),
    status varchar(24) NOT NULL DEFAULT 'draft',
    accumulated_depreciation numeric(20,6) NOT NULL DEFAULT 0,
    impairment_amount numeric(20,6) NOT NULL DEFAULT 0,
    net_book_value numeric(20,6) NOT NULL,
    source_type varchar(80),
    source_id varchar(120),
    capitalisation_journal_id varchar(36) REFERENCES journals(id),
    disposal_journal_id varchar(36) REFERENCES journals(id),
    disposed_at date,
    disposal_proceeds numeric(20,6),
    UNIQUE (legal_entity_id, asset_number),
    CHECK (acquisition_cost > 0),
    CHECK (residual_value >= 0),
    CHECK (residual_value <= acquisition_cost),
    CHECK (useful_life_months > 0),
    CHECK (capitalisation_date >= acquisition_date),
    CHECK (status IN ('draft','active','impaired','disposed'))
);
CREATE INDEX ix_assets_organisation_id ON assets(organisation_id);
CREATE INDEX ix_assets_legal_entity_id ON assets(legal_entity_id);

CREATE TABLE depreciation_runs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    period_end date NOT NULL,
    total_depreciation numeric(20,6) NOT NULL DEFAULT 0,
    journal_id varchar(36) REFERENCES journals(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, period_end)
);
CREATE INDEX ix_depreciation_runs_organisation_id ON depreciation_runs(organisation_id);
CREATE INDEX ix_depreciation_runs_legal_entity_id ON depreciation_runs(legal_entity_id);

CREATE TABLE depreciation_entries (
    id varchar(36) PRIMARY KEY,
    run_id varchar(36) NOT NULL REFERENCES depreciation_runs(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    amount numeric(20,6) NOT NULL,
    CHECK (amount >= 0)
);
CREATE INDEX ix_depreciation_entries_run_id ON depreciation_entries(run_id);
CREATE INDEX ix_depreciation_entries_asset_id ON depreciation_entries(asset_id);

CREATE TABLE asset_events (
    id varchar(36) PRIMARY KEY,
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    event_type varchar(40) NOT NULL,
    event_date date NOT NULL,
    amount numeric(20,6),
    note text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_asset_events_asset_id ON asset_events(asset_id);

COMMIT;
