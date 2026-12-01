BEGIN;

-- Feature Upgrade 5, Part 01: module-wise period status (docs/architecture/FU5-01-MODULE-PERIOD-STATUS.md).
--
-- The GL status of a period stays periods.status (open | soft_locked | hard_closed). Each sub-ledger module (BANK, CASH, BILLING, PAYABLES,
-- EXPENSES, INVENTORY, ASSETS, TAX) can now be soft-locked or closed for a period on its own: one row per (period, module) in
-- period_module_status; no row means open. GL is never stored here (it is the period row).
--
--   period_module_status          the current status of a module for a period, who changed it, when, why, who approved (a reopen)
--   period_module_status_events   append-only history of every change (module rows, and GL rows a module change or a Setup status change
--                                 made); module 'GL' appears only here. linked_event_id ties the GL soft-lock a module reopen forces to
--                                 the module event that forced it
--   period_transition_requests    gains module (NULL = GL, today's hard_close / reopen) and the type module_reopen
--
-- Permissions: period.module.close (soft-lock / close a module), period.module.reopen.request, period.module.reopen.approve. Granted to the
-- roles that hold close.prepare (close, reopen.request) and close.approve (reopen.approve), as 145 did for close.override.
-- Re-runnable: CREATE ... IF NOT EXISTS, DROP CONSTRAINT IF EXISTS + ADD, CREATE OR REPLACE FUNCTION, DROP TRIGGER IF EXISTS, ON CONFLICT.
-- Identifiers are at most 63 characters.

CREATE TABLE IF NOT EXISTS period_module_status (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    period_id varchar(36) NOT NULL REFERENCES periods(id),
    module varchar(16) NOT NULL,
    status varchar(16) NOT NULL,
    changed_by_user_id varchar(36) REFERENCES security_users(id),
    changed_at timestamptz NOT NULL DEFAULT now(),
    reason text,
    approved_by_user_id varchar(36) REFERENCES security_users(id),
    transition_request_id varchar(36) REFERENCES period_transition_requests(id),
    CONSTRAINT uq_period_module_status_period_module UNIQUE (period_id, module),
    CONSTRAINT ck_period_module_status_module CHECK (module IN ('BANK','CASH','BILLING','PAYABLES','EXPENSES','INVENTORY','ASSETS','TAX')),
    CONSTRAINT ck_period_module_status_status CHECK (status IN ('open','soft_locked','hard_closed'))
);
CREATE INDEX IF NOT EXISTS ix_period_module_status_entity ON period_module_status (legal_entity_id, module);

CREATE TABLE IF NOT EXISTS period_module_status_events (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    period_id varchar(36) NOT NULL REFERENCES periods(id),
    module varchar(16) NOT NULL,
    from_status varchar(16) NOT NULL,
    to_status varchar(16) NOT NULL,
    actor_user_id varchar(36) REFERENCES security_users(id),
    reason text,
    approved_by_user_id varchar(36) REFERENCES security_users(id),
    transition_request_id varchar(36) REFERENCES period_transition_requests(id),
    linked_event_id varchar(36) REFERENCES period_module_status_events(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_period_module_status_events_module CHECK (module IN ('GL','BANK','CASH','BILLING','PAYABLES','EXPENSES','INVENTORY','ASSETS','TAX')),
    CONSTRAINT ck_period_module_status_events_from CHECK (from_status IN ('open','soft_locked','hard_closed')),
    CONSTRAINT ck_period_module_status_events_to CHECK (to_status IN ('open','soft_locked','hard_closed'))
);
CREATE INDEX IF NOT EXISTS ix_period_module_status_events_period ON period_module_status_events (period_id, module, created_at);
CREATE INDEX IF NOT EXISTS ix_period_module_status_events_entity ON period_module_status_events (legal_entity_id, created_at);

CREATE OR REPLACE FUNCTION period_module_status_events_append_only() RETURNS trigger AS $fn$
BEGIN
    RAISE EXCEPTION 'period_module_status_events is append-only (% refused)', TG_OP USING ERRCODE = '55000';
END;
$fn$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_period_module_status_events_row ON period_module_status_events;
CREATE TRIGGER trg_period_module_status_events_row BEFORE UPDATE OR DELETE ON period_module_status_events
    FOR EACH ROW EXECUTE FUNCTION period_module_status_events_append_only();
DROP TRIGGER IF EXISTS trg_period_module_status_events_truncate ON period_module_status_events;
CREATE TRIGGER trg_period_module_status_events_truncate BEFORE TRUNCATE ON period_module_status_events
    FOR EACH STATEMENT EXECUTE FUNCTION period_module_status_events_append_only();

-- period_transition_requests: a module (NULL = the GL period, exactly today's hard_close / reopen) and the type module_reopen
ALTER TABLE period_transition_requests ADD COLUMN IF NOT EXISTS module varchar(16);
ALTER TABLE period_transition_requests DROP CONSTRAINT IF EXISTS period_transition_requests_transition_type_check;
ALTER TABLE period_transition_requests DROP CONSTRAINT IF EXISTS ck_period_transition_requests_type;
ALTER TABLE period_transition_requests ADD CONSTRAINT ck_period_transition_requests_type CHECK (transition_type IN ('hard_close','reopen','module_reopen'));
ALTER TABLE period_transition_requests DROP CONSTRAINT IF EXISTS ck_period_transition_requests_module;
ALTER TABLE period_transition_requests ADD CONSTRAINT ck_period_transition_requests_module CHECK (
       (transition_type = 'module_reopen' AND COALESCE(module, '') IN ('BANK','CASH','BILLING','PAYABLES','EXPENSES','INVENTORY','ASSETS','TAX'))
    OR (transition_type IN ('hard_close','reopen') AND module IS NULL)
);
CREATE INDEX IF NOT EXISTS ix_period_transition_requests_module ON period_transition_requests (period_id, module, status);

-- Nothing to backfill: an existing period has no module rows, so every module is open, exactly as posting behaved before this migration.

INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'period.module.close', 'Soft-lock or close a module (Bank, Billing, ...) for an accounting period'),
    (gen_random_uuid()::text, 'period.module.reopen.request', 'Ask for a closed or soft-locked module of a period to be reopened'),
    (gen_random_uuid()::text, 'period.module.reopen.approve', 'Approve (or reject) the reopening of a module for a period')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code IN ('period.module.close', 'period.module.reopen.request')
WHERE source.code = 'close.prepare'
ON CONFLICT (role_id, permission_id) DO NOTHING;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'period.module.reopen.approve'
WHERE source.code = 'close.approve'
ON CONFLICT (role_id, permission_id) DO NOTHING;

COMMIT;
