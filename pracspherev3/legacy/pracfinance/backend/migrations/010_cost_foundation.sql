BEGIN;

CREATE TABLE cost_centres (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    code varchar(40) NOT NULL,
    name varchar(160) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    UNIQUE (legal_entity_id, code)
);
CREATE INDEX ix_cost_centres_organisation_id ON cost_centres(organisation_id);
CREATE INDEX ix_cost_centres_legal_entity_id ON cost_centres(legal_entity_id);

CREATE TABLE cost_projects (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    code varchar(40) NOT NULL,
    name varchar(160) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    UNIQUE (legal_entity_id, code)
);
CREATE INDEX ix_cost_projects_organisation_id ON cost_projects(organisation_id);
CREATE INDEX ix_cost_projects_legal_entity_id ON cost_projects(legal_entity_id);

CREATE TABLE allocation_pools (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(160) NOT NULL,
    source_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    period_start date NOT NULL,
    period_end date NOT NULL,
    amount numeric(20,6) NOT NULL,
    version integer NOT NULL DEFAULT 1,
    CHECK (period_end >= period_start),
    CHECK (amount >= 0),
    CHECK (version > 0)
);
CREATE INDEX ix_allocation_pools_organisation_id ON allocation_pools(organisation_id);
CREATE INDEX ix_allocation_pools_legal_entity_id ON allocation_pools(legal_entity_id);

CREATE TABLE allocation_drivers (
    id varchar(36) PRIMARY KEY,
    pool_id varchar(36) NOT NULL REFERENCES allocation_pools(id),
    target_type varchar(24) NOT NULL,
    target_id varchar(36) NOT NULL,
    driver_value numeric(20,6) NOT NULL,
    CHECK (target_type IN ('cost_centre','project')),
    CHECK (driver_value >= 0)
);
CREATE INDEX ix_allocation_drivers_pool_id ON allocation_drivers(pool_id);

CREATE TABLE allocation_runs (
    id varchar(36) PRIMARY KEY,
    pool_id varchar(36) NOT NULL REFERENCES allocation_pools(id),
    version integer NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'draft',
    total_allocated numeric(20,6) NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (pool_id, version),
    CHECK (version > 0),
    CHECK (status IN ('draft','completed'))
);
CREATE INDEX ix_allocation_runs_pool_id ON allocation_runs(pool_id);

CREATE TABLE allocation_results (
    id varchar(36) PRIMARY KEY,
    run_id varchar(36) NOT NULL REFERENCES allocation_runs(id),
    target_type varchar(24) NOT NULL,
    target_id varchar(36) NOT NULL,
    driver_value numeric(20,6) NOT NULL,
    allocated_amount numeric(20,6) NOT NULL,
    CHECK (target_type IN ('cost_centre','project')),
    CHECK (driver_value >= 0)
);
CREATE INDEX ix_allocation_results_run_id ON allocation_results(run_id);

COMMIT;
