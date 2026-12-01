BEGIN;

-- PracAutoMate Tally masters synchronisation and ledger mapping (PAM-020; PAM-TLY-09, PAM-TLY-10, PAM-TLY-11). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01). Additive only.

-- The local database of Tally masters: groups, ledgers, stock items, cost centres and voucher types as TallyPrime last reported them. A master is identified by its GUID;
-- an unchanged ALTERID means unchanged, so importing again writes nothing. A master that disappears from Tally is marked not present, never deleted (a mapping points at it).
CREATE TABLE IF NOT EXISTS pam_tally_masters (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_profile_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    kind varchar(12) NOT NULL,
    name varchar(500) NOT NULL,
    parent varchar(500),
    guid varchar(100) NOT NULL,
    master_id varchar(30),
    alter_id varchar(30),
    opening_balance numeric(20, 2),
    payload_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    present boolean NOT NULL DEFAULT true,
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    last_synced_at timestamptz NOT NULL DEFAULT now(),
    last_changed_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_pam_tally_masters_guid UNIQUE (connector_profile_id, kind, guid),
    CONSTRAINT ck_pam_tally_masters_kind CHECK (kind IN ('group', 'ledger', 'stock_item', 'cost_centre', 'voucher_type'))
);
CREATE INDEX IF NOT EXISTS ix_pam_tally_masters_list ON pam_tally_masters (connector_profile_id, kind, present, name, id);
CREATE INDEX IF NOT EXISTS ix_pam_tally_masters_entity ON pam_tally_masters (organisation_id, legal_entity_id);

-- Which PracFinance account each Tally ledger stands for. Only a person's decision is stored: `confirmed` (with the account) or `rejected` (the suggestion was refused).
-- Suggestions are computed when the list is read, so an account added later is offered at once. One account is confirmed for at most one Tally ledger of a connection.
CREATE TABLE IF NOT EXISTS pam_tally_ledger_map (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_profile_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    master_id varchar(36) NOT NULL REFERENCES pam_tally_masters(id),
    account_id varchar(36) REFERENCES accounts(id),
    status varchar(10) NOT NULL,
    source varchar(12) NOT NULL DEFAULT 'manual',
    suggestion_tier varchar(8),
    suggestion_score numeric(5, 4),
    decided_by_user_id varchar(36) REFERENCES security_users(id),
    decided_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_pam_tally_ledger_map_master UNIQUE (master_id),
    CONSTRAINT ck_pam_tally_ledger_map_status CHECK (status IN ('confirmed', 'rejected')),
    CONSTRAINT ck_pam_tally_ledger_map_source CHECK (source IN ('manual', 'suggested', 'pushed')),
    CONSTRAINT ck_pam_tally_ledger_map_account CHECK ((status = 'confirmed') = (account_id IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_tally_ledger_map_account ON pam_tally_ledger_map (connector_profile_id, account_id) WHERE status = 'confirmed';
CREATE INDEX IF NOT EXISTS ix_pam_tally_ledger_map_entity ON pam_tally_ledger_map (organisation_id, legal_entity_id, status);

-- One row per synchronisation run: what was read or pushed, how it ended and what it counted.
CREATE TABLE IF NOT EXISTS pam_tally_sync_runs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_profile_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    kind varchar(10) NOT NULL,
    status varchar(10) NOT NULL DEFAULT 'running',
    counts_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_text text,
    triggered_by_user_id varchar(36) REFERENCES security_users(id),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    CONSTRAINT ck_pam_tally_sync_runs_kind CHECK (kind IN ('masters', 'push', 'vouchers', 'compare')),
    CONSTRAINT ck_pam_tally_sync_runs_status CHECK (status IN ('running', 'succeeded', 'failed'))
);
-- at most one running import or push per connection: a second request while one runs is refused, not queued
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_tally_sync_runs_running ON pam_tally_sync_runs (connector_profile_id, kind) WHERE status = 'running' AND kind IN ('masters', 'push');
CREATE INDEX IF NOT EXISTS ix_pam_tally_sync_runs_entity ON pam_tally_sync_runs (organisation_id, legal_entity_id, kind, started_at DESC);

COMMIT;
