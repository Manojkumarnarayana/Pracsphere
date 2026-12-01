BEGIN;

-- PracAutoMate Tally two-way synchronisation (PAM-057; PAM-TLY-22 to PAM-TLY-31). Every statement is idempotent so the file can be applied twice. Identifiers are at most 63
-- characters (checked by TT-PAM-004-01). Additive, except that three CHECK constraints are replaced by wider ones.
--
-- 1. pam_tally_reversals: the reversing voucher PracFinance proposes to send to Tally when a voucher that was exported is reversed in PracFinance (closes G15). It carries the same
--    idempotency, retry and attempt-log machinery as an exported voucher, and a person approves it before anything is sent.
-- 2. pam_tally_conflicts: the register of changes found in Tally after an export (vouchers and masters), each with the side-by-side difference and the decision of the person
--    (closes G16/G17 for the register; PracFinance never decides for them).
-- 3. pam_tally_schedules: the schedule of a company's synchronisation, its backoff and its last-run state.
-- 4. The existing voucher table learns the new conflict kinds and the status `superseded`; the sync runs learn the kind `scheduled`; the attempt log can belong to a reversal.

-- ------------------------------------------------------------------------------------------------------------------------------ 1. reversals
CREATE TABLE IF NOT EXISTS pam_tally_reversals (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_profile_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    voucher_id varchar(36) NOT NULL REFERENCES pam_vouchers(id),
    revision integer NOT NULL,
    source_sync_id varchar(36) REFERENCES pam_tally_vouchers(id),
    status varchar(12) NOT NULL DEFAULT 'proposed',
    proposal_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    reason text,
    reversal_date date NOT NULL,
    reversal_journal_id varchar(36) REFERENCES journals(id),
    proposed_by_user_id varchar(36) REFERENCES security_users(id),
    proposed_at timestamptz NOT NULL DEFAULT now(),
    decided_by_user_id varchar(36) REFERENCES security_users(id),
    decided_at timestamptz,
    decision_reason text,
    idempotency_key varchar(64) NOT NULL,
    remote_id varchar(36) NOT NULL,
    tally_company varchar(300) NOT NULL,
    tally_guid varchar(100),
    tally_master_id varchar(30),
    tally_voucher_number varchar(60),
    tally_alter_id varchar(30),
    attempts integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL DEFAULT 6,
    next_attempt_at timestamptz,
    in_flight_until timestamptz,
    ambiguous boolean NOT NULL DEFAULT false,
    last_error text,
    last_error_kind varchar(20),
    exported_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    synced_at timestamptz,
    conflict_kind varchar(20),
    conflict_detail text,
    conflict_detected_at timestamptz,
    resolution varchar(12),
    resolution_reason text,
    resolved_by_user_id varchar(36) REFERENCES security_users(id),
    resolved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_pam_tally_reversals_revision UNIQUE (connector_profile_id, voucher_id, revision),
    CONSTRAINT uq_pam_tally_reversals_key UNIQUE (connector_profile_id, idempotency_key),
    CONSTRAINT ck_pam_tally_reversals_status CHECK (status IN ('proposed', 'dismissed', 'pending', 'retry_wait', 'synced', 'failed', 'conflict')),
    CONSTRAINT ck_pam_tally_reversals_attempts CHECK (attempts >= 0),
    CONSTRAINT ck_pam_tally_reversals_resolution CHECK (resolution IS NULL OR resolution IN ('accepted', 'ignored'))
);
CREATE INDEX IF NOT EXISTS ix_pam_tally_reversals_list ON pam_tally_reversals (organisation_id, legal_entity_id, status, proposed_at DESC);
CREATE INDEX IF NOT EXISTS ix_pam_tally_reversals_voucher ON pam_tally_reversals (voucher_id);
CREATE INDEX IF NOT EXISTS ix_pam_tally_reversals_due ON pam_tally_reversals (next_attempt_at) WHERE status = 'retry_wait';

-- The attempt log of PAM-021 now serves a reversal as well: an attempt belongs to a voucher export or to a reversal, never both and never neither. The trigger that makes the table
-- append-only is untouched.
ALTER TABLE pam_tally_attempts ADD COLUMN IF NOT EXISTS tally_reversal_id varchar(36) REFERENCES pam_tally_reversals(id);
ALTER TABLE pam_tally_attempts ALTER COLUMN tally_voucher_id DROP NOT NULL;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_tally_attempts' AND constraint_name = 'ck_pam_tally_attempts_owner') THEN
        ALTER TABLE pam_tally_attempts ADD CONSTRAINT ck_pam_tally_attempts_owner CHECK ((tally_voucher_id IS NULL) <> (tally_reversal_id IS NULL));
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS ix_pam_tally_attempts_reversal ON pam_tally_attempts (tally_reversal_id, seq) WHERE tally_reversal_id IS NOT NULL;

-- ------------------------------------------------------------------------------------------------------------------------------ 2. the voucher table
-- A conflict can now be a narration that changed, or a voucher that Tally cancelled; and a voucher revision can be superseded when a person chose Tally's version (the books
-- reverse the revision and a new one takes its place).
ALTER TABLE pam_tally_vouchers DROP CONSTRAINT IF EXISTS ck_pam_tally_vouchers_conflict;
ALTER TABLE pam_tally_vouchers ADD CONSTRAINT ck_pam_tally_vouchers_conflict
    CHECK (conflict_kind IS NULL OR conflict_kind IN ('deleted', 'amount_changed', 'ledger_renamed', 'date_changed', 'type_changed', 'modified', 'narration_changed', 'cancelled'));
ALTER TABLE pam_tally_vouchers DROP CONSTRAINT IF EXISTS ck_pam_tally_vouchers_resolution;
ALTER TABLE pam_tally_vouchers ADD CONSTRAINT ck_pam_tally_vouchers_resolution
    CHECK (resolution IS NULL OR resolution IN ('accepted', 're_exported', 'ignored', 'tally_wins', 'books_wins'));
ALTER TABLE pam_tally_vouchers DROP CONSTRAINT IF EXISTS ck_pam_tally_vouchers_status;
ALTER TABLE pam_tally_vouchers ADD CONSTRAINT ck_pam_tally_vouchers_status CHECK (status IN ('pending', 'synced', 'failed', 'conflict', 'retry_wait', 'superseded'));

ALTER TABLE pam_tally_sync_runs DROP CONSTRAINT IF EXISTS ck_pam_tally_sync_runs_kind;
-- 'bank_check' / 'receipt_scan' belong to migration 153 (Feature Upgrade 2, Part 06); listed here too because this PAM file is re-run on every
-- `pam_install migrate --pam-only` and would otherwise fail on (or drop) the rows and kinds 153 added.
ALTER TABLE pam_tally_sync_runs ADD CONSTRAINT ck_pam_tally_sync_runs_kind CHECK (kind IN ('masters', 'push', 'vouchers', 'compare', 'scheduled', 'bank_check', 'receipt_scan'));

-- ------------------------------------------------------------------------------------------------------------------------------ 3. the conflict register
-- One row per change found in Tally after an export. `object_type` says what changed: an exported voucher, a reversal voucher, or a mapped ledger. `diff_json` holds both sides.
-- A row is never deleted; it is `open` until a person decides, then `resolved` with the side they chose and why.
CREATE TABLE IF NOT EXISTS pam_tally_conflicts (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_profile_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    object_type varchar(10) NOT NULL,
    object_key varchar(36) NOT NULL,
    voucher_id varchar(36) REFERENCES pam_vouchers(id),
    kind varchar(24) NOT NULL,
    detail text NOT NULL,
    diff_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    status varchar(10) NOT NULL DEFAULT 'open',
    resolution varchar(10),
    resolution_reason text,
    resolution_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    detected_at timestamptz NOT NULL DEFAULT now(),
    detected_by_user_id varchar(36) REFERENCES security_users(id),
    detected_by varchar(12) NOT NULL DEFAULT 'manual',
    resolved_by_user_id varchar(36) REFERENCES security_users(id),
    resolved_at timestamptz,
    CONSTRAINT ck_pam_tally_conflicts_object CHECK (object_type IN ('voucher', 'reversal', 'master')),
    CONSTRAINT ck_pam_tally_conflicts_kind CHECK (kind IN (
        'deleted', 'amount_changed', 'ledger_renamed', 'date_changed', 'type_changed', 'modified', 'narration_changed', 'cancelled',
        'master_renamed', 'master_moved', 'master_deleted', 'master_recreated')),
    CONSTRAINT ck_pam_tally_conflicts_status CHECK (status IN ('open', 'resolved')),
    CONSTRAINT ck_pam_tally_conflicts_resolution CHECK (resolution IS NULL OR resolution IN ('tally', 'books', 'accepted', 'ignored')),
    CONSTRAINT ck_pam_tally_conflicts_resolved CHECK ((status = 'open') = (resolution IS NULL)),
    CONSTRAINT ck_pam_tally_conflicts_detected_by CHECK (detected_by IN ('manual', 'scheduled', 'import'))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_tally_conflicts_open ON pam_tally_conflicts (connector_profile_id, object_type, object_key) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS ix_pam_tally_conflicts_list ON pam_tally_conflicts (organisation_id, legal_entity_id, status, detected_at DESC, id);
CREATE INDEX IF NOT EXISTS ix_pam_tally_conflicts_voucher ON pam_tally_conflicts (voucher_id) WHERE voucher_id IS NOT NULL;

-- ------------------------------------------------------------------------------------------------------------------------------ 4. the schedule
-- One schedule per company. It is switched off until a person switches it on; `export_enabled` is a second, separate opt-in. The run is done by the job worker (started by hand,
-- never an operating-system scheduled task or service) acting for `run_as_user_id`, the person who switched it on.
CREATE TABLE IF NOT EXISTS pam_tally_schedules (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_profile_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    enabled boolean NOT NULL DEFAULT false,
    interval_minutes integer NOT NULL DEFAULT 60,
    masters_enabled boolean NOT NULL DEFAULT true,
    check_enabled boolean NOT NULL DEFAULT true,
    export_enabled boolean NOT NULL DEFAULT false,
    compare_enabled boolean NOT NULL DEFAULT true,
    export_batch integer NOT NULL DEFAULT 25,
    run_as_user_id varchar(36) REFERENCES security_users(id),
    last_run_at timestamptz,
    last_status varchar(12),
    last_trigger varchar(10),
    last_summary_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    last_error text,
    consecutive_failures integer NOT NULL DEFAULT 0,
    next_run_at timestamptz,
    locked_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    updated_by_user_id varchar(36) REFERENCES security_users(id),
    CONSTRAINT uq_pam_tally_schedules_entity UNIQUE (legal_entity_id),
    CONSTRAINT ck_pam_tally_schedules_interval CHECK (interval_minutes BETWEEN 15 AND 1440),
    CONSTRAINT ck_pam_tally_schedules_batch CHECK (export_batch BETWEEN 1 AND 100),
    CONSTRAINT ck_pam_tally_schedules_status CHECK (last_status IS NULL OR last_status IN ('succeeded', 'partial', 'failed', 'unreachable', 'skipped')),
    CONSTRAINT ck_pam_tally_schedules_trigger CHECK (last_trigger IS NULL OR last_trigger IN ('scheduled', 'manual')),
    CONSTRAINT ck_pam_tally_schedules_failures CHECK (consecutive_failures >= 0)
);
CREATE INDEX IF NOT EXISTS ix_pam_tally_schedules_due ON pam_tally_schedules (organisation_id, next_run_at) WHERE enabled;

COMMIT;
