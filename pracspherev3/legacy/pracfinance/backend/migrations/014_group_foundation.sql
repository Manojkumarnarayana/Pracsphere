BEGIN;

CREATE TABLE reporting_groups (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    code varchar(40) NOT NULL,
    name varchar(160) NOT NULL,
    reporting_currency varchar(3) NOT NULL DEFAULT 'INR',
    status varchar(24) NOT NULL DEFAULT 'draft',
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organisation_id, code),
    CHECK (status IN ('draft','active','archived'))
);
CREATE INDEX ix_reporting_groups_organisation_id ON reporting_groups(organisation_id);

CREATE TABLE group_entities (
    id varchar(36) PRIMARY KEY,
    group_id varchar(36) NOT NULL REFERENCES reporting_groups(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    ownership_pct numeric(7,4) NOT NULL DEFAULT 100,
    consolidation_method varchar(24) NOT NULL DEFAULT 'full',
    active boolean NOT NULL DEFAULT true,
    UNIQUE (group_id, legal_entity_id),
    CHECK (ownership_pct > 0 AND ownership_pct <= 100),
    CHECK (consolidation_method IN ('full','equity','proportionate'))
);
CREATE INDEX ix_group_entities_group_id ON group_entities(group_id);
CREATE INDEX ix_group_entities_legal_entity_id ON group_entities(legal_entity_id);

CREATE TABLE group_account_maps (
    id varchar(36) PRIMARY KEY,
    group_id varchar(36) NOT NULL REFERENCES reporting_groups(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    account_id varchar(36) NOT NULL REFERENCES accounts(id),
    group_account_code varchar(80) NOT NULL,
    group_account_name varchar(160) NOT NULL,
    UNIQUE (group_id, legal_entity_id, account_id)
);
CREATE INDEX ix_group_account_maps_group_id ON group_account_maps(group_id);
CREATE INDEX ix_group_account_maps_legal_entity_id ON group_account_maps(legal_entity_id);
CREATE INDEX ix_group_account_maps_account_id ON group_account_maps(account_id);

CREATE TABLE intercompany_pairs (
    id varchar(36) PRIMARY KEY,
    group_id varchar(36) NOT NULL REFERENCES reporting_groups(id),
    entity_a_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    entity_b_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    note text,
    UNIQUE (group_id, entity_a_id, entity_b_id),
    CHECK (entity_a_id <> entity_b_id)
);
CREATE INDEX ix_intercompany_pairs_group_id ON intercompany_pairs(group_id);

CREATE TABLE elimination_entries (
    id varchar(36) PRIMARY KEY,
    group_id varchar(36) NOT NULL REFERENCES reporting_groups(id),
    effective_date date NOT NULL,
    description varchar(255) NOT NULL,
    debit_group_account_code varchar(80) NOT NULL,
    credit_group_account_code varchar(80) NOT NULL,
    amount numeric(20,6) NOT NULL,
    source_type varchar(80),
    source_id varchar(120),
    status varchar(24) NOT NULL DEFAULT 'draft',
    posted_at timestamptz,
    CHECK (amount > 0),
    CHECK (debit_group_account_code <> credit_group_account_code),
    CHECK (status IN ('draft','posted','reversed'))
);
CREATE INDEX ix_elimination_entries_group_id ON elimination_entries(group_id);
CREATE INDEX ix_elimination_entries_effective_date ON elimination_entries(effective_date);

CREATE TABLE consolidation_runs (
    id varchar(36) PRIMARY KEY,
    group_id varchar(36) NOT NULL REFERENCES reporting_groups(id),
    period_start date NOT NULL,
    period_end date NOT NULL,
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (group_id, period_start, period_end, version),
    CHECK (period_end >= period_start),
    CHECK (version > 0)
);
CREATE INDEX ix_consolidation_runs_group_id ON consolidation_runs(group_id);

COMMIT;
