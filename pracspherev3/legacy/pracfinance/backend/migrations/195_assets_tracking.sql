BEGIN;

-- Feature Upgrade 7: asset tracking in PracAssets (AssetTiger parity, built for India)
-- (docs/architecture/FU7-ASSET-TRACKING.md, spec/APP-09-ASSETS.md "FU7 note").
--
-- Who has an asset, where it is, its state (checked out, leased, under repair, broken, lost, sold, donated, disposed), reservations,
-- maintenance (AMC / repair work), warranties, contracts (AMC, CMC, software licences), insurance, funding, custom events, linked assets.
-- Masters: sites (Indian state code, PIN code, GSTIN), locations, departments, persons/employees, customers (lessees), sub-categories.
--
-- Additive only and re-runnable: CREATE ... IF NOT EXISTS, ADD COLUMN IF NOT EXISTS, constraints guarded by name.
-- Tracking never posts to the ledger: a sale, donation or disposal in tracking is a record; the books disposal stays the Dispose action
-- (assets.post), and the alerts list any asset whose tracking and books disagree.

CREATE TABLE IF NOT EXISTS asset_sites (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(120) NOT NULL,
    description varchar(255),
    address1 varchar(200),
    address2 varchar(200),
    city varchar(80),
    state_code varchar(2),                       -- GST state code (36 = Telangana)
    pincode varchar(6),
    gstin varchar(15),                           -- the GST registration of this place of business, when it has its own
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_asset_sites_entity_name UNIQUE (legal_entity_id, name)
);

CREATE TABLE IF NOT EXISTS asset_locations (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    site_id varchar(36) NOT NULL REFERENCES asset_sites(id),
    name varchar(120) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_asset_locations_site_name UNIQUE (site_id, name)
);

CREATE TABLE IF NOT EXISTS asset_departments (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(120) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_asset_departments_entity_name UNIQUE (legal_entity_id, name)
);

CREATE TABLE IF NOT EXISTS asset_persons (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(160) NOT NULL,
    employee_id varchar(40),
    title varchar(120),
    phone varchar(20),
    email varchar(160),
    site_id varchar(36) REFERENCES asset_sites(id),
    location_id varchar(36) REFERENCES asset_locations(id),
    department_id varchar(36) REFERENCES asset_departments(id),
    notes text,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_asset_persons_entity_employee ON asset_persons (legal_entity_id, employee_id) WHERE employee_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS asset_customers (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(160) NOT NULL,
    company varchar(200),
    address1 varchar(200),
    address2 varchar(200),
    city varchar(80),
    state_code varchar(2),
    pincode varchar(6),
    gstin varchar(15),
    phone varchar(20),
    email varchar(160),
    notes text,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS asset_sub_categories (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    asset_class_id varchar(36) NOT NULL REFERENCES asset_classes(id),
    name varchar(120) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_asset_sub_categories_class_name UNIQUE (asset_class_id, name)
);

CREATE TABLE IF NOT EXISTS asset_funds (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(160) NOT NULL,
    description text,
    budget numeric(20, 2),                       -- optional purchase budget (a capex head, a grant, a CSR fund)
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_asset_funds_entity_name UNIQUE (legal_entity_id, name)
);

CREATE TABLE IF NOT EXISTS asset_custom_events (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(80) NOT NULL,                   -- 'Retired', 'Out of service', 'In storage' ...
    status_label varchar(80) NOT NULL,           -- the tracking status the asset shows after the event
    fields_json jsonb,                           -- [{"key": "reason", "label": "Reason", "type": "text", "required": true}]
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_asset_custom_events_entity_name UNIQUE (legal_entity_id, name)
);

ALTER TABLE assets ADD COLUMN IF NOT EXISTS track_status varchar(20) NOT NULL DEFAULT 'available';
ALTER TABLE assets ADD COLUMN IF NOT EXISTS custom_status varchar(80);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS brand varchar(120);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS model varchar(120);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS serial_no varchar(120);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS purchased_from varchar(200);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS site_id varchar(36) REFERENCES asset_sites(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS location_id varchar(36) REFERENCES asset_locations(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS department_id varchar(36) REFERENCES asset_departments(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS sub_category_id varchar(36) REFERENCES asset_sub_categories(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS person_id varchar(36) REFERENCES asset_persons(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS customer_id varchar(36) REFERENCES asset_customers(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS due_on date;                        -- current check-out or lease return date
ALTER TABLE assets ADD COLUMN IF NOT EXISTS parent_asset_id varchar(36) REFERENCES assets(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS transact_as_whole boolean NOT NULL DEFAULT false;
ALTER TABLE assets ADD COLUMN IF NOT EXISTS fund_id varchar(36) REFERENCES asset_funds(id);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS funding_amount numeric(20, 2);
ALTER TABLE assets ADD COLUMN IF NOT EXISTS itc_claimed numeric(20, 2);         -- GST input tax credit taken on purchase (s.18(6) on sale)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_assets_track_status') THEN
        ALTER TABLE assets ADD CONSTRAINT ck_assets_track_status CHECK (track_status IN (
            'available', 'checked_out', 'leased', 'under_repair', 'broken', 'lost', 'custom', 'sold', 'donated', 'disposed'));
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS ix_assets_person_id ON assets (person_id) WHERE person_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_assets_parent_asset_id ON assets (parent_asset_id) WHERE parent_asset_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS asset_tracking_events (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    batch_id varchar(36) NOT NULL,               -- one action on several assets (or a parent and its linked children) shares a batch
    kind varchar(20) NOT NULL,
    event_date date NOT NULL,
    due_on date,
    person_id varchar(36) REFERENCES asset_persons(id),
    customer_id varchar(36) REFERENCES asset_customers(id),
    site_id varchar(36) REFERENCES asset_sites(id),
    location_id varchar(36) REFERENCES asset_locations(id),
    department_id varchar(36) REFERENCES asset_departments(id),
    custom_event_id varchar(36) REFERENCES asset_custom_events(id),
    status_before varchar(20) NOT NULL,
    status_after varchar(20) NOT NULL,
    amount numeric(20, 2),                       -- sale value, repair cost, lease rent
    party varchar(200),                          -- buyer, donee, repairer
    detail_json jsonb,                           -- where it was before, GST guidance on a sale / loss, custom event fields
    note text,
    recorded_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_asset_tracking_events_kind CHECK (kind IN (
        'check_out', 'check_in', 'lease', 'lease_return', 'lost', 'found', 'repair', 'repair_done', 'broken', 'move', 'reserve',
        'sell', 'donate', 'dispose', 'custom'))
);
CREATE INDEX IF NOT EXISTS ix_asset_tracking_events_asset ON asset_tracking_events (asset_id, event_date DESC);
CREATE INDEX IF NOT EXISTS ix_asset_tracking_events_entity_date ON asset_tracking_events (legal_entity_id, event_date DESC);

CREATE TABLE IF NOT EXISTS asset_reservations (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    start_date date NOT NULL,
    end_date date NOT NULL,
    person_id varchar(36) REFERENCES asset_persons(id),
    customer_id varchar(36) REFERENCES asset_customers(id),
    site_id varchar(36) REFERENCES asset_sites(id),
    location_id varchar(36) REFERENCES asset_locations(id),
    purpose text,
    status varchar(12) NOT NULL DEFAULT 'reserved',
    created_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_asset_reservations_dates CHECK (end_date >= start_date),
    CONSTRAINT ck_asset_reservations_status CHECK (status IN ('reserved', 'cancelled', 'fulfilled'))
);
CREATE INDEX IF NOT EXISTS ix_asset_reservations_asset ON asset_reservations (asset_id, start_date);

CREATE TABLE IF NOT EXISTS asset_maintenances (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    title varchar(200) NOT NULL,
    details text,
    due_date date NOT NULL,
    maintained_by varchar(200),                  -- the AMC vendor or the in-house person
    vendor_gstin varchar(15),
    status varchar(12) NOT NULL DEFAULT 'scheduled',
    completed_on date,
    cost numeric(20, 2),
    repeat_every integer,                        -- e.g. 3 + 'month' = quarterly preventive maintenance
    repeat_unit varchar(5),
    contract_id varchar(36),                     -- the AMC / CMC it is done under (FK added below once the table exists)
    next_id varchar(36),                         -- the next occurrence created when a repeating one is completed
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_asset_maintenances_status CHECK (status IN ('scheduled', 'in_progress', 'on_hold', 'cancelled', 'completed')),
    CONSTRAINT ck_asset_maintenances_repeat CHECK ((repeat_every IS NULL AND repeat_unit IS NULL)
        OR (repeat_every BETWEEN 1 AND 365 AND repeat_unit IN ('day', 'week', 'month', 'year')))
);
CREATE INDEX IF NOT EXISTS ix_asset_maintenances_entity_due ON asset_maintenances (legal_entity_id, due_date);

CREATE TABLE IF NOT EXISTS asset_warranties (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    provider varchar(200),
    starts_on date NOT NULL,
    length_months integer NOT NULL,
    expires_on date NOT NULL,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_asset_warranties_length CHECK (length_months BETWEEN 1 AND 600)
);

CREATE TABLE IF NOT EXISTS asset_contracts (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    kind varchar(16) NOT NULL,
    title varchar(200) NOT NULL,
    contract_no varchar(80),
    vendor varchar(200),
    vendor_gstin varchar(15),
    contact varchar(160),
    phone varchar(20),
    cost numeric(20, 2),
    start_date date NOT NULL,
    end_date date,                               -- NULL = no end (a perpetual licence)
    total_seats integer,                         -- software licences
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_asset_contracts_kind CHECK (kind IN ('amc', 'cmc', 'software_licence', 'lease_in', 'rental', 'other')),
    CONSTRAINT ck_asset_contracts_dates CHECK (end_date IS NULL OR end_date >= start_date)
);
CREATE TABLE IF NOT EXISTS asset_contract_assets (
    contract_id varchar(36) NOT NULL REFERENCES asset_contracts(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    PRIMARY KEY (contract_id, asset_id)
);
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_asset_maintenances_contract') THEN
        ALTER TABLE asset_maintenances ADD CONSTRAINT fk_asset_maintenances_contract FOREIGN KEY (contract_id) REFERENCES asset_contracts(id);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS asset_insurances (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    title varchar(200) NOT NULL,
    insurer varchar(200) NOT NULL,
    policy_no varchar(80),
    contact varchar(160),
    phone varchar(20),
    coverage text,                               -- fire and special perils, burglary, electronic equipment, motor own damage ...
    sum_insured numeric(20, 2),
    deductible numeric(20, 2),
    premium numeric(20, 2),                      -- including GST
    start_date date NOT NULL,
    end_date date NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_asset_insurances_dates CHECK (end_date >= start_date)
);
CREATE TABLE IF NOT EXISTS asset_insurance_assets (
    insurance_id varchar(36) NOT NULL REFERENCES asset_insurances(id),
    asset_id varchar(36) NOT NULL REFERENCES assets(id),
    PRIMARY KEY (insurance_id, asset_id)
);

CREATE TABLE IF NOT EXISTS asset_tracking_settings (
    legal_entity_id varchar(36) PRIMARY KEY REFERENCES legal_entities(id),
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    events_json jsonb,                           -- events switched off: {"lease": false, "donate": false}; missing = on
    alert_days_json jsonb,                       -- alert windows in days; missing = tracking.DEFAULT_ALERT_DAYS
    updated_at timestamptz NOT NULL DEFAULT now()
);

COMMIT;
