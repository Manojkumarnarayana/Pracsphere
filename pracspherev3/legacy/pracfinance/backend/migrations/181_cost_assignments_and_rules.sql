BEGIN;

-- PracCost phase 03: versioned assignments, splits and mapping rules (docs/architecture/PRACCOST-03-ASSIGNMENTS.md; spec/APP-11 section 3).
-- Follows 179-180 (built as 202 on the praccost branch; renumbered 181 at the merge, docs/architecture/PRACCOST-MERGE.md). Additive only and re-runnable (IF NOT EXISTS / CREATE OR REPLACE / guarded inserts);
-- nothing here copies, rewrites or posts ledger data. Assignments are management attribution: they reference a source line (journal_lines.id + the
-- phase 02 revision hash) and never change it. Identifiers are at most 63 characters.
--
-- cost_assignment_settings         per company: optional maker-checker (suite approvals) and self-approval rule.
-- cost_unit_conversions            approved, versioned unit conversions used by quantity splits (draft -> approved -> superseded).
-- cost_assignments                 one row per assigned source line (the concurrency anchor; points at the one active published version).
-- cost_assignment_versions         append-only versions: draft -> pending_review -> published -> superseded / reversed (or rejected / discarded).
-- cost_assignment_portions         the split portions of a version: signed amount, optional quantity, dimension set, optional sale / sale line / pool.
-- cost_mapping_rules (+ _versions) versioned mapping rules: conditions on source attributes -> percentage targets, priority, effective dates.
-- cost_assignment_batches (+ _items) bulk stage -> review -> apply of rule proposals or imported assignments.

-- (a) settings
CREATE TABLE IF NOT EXISTS cost_assignment_settings (
    legal_entity_id varchar(36) PRIMARY KEY REFERENCES legal_entities(id),
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    maker_checker boolean NOT NULL DEFAULT false,
    prevent_self_approval boolean NOT NULL DEFAULT true,
    revision integer NOT NULL DEFAULT 1,
    updated_by_user_id varchar(36),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- (b) unit conversions (1 from_uom = factor to_uom), versioned per pair; an approved row is frozen.
CREATE TABLE IF NOT EXISTS cost_unit_conversions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    from_uom varchar(20) NOT NULL,
    to_uom varchar(20) NOT NULL,
    factor numeric(28, 10) NOT NULL CHECK (factor > 0),
    effective_from date NOT NULL,
    version_no integer NOT NULL CHECK (version_no > 0),
    status varchar(12) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'approved', 'superseded')),
    note text,
    created_by_user_id varchar(36),
    created_at timestamptz NOT NULL DEFAULT now(),
    approved_by_user_id varchar(36),
    approved_at timestamptz,
    superseded_at timestamptz,
    CONSTRAINT ck_cost_unit_conversions_pair CHECK (lower(from_uom) <> lower(to_uom))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_unit_conversions_version ON cost_unit_conversions(legal_entity_id, lower(from_uom), lower(to_uom), version_no);
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_unit_conversions_draft ON cost_unit_conversions(legal_entity_id, lower(from_uom), lower(to_uom)) WHERE status = 'draft';

CREATE OR REPLACE FUNCTION cost_unit_conversions_frozen_guard() RETURNS trigger AS $$
BEGIN
    IF OLD.status <> 'draft' AND (NEW.factor IS DISTINCT FROM OLD.factor OR NEW.from_uom IS DISTINCT FROM OLD.from_uom OR NEW.to_uom IS DISTINCT FROM OLD.to_uom
                                  OR NEW.effective_from IS DISTINCT FROM OLD.effective_from OR NEW.legal_entity_id IS DISTINCT FROM OLD.legal_entity_id) THEN
        RAISE EXCEPTION 'unit conversion % is %, it cannot change', OLD.id, OLD.status USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.status = 'superseded' AND NEW.status <> 'superseded' OR OLD.status = 'approved' AND NEW.status NOT IN ('approved', 'superseded') THEN
        RAISE EXCEPTION 'unit conversion % cannot move from % to %', OLD.id, OLD.status, NEW.status USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_cost_unit_conversions_frozen ON cost_unit_conversions;
CREATE TRIGGER trg_cost_unit_conversions_frozen BEFORE UPDATE ON cost_unit_conversions FOR EACH ROW EXECUTE FUNCTION cost_unit_conversions_frozen_guard();

-- (c) assignment heads
CREATE TABLE IF NOT EXISTS cost_assignments (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    source varchar(12) NOT NULL CHECK (source IN ('ledger')),
    source_line_id varchar(160) NOT NULL,
    journal_id varchar(36) REFERENCES journals(id),
    account_id varchar(36) REFERENCES accounts(id),
    line_date date NOT NULL,
    currency varchar(3) NOT NULL,
    active_version_id varchar(36),
    revision integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz,
    CONSTRAINT uq_cost_assignments_line UNIQUE (legal_entity_id, source, source_line_id)
);
CREATE INDEX IF NOT EXISTS ix_cost_assignments_entity_date ON cost_assignments(legal_entity_id, line_date);

-- (d) assignment versions (append-only history)
CREATE TABLE IF NOT EXISTS cost_assignment_versions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    assignment_id varchar(36) NOT NULL REFERENCES cost_assignments(id),
    version_no integer NOT NULL CHECK (version_no > 0),
    status varchar(16) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'pending_review', 'published', 'rejected', 'discarded', 'superseded', 'reversed')),
    origin varchar(12) NOT NULL DEFAULT 'manual' CHECK (origin IN ('manual', 'rule', 'import')),
    method varchar(12) NOT NULL CHECK (method IN ('amount', 'percentage', 'quantity')),
    direction varchar(8) NOT NULL CHECK (direction IN ('cost', 'credit')),
    currency varchar(3) NOT NULL,
    source_hash varchar(64) NOT NULL,
    source_amount numeric(20, 6) NOT NULL,
    assigned_amount numeric(20, 6) NOT NULL,
    remainder_amount numeric(20, 6) NOT NULL,
    remainder_reason text,
    basis_quantity numeric(20, 6),
    basis_uom varchar(20),
    source_dimension_set_id varchar(36) REFERENCES dimension_sets(id),
    source_snapshot jsonb NOT NULL DEFAULT '{}'::jsonb,
    policy_findings jsonb NOT NULL DEFAULT '[]'::jsonb,
    based_on_version_id varchar(36) REFERENCES cost_assignment_versions(id),
    rule_version_id varchar(36),
    batch_id varchar(36),
    note text,
    revision integer NOT NULL DEFAULT 1,
    created_by_user_id varchar(36),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz,
    submitted_by_user_id varchar(36),
    submitted_at timestamptz,
    approval_request_id varchar(36),
    reviewed_by_user_id varchar(36),
    reviewed_at timestamptz,
    review_note text,
    published_at timestamptz,
    superseded_at timestamptz,
    superseded_by_version_id varchar(36),
    reversed_at timestamptz,
    reversed_by_user_id varchar(36),
    reversal_kind varchar(16) CHECK (reversal_kind IS NULL OR reversal_kind IN ('withdrawn', 'source_reversed')),
    reversal_reason text,
    source_reversal_journal_id varchar(36),
    CONSTRAINT uq_cost_assignment_versions_no UNIQUE (assignment_id, version_no),
    CONSTRAINT ck_cost_assignment_versions_total CHECK (assigned_amount + remainder_amount = source_amount),
    CONSTRAINT ck_cost_assignment_versions_sign CHECK (
        (direction = 'cost' AND source_amount > 0 AND assigned_amount >= 0 AND remainder_amount >= 0)
        OR (direction = 'credit' AND source_amount < 0 AND assigned_amount <= 0 AND remainder_amount <= 0)),
    CONSTRAINT ck_cost_assignment_versions_reversal CHECK ((status = 'reversed') = (reversal_kind IS NOT NULL))
);
-- One active (published) version and at most one open (draft / pending review) version per assigned line.
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_assignment_versions_published ON cost_assignment_versions(assignment_id) WHERE status = 'published';
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_assignment_versions_open ON cost_assignment_versions(assignment_id) WHERE status IN ('draft', 'pending_review');
CREATE INDEX IF NOT EXISTS ix_cost_assignment_versions_entity_status ON cost_assignment_versions(legal_entity_id, status);
CREATE INDEX IF NOT EXISTS ix_cost_assignment_versions_batch ON cost_assignment_versions(batch_id) WHERE batch_id IS NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cost_assignments_active_version') THEN
        ALTER TABLE cost_assignments ADD CONSTRAINT fk_cost_assignments_active_version FOREIGN KEY (active_version_id) REFERENCES cost_assignment_versions(id);
    END IF;
END $$;

-- Accepted history is immutable: once a version leaves 'draft' its amounts, method, source reference and snapshot are frozen and its status can only
-- follow the lifecycle (draft -> pending_review | published | discarded; pending_review -> published | rejected; published -> superseded | reversed).
CREATE OR REPLACE FUNCTION cost_assignment_versions_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'cost assignment versions are append-only (%)', OLD.id USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.status <> 'draft' AND (
        NEW.method IS DISTINCT FROM OLD.method OR NEW.source_hash IS DISTINCT FROM OLD.source_hash OR NEW.source_amount IS DISTINCT FROM OLD.source_amount
        OR NEW.assigned_amount IS DISTINCT FROM OLD.assigned_amount OR NEW.remainder_amount IS DISTINCT FROM OLD.remainder_amount
        OR NEW.basis_quantity IS DISTINCT FROM OLD.basis_quantity OR NEW.basis_uom IS DISTINCT FROM OLD.basis_uom
        OR NEW.source_snapshot IS DISTINCT FROM OLD.source_snapshot OR NEW.assignment_id IS DISTINCT FROM OLD.assignment_id
        OR NEW.based_on_version_id IS DISTINCT FROM OLD.based_on_version_id OR NEW.version_no IS DISTINCT FROM OLD.version_no
        OR NEW.legal_entity_id IS DISTINCT FROM OLD.legal_entity_id OR NEW.remainder_reason IS DISTINCT FROM OLD.remainder_reason) THEN
        RAISE EXCEPTION 'cost assignment version % is %, its content cannot change', OLD.id, OLD.status USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.status IS DISTINCT FROM OLD.status AND NOT (
        (OLD.status = 'draft' AND NEW.status IN ('pending_review', 'published', 'discarded'))
        OR (OLD.status = 'pending_review' AND NEW.status IN ('published', 'rejected'))
        OR (OLD.status = 'published' AND NEW.status IN ('superseded', 'reversed'))) THEN
        RAISE EXCEPTION 'cost assignment version % cannot move from % to %', OLD.id, OLD.status, NEW.status USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_cost_assignment_versions_guard ON cost_assignment_versions;
CREATE TRIGGER trg_cost_assignment_versions_guard BEFORE UPDATE OR DELETE ON cost_assignment_versions FOR EACH ROW EXECUTE FUNCTION cost_assignment_versions_guard();

-- (e) portions
CREATE TABLE IF NOT EXISTS cost_assignment_portions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    version_id varchar(36) NOT NULL REFERENCES cost_assignment_versions(id),
    line_no integer NOT NULL CHECK (line_no > 0),
    amount numeric(20, 6) NOT NULL CHECK (amount <> 0),
    weight numeric(28, 10) CHECK (weight IS NULL OR weight > 0),
    quantity numeric(20, 6) CHECK (quantity IS NULL OR quantity > 0),
    uom varchar(20),
    conversion_id varchar(36) REFERENCES cost_unit_conversions(id),
    dimension_set_id varchar(36) REFERENCES dimension_sets(id),
    sale_invoice_id varchar(36),
    sale_line_id varchar(36),
    sale_revision_hash varchar(64),
    pool_id varchar(36),
    target_key varchar(64) NOT NULL,
    target_snapshot jsonb NOT NULL DEFAULT '{}'::jsonb,
    classification varchar(10) NOT NULL DEFAULT 'direct' CHECK (classification IN ('direct', 'indirect')),
    attribution_method varchar(12) NOT NULL DEFAULT 'manual' CHECK (attribution_method IN ('manual', 'rule', 'import')),
    reason text,
    CONSTRAINT uq_cost_assignment_portions_target UNIQUE (version_id, target_key),
    CONSTRAINT uq_cost_assignment_portions_line UNIQUE (version_id, line_no),
    CONSTRAINT ck_cost_assignment_portions_target CHECK (dimension_set_id IS NOT NULL OR sale_invoice_id IS NOT NULL OR sale_line_id IS NOT NULL OR pool_id IS NOT NULL),
    CONSTRAINT ck_cost_assignment_portions_line_sale CHECK (sale_line_id IS NULL OR sale_invoice_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_cost_assignment_portions_version ON cost_assignment_portions(version_id);
CREATE INDEX IF NOT EXISTS ix_cost_assignment_portions_sale ON cost_assignment_portions(sale_invoice_id) WHERE sale_invoice_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_cost_assignment_portions_set ON cost_assignment_portions(dimension_set_id) WHERE dimension_set_id IS NOT NULL;

CREATE OR REPLACE FUNCTION cost_assignment_portions_frozen_guard() RETURNS trigger AS $$
DECLARE
    version_status text;
BEGIN
    SELECT status INTO version_status FROM cost_assignment_versions WHERE id = COALESCE(OLD.version_id, NEW.version_id);
    IF version_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'cost assignment version % is %, its portions cannot change', COALESCE(OLD.version_id, NEW.version_id), version_status
            USING ERRCODE = 'check_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_cost_assignment_portions_frozen ON cost_assignment_portions;
CREATE TRIGGER trg_cost_assignment_portions_frozen BEFORE INSERT OR UPDATE OR DELETE ON cost_assignment_portions
    FOR EACH ROW EXECUTE FUNCTION cost_assignment_portions_frozen_guard();

-- (f) mapping rules
CREATE TABLE IF NOT EXISTS cost_mapping_rules (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    code varchar(40) NOT NULL,
    name varchar(160) NOT NULL,
    tier varchar(8) NOT NULL DEFAULT 'rule' CHECK (tier IN ('rule', 'default')),
    revision integer NOT NULL DEFAULT 1,
    created_by_user_id varchar(36),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz,
    CONSTRAINT uq_cost_mapping_rules_code UNIQUE (legal_entity_id, code)
);

CREATE TABLE IF NOT EXISTS cost_mapping_rule_versions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    rule_id varchar(36) NOT NULL REFERENCES cost_mapping_rules(id),
    version_no integer NOT NULL CHECK (version_no > 0),
    status varchar(12) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'superseded', 'retired')),
    priority integer NOT NULL CHECK (priority BETWEEN 1 AND 9999),
    effective_from date NOT NULL,
    effective_to date,
    conditions jsonb NOT NULL DEFAULT '{}'::jsonb,
    targets jsonb NOT NULL DEFAULT '[]'::jsonb,
    note text,
    revision integer NOT NULL DEFAULT 1,
    created_by_user_id varchar(36),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz,
    published_by_user_id varchar(36),
    published_at timestamptz,
    superseded_at timestamptz,
    retired_at timestamptz,
    retired_on date,
    CONSTRAINT uq_cost_mapping_rule_versions_no UNIQUE (rule_id, version_no),
    CONSTRAINT ck_cost_mapping_rule_versions_range CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
ALTER TABLE cost_mapping_rule_versions ADD COLUMN IF NOT EXISTS retired_on date;  -- the last date a retired version applies to
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_mapping_rule_versions_draft ON cost_mapping_rule_versions(rule_id) WHERE status = 'draft';
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_mapping_rule_versions_live ON cost_mapping_rule_versions(rule_id) WHERE status = 'published';
CREATE INDEX IF NOT EXISTS ix_cost_mapping_rule_versions_entity ON cost_mapping_rule_versions(legal_entity_id, status);

CREATE OR REPLACE FUNCTION cost_mapping_rule_versions_frozen_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'draft' THEN
            RAISE EXCEPTION 'mapping rule version % is %, it cannot be deleted', OLD.id, OLD.status USING ERRCODE = 'check_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.status <> 'draft' AND (NEW.conditions IS DISTINCT FROM OLD.conditions OR NEW.targets IS DISTINCT FROM OLD.targets
                                  OR NEW.priority IS DISTINCT FROM OLD.priority OR NEW.effective_from IS DISTINCT FROM OLD.effective_from
                                  OR NEW.effective_to IS DISTINCT FROM OLD.effective_to OR NEW.rule_id IS DISTINCT FROM OLD.rule_id
                                  OR NEW.version_no IS DISTINCT FROM OLD.version_no) THEN
        RAISE EXCEPTION 'mapping rule version % is %, it cannot change', OLD.id, OLD.status USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.status IS DISTINCT FROM OLD.status AND NOT (
        (OLD.status = 'draft' AND NEW.status = 'published') OR (OLD.status = 'published' AND NEW.status IN ('superseded', 'retired'))) THEN
        RAISE EXCEPTION 'mapping rule version % cannot move from % to %', OLD.id, OLD.status, NEW.status USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_cost_mapping_rule_versions_frozen ON cost_mapping_rule_versions;
CREATE TRIGGER trg_cost_mapping_rule_versions_frozen BEFORE UPDATE OR DELETE ON cost_mapping_rule_versions
    FOR EACH ROW EXECUTE FUNCTION cost_mapping_rule_versions_frozen_guard();

-- (g) bulk batches
CREATE TABLE IF NOT EXISTS cost_assignment_batches (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    origin varchar(8) NOT NULL CHECK (origin IN ('rule', 'import')),
    status varchar(20) NOT NULL DEFAULT 'staged' CHECK (status IN ('staged', 'applied', 'applied_with_errors', 'discarded')),
    from_date date,
    to_date date,
    params jsonb NOT NULL DEFAULT '{}'::jsonb,
    counts jsonb NOT NULL DEFAULT '{}'::jsonb,
    revision integer NOT NULL DEFAULT 1,
    created_by_user_id varchar(36),
    created_at timestamptz NOT NULL DEFAULT now(),
    applied_by_user_id varchar(36),
    applied_at timestamptz,
    updated_at timestamptz
);
CREATE INDEX IF NOT EXISTS ix_cost_assignment_batches_entity ON cost_assignment_batches(legal_entity_id, created_at DESC);

CREATE TABLE IF NOT EXISTS cost_assignment_batch_items (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    batch_id varchar(36) NOT NULL REFERENCES cost_assignment_batches(id),
    item_no integer NOT NULL CHECK (item_no > 0),
    source_line_id varchar(160) NOT NULL,
    source_hash varchar(64),
    status varchar(12) NOT NULL CHECK (status IN ('proposed', 'exception', 'duplicate', 'invalid', 'accepted', 'rejected', 'applied', 'failed')),
    reason text,
    proposal jsonb NOT NULL DEFAULT '{}'::jsonb,
    base_version_id varchar(36),
    result_version_id varchar(36) REFERENCES cost_assignment_versions(id),
    error jsonb,
    decided_by_user_id varchar(36),
    decided_at timestamptz,
    CONSTRAINT uq_cost_assignment_batch_items_no UNIQUE (batch_id, item_no)
);
-- Dedupe: one live item per source line in a batch (a repeat is staged as 'duplicate').
CREATE UNIQUE INDEX IF NOT EXISTS uq_cost_assignment_batch_items_line ON cost_assignment_batch_items(batch_id, source_line_id) WHERE status <> 'duplicate';
CREATE INDEX IF NOT EXISTS ix_cost_assignment_batch_items_batch ON cost_assignment_batch_items(batch_id, status);

-- (h) permission: the checker of maker-checker. Granted to every role that already manages cost (a person still cannot approve their own work when the
-- company turns maker-checker on and self-approval is prevented).
INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'cost.approve', 'Review and approve cost assignments; change the assignment review setting')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'cost.approve'
WHERE source.code = 'cost.manage'
ON CONFLICT (role_id, permission_id) DO NOTHING;

COMMIT;
