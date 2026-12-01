BEGIN;

-- GST rule data and the party GSTIN map (PAM-026; PAM-GST-01 to PAM-GST-09, decision D9). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- Rule data lives in `tax` territory and is versioned, effective-dated DATA (never code): a rule set has a version and a status
-- (draft, reviewed, active, retired), its rates are append-only rows with effective dates, and a change is a NEW rule set version, never an update
-- in place. The shipped pack is a `global` rule set in status `draft`: it is a template a company adopts into its own organisation (a copy in
-- status `draft`), and only that copy can be marked `reviewed` or `active`, by a named person holding `tax.approve`.

CREATE TABLE IF NOT EXISTS gst_rule_sets (
    id varchar(36) PRIMARY KEY,
    scope varchar(12) NOT NULL,
    organisation_id varchar(36) REFERENCES organisations(id),
    name varchar(160) NOT NULL,
    version integer NOT NULL,
    status varchar(10) NOT NULL DEFAULT 'draft',
    source_reference text NOT NULL,
    notes text,
    derived_from_id varchar(36) REFERENCES gst_rule_sets(id),
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    reviewed_by_user_id varchar(36) REFERENCES security_users(id),
    reviewed_at timestamptz,
    review_note text,
    CONSTRAINT ck_gst_rule_sets_scope CHECK (scope IN ('global', 'organisation')),
    CONSTRAINT ck_gst_rule_sets_status CHECK (status IN ('draft', 'reviewed', 'active', 'retired')),
    CONSTRAINT ck_gst_rule_sets_version CHECK (version >= 1),
    CONSTRAINT ck_gst_rule_sets_owner CHECK ((scope = 'global' AND organisation_id IS NULL) OR (scope = 'organisation' AND organisation_id IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_gst_rule_sets_version ON gst_rule_sets (scope, COALESCE(organisation_id, ''), name, version);
-- one active rule set per organisation: activating a new one retires the old one in the same transaction
CREATE UNIQUE INDEX IF NOT EXISTS uq_gst_rule_sets_one_active ON gst_rule_sets (organisation_id) WHERE scope = 'organisation' AND status = 'active';
CREATE INDEX IF NOT EXISTS ix_gst_rule_sets_org ON gst_rule_sets (organisation_id, status);

-- Only the status and review fields of a rule set may change; its identity, version and source never do. `retired` is final.
CREATE OR REPLACE FUNCTION gst_rule_sets_guard() RETURNS trigger AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'gst_rule_sets rows are never deleted (retire the rule set instead)' USING ERRCODE = '55000';
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.scope IS DISTINCT FROM OLD.scope OR NEW.organisation_id IS DISTINCT FROM OLD.organisation_id
       OR NEW.name IS DISTINCT FROM OLD.name OR NEW.version IS DISTINCT FROM OLD.version OR NEW.source_reference IS DISTINCT FROM OLD.source_reference
       OR NEW.derived_from_id IS DISTINCT FROM OLD.derived_from_id OR NEW.created_by_user_id IS DISTINCT FROM OLD.created_by_user_id
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'a GST rule set cannot be edited in place: create a new version' USING ERRCODE = '55000';
    END IF;
    IF OLD.status = 'retired' AND NEW.status IS DISTINCT FROM OLD.status THEN
        RAISE EXCEPTION 'a retired GST rule set stays retired' USING ERRCODE = '55000';
    END IF;
    RETURN NEW;
END;
$fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_gst_rule_sets_guard ON gst_rule_sets;
CREATE TRIGGER trg_gst_rule_sets_guard BEFORE UPDATE OR DELETE ON gst_rule_sets FOR EACH ROW EXECUTE FUNCTION gst_rule_sets_guard();

-- Rates: append-only. A row says what the rates of an HSN/SAC prefix (or a category) are from `effective_from` (to `effective_to` when given).
-- The engine takes the covering row with the longest prefix, then the latest `effective_from`, then the highest rule set version, so a rate change is a
-- new row (in a new rule set version) and an invoice is always judged by its own date.
CREATE TABLE IF NOT EXISTS gst_rates (
    id varchar(36) PRIMARY KEY,
    rule_set_id varchar(36) NOT NULL REFERENCES gst_rule_sets(id),
    code_prefix varchar(8),
    category varchar(40),
    description text,
    cgst_rate numeric(7,4) NOT NULL,
    sgst_rate numeric(7,4) NOT NULL,
    igst_rate numeric(7,4) NOT NULL,
    cess_rate numeric(7,4) NOT NULL DEFAULT 0,
    effective_from date NOT NULL,
    effective_to date,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_gst_rates_key CHECK ((code_prefix IS NOT NULL AND code_prefix ~ '^[0-9]{2,8}$') OR (code_prefix IS NULL AND category IS NOT NULL)),
    CONSTRAINT ck_gst_rates_range CHECK (cgst_rate >= 0 AND sgst_rate >= 0 AND igst_rate >= 0 AND cess_rate >= 0 AND igst_rate <= 100 AND cess_rate <= 1000),
    CONSTRAINT ck_gst_rates_split CHECK (cgst_rate = sgst_rate AND igst_rate = cgst_rate + sgst_rate),
    CONSTRAINT ck_gst_rates_dates CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
CREATE INDEX IF NOT EXISTS ix_gst_rates_set ON gst_rates (rule_set_id, code_prefix);

-- HSN/SAC reference data: append-only; `organisation_id` is NULL for a shipped list and set for a list a company loaded. Nothing is shipped today.
CREATE TABLE IF NOT EXISTS gst_hsn_reference (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) REFERENCES organisations(id),
    code varchar(8) NOT NULL,
    kind varchar(3) NOT NULL,
    description text NOT NULL,
    effective_from date NOT NULL,
    effective_to date,
    source_reference text,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_gst_hsn_code CHECK (code ~ '^[0-9]{2,8}$'),
    CONSTRAINT ck_gst_hsn_kind CHECK (kind IN ('hsn', 'sac')),
    CONSTRAINT ck_gst_hsn_dates CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_gst_hsn_reference ON gst_hsn_reference (COALESCE(organisation_id, ''), code, effective_from);

-- The history of a rule set: who adopted, reviewed, activated or retired it, and why. Append-only.
CREATE TABLE IF NOT EXISTS gst_rule_set_events (
    id varchar(36) PRIMARY KEY,
    seq bigint GENERATED ALWAYS AS IDENTITY,
    rule_set_id varchar(36) NOT NULL REFERENCES gst_rule_sets(id),
    organisation_id varchar(36) REFERENCES organisations(id),
    action varchar(12) NOT NULL,
    from_status varchar(10),
    to_status varchar(10),
    actor_user_id varchar(36) REFERENCES security_users(id),
    note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_gst_rule_set_events_action CHECK (action IN ('seed', 'adopt', 'version', 'review', 'activate', 'retire'))
);
CREATE INDEX IF NOT EXISTS ix_gst_rule_set_events_set ON gst_rule_set_events (rule_set_id, seq);

CREATE OR REPLACE FUNCTION gst_append_only() RETURNS trigger AS $fn$
BEGIN
    RAISE EXCEPTION '% is append-only (% refused)', TG_TABLE_NAME, TG_OP USING ERRCODE = '55000';
END;
$fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_gst_rates_row ON gst_rates;
CREATE TRIGGER trg_gst_rates_row BEFORE UPDATE OR DELETE ON gst_rates FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_gst_rates_truncate ON gst_rates;
CREATE TRIGGER trg_gst_rates_truncate BEFORE TRUNCATE ON gst_rates FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_gst_hsn_reference_row ON gst_hsn_reference;
CREATE TRIGGER trg_gst_hsn_reference_row BEFORE UPDATE OR DELETE ON gst_hsn_reference FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_gst_hsn_reference_truncate ON gst_hsn_reference;
CREATE TRIGGER trg_gst_hsn_reference_truncate BEFORE TRUNCATE ON gst_hsn_reference FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_gst_rule_set_events_row ON gst_rule_set_events;
CREATE TRIGGER trg_gst_rule_set_events_row BEFORE UPDATE OR DELETE ON gst_rule_set_events FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_gst_rule_set_events_truncate ON gst_rule_set_events;
CREATE TRIGGER trg_gst_rule_set_events_truncate BEFORE TRUNCATE ON gst_rule_set_events FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();

-- ---------------------------------------------------------------------------------------------------------------
-- The shipped starter pack: a GLOBAL rule set in status `draft`, unreviewed. It is a template for a reviewer, not an assurance of any rate.
-- The author of this pack has NOT checked it against the current CBIC notifications. The rows are illustrative 18 percent entries.
-- ---------------------------------------------------------------------------------------------------------------
INSERT INTO gst_rule_sets (id, scope, organisation_id, name, version, status, source_reference, notes) VALUES
    ('pam-gst-starter-pack-v1', 'global', NULL, 'PracAutoMate GST starter pack', 1, 'draft',
     'UNVERIFIED starter data compiled by the PracAutoMate assistant author. It has not been checked against any CBIC rate notification or the HSN/SAC schedules. A qualified reviewer must verify every row against the notifications in force before marking an adopted copy reviewed.',
     'Illustrative: a handful of 18 percent entries so the engine has data to show. Not a complete rate schedule. Add or correct rows by creating a new rule set version.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO gst_rates (id, rule_set_id, code_prefix, category, description, cgst_rate, sgst_rate, igst_rate, cess_rate, effective_from) VALUES
    ('pam-gst-rate-8471', 'pam-gst-starter-pack-v1', '8471', NULL, 'Automatic data processing machines (illustrative)', 9, 9, 18, 0, DATE '2017-07-01'),
    ('pam-gst-rate-8517', 'pam-gst-starter-pack-v1', '8517', NULL, 'Telephone sets and communication apparatus (illustrative)', 9, 9, 18, 0, DATE '2017-07-01'),
    ('pam-gst-rate-9403', 'pam-gst-starter-pack-v1', '9403', NULL, 'Other furniture and parts (illustrative)', 9, 9, 18, 0, DATE '2017-07-01'),
    ('pam-gst-rate-9983', 'pam-gst-starter-pack-v1', '9983', NULL, 'Other professional, technical and business services (illustrative)', 9, 9, 18, 0, DATE '2017-07-01'),
    ('pam-gst-rate-9987', 'pam-gst-starter-pack-v1', '9987', NULL, 'Maintenance, repair and installation services (illustrative)', 9, 9, 18, 0, DATE '2017-07-01'),
    ('pam-gst-rate-9985', 'pam-gst-starter-pack-v1', '9985', NULL, 'Support services (illustrative)', 9, 9, 18, 0, DATE '2017-07-01')
ON CONFLICT (id) DO NOTHING;

INSERT INTO gst_rule_set_events (id, rule_set_id, organisation_id, action, from_status, to_status, note)
SELECT 'pam-gst-event-seed-v1', 'pam-gst-starter-pack-v1', NULL, 'seed', NULL, 'draft', 'Shipped with migration 115 as an unreviewed starter pack'
WHERE NOT EXISTS (SELECT 1 FROM gst_rule_set_events WHERE id = 'pam-gst-event-seed-v1');

-- ---------------------------------------------------------------------------------------------------------------
-- The GSTIN of a supplier or customer (PAM-GST-09): `suppliers` has no GSTIN column, and purchase-register matching cannot work without one.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_party_gstin (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    party_kind varchar(8) NOT NULL,
    party_id varchar(36) NOT NULL,
    display_name varchar(200) NOT NULL,
    gstin varchar(15) NOT NULL,
    source varchar(10) NOT NULL DEFAULT 'manual',
    verified boolean NOT NULL DEFAULT false,
    verified_by_user_id varchar(36) REFERENCES security_users(id),
    verified_at timestamptz,
    active boolean NOT NULL DEFAULT true,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_party_gstin_kind CHECK (party_kind IN ('supplier', 'customer')),
    CONSTRAINT ck_pam_party_gstin_source CHECK (source IN ('manual', 'voucher', 'import')),
    CONSTRAINT ck_pam_party_gstin_gstin CHECK (gstin ~ '^[0-9A-Z]{15}$')
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_party_gstin_party ON pam_party_gstin (legal_entity_id, party_kind, party_id) WHERE active;
CREATE INDEX IF NOT EXISTS ix_pam_party_gstin_gstin ON pam_party_gstin (legal_entity_id, gstin);

COMMIT;
