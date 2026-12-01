BEGIN;

-- Bridges from a read, verified document to a Payables bill or an Expenses claim, instead of a PAM voucher (PAM-052; PAM-BRG-01 to PAM-BRG-11).
-- Every statement is idempotent so the file can be applied twice. Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- pam_document_bridges   one row per document that was (or is being) turned into a Payables bill or an expense claim. PracAutoMate never writes the target's tables:
--                        the bill or claim is made by that module's own service function. The row is written first as 'pending' with the name the target will carry,
--                        then completed as 'linked' with the target's id (a crash between the two is repaired by adopting the target by that name). A released row
--                        keeps its history and frees the document.
-- "A document feeds exactly one of a PAM voucher, a Payables bill, an expense claim" is held by the database: one live (not released) bridge per document, one per bill, one per
-- claim (partial unique indexes), and two triggers that refuse a live bridge for a document that has a non-cancelled voucher and a non-cancelled voucher for a document that has
-- a live bridge. Both triggers take the same transaction-level advisory lock (one of 1,024 buckets by the document's id, so a transaction that inserts thousands of vouchers holds at most 1,024 locks and
-- never exhausts the lock table), so two transactions racing to book one document cannot both succeed. A cancelled voucher
-- frees the document; a reversed one does not (it can be revised back to a draft).

CREATE TABLE IF NOT EXISTS pam_document_bridges (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_id varchar(36) NOT NULL REFERENCES documents(id),
    extraction_run_id varchar(36) REFERENCES pam_extraction_runs(id),
    financial_year varchar(9) NOT NULL,
    target_kind varchar(16) NOT NULL,
    status varchar(10) NOT NULL DEFAULT 'pending',
    supplier_bill_id varchar(36) REFERENCES supplier_bills(id),
    expense_claim_id varchar(36) REFERENCES expense_claims(id),
    reserved_number varchar(80),
    party_name varchar(200),
    party_gstin varchar(20),
    party_key varchar(80),
    reference varchar(120),
    reference_key varchar(120),
    reference_date date,
    currency varchar(3) NOT NULL,
    document_total numeric(20,6) NOT NULL,
    target_total numeric(20,6),
    mapping_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    linked_at timestamptz,
    released_at timestamptz,
    released_by_user_id varchar(36) REFERENCES security_users(id),
    release_reason text,
    CONSTRAINT ck_pam_bridges_kind CHECK (target_kind IN ('payables_bill', 'expense_claim')),
    CONSTRAINT ck_pam_bridges_status CHECK (status IN ('pending', 'linked', 'released')),
    CONSTRAINT ck_pam_bridges_target CHECK (
        (target_kind = 'payables_bill' AND expense_claim_id IS NULL) OR (target_kind = 'expense_claim' AND supplier_bill_id IS NULL)
    ),
    CONSTRAINT ck_pam_bridges_linked CHECK (status <> 'linked' OR supplier_bill_id IS NOT NULL OR expense_claim_id IS NOT NULL),
    CONSTRAINT ck_pam_bridges_pending CHECK (status <> 'pending' OR (supplier_bill_id IS NULL AND expense_claim_id IS NULL)),
    CONSTRAINT ck_pam_bridges_released CHECK (status <> 'released' OR (released_at IS NOT NULL AND release_reason IS NOT NULL)),
    CONSTRAINT ck_pam_bridges_total CHECK (document_total >= 0)
);

-- one live bridge per document, per bill and per claim
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_bridges_document_live ON pam_document_bridges (document_id) WHERE status <> 'released';
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_bridges_bill_live ON pam_document_bridges (supplier_bill_id) WHERE supplier_bill_id IS NOT NULL AND status <> 'released';
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_bridges_claim_live ON pam_document_bridges (expense_claim_id) WHERE expense_claim_id IS NOT NULL AND status <> 'released';
-- the duplicate lookup (same party and reference in the company) and the list newest first
CREATE INDEX IF NOT EXISTS ix_pam_bridges_reference ON pam_document_bridges (organisation_id, legal_entity_id, reference_key, party_key) WHERE status <> 'released';
CREATE INDEX IF NOT EXISTS ix_pam_bridges_list ON pam_document_bridges (organisation_id, legal_entity_id, created_at DESC, id DESC);

-- ---------------------------------------------------------------------------------------------------------------
-- A document feeds one thing. SQLSTATE 23514 (check_violation) so the driver raises an integrity error the services map to a sentence.
-- ---------------------------------------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION pam_bridge_guard_link_fn() RETURNS trigger AS $$
BEGIN
    IF NEW.status = 'released' THEN
        RETURN NEW;
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.document_id IS NOT DISTINCT FROM NEW.document_id AND OLD.status <> 'released' THEN
        RETURN NEW;  -- a live bridge being completed: the document was checked when it was inserted
    END IF;
    PERFORM pg_advisory_xact_lock(abs(hashtextextended('pam.destination:' || NEW.document_id, 0) % 1024));
    IF EXISTS (SELECT 1 FROM pam_vouchers v WHERE v.document_id = NEW.document_id AND v.state <> 'cancelled') THEN
        RAISE EXCEPTION 'pam_destination_conflict: document % already feeds a PAM voucher', NEW.document_id USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_pam_bridges_one_destination ON pam_document_bridges;
CREATE TRIGGER trg_pam_bridges_one_destination BEFORE INSERT OR UPDATE OF status, document_id ON pam_document_bridges
    FOR EACH ROW EXECUTE FUNCTION pam_bridge_guard_link_fn();

CREATE OR REPLACE FUNCTION pam_bridge_guard_voucher_fn() RETURNS trigger AS $$
BEGIN
    IF NEW.document_id IS NULL OR NEW.state = 'cancelled' THEN
        RETURN NEW;
    END IF;
    -- an update that keeps the document and does not leave 'cancelled' cannot create a new claim on the document
    IF TG_OP = 'UPDATE' AND OLD.document_id IS NOT DISTINCT FROM NEW.document_id AND OLD.state <> 'cancelled' THEN
        RETURN NEW;
    END IF;
    PERFORM pg_advisory_xact_lock(abs(hashtextextended('pam.destination:' || NEW.document_id, 0) % 1024));
    IF EXISTS (SELECT 1 FROM pam_document_bridges b WHERE b.document_id = NEW.document_id AND b.status <> 'released') THEN
        RAISE EXCEPTION 'pam_destination_conflict: document % already feeds a Payables bill or an expense claim', NEW.document_id USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_pam_vouchers_one_destination ON pam_vouchers;
CREATE TRIGGER trg_pam_vouchers_one_destination BEFORE INSERT OR UPDATE OF document_id, state ON pam_vouchers
    FOR EACH ROW EXECUTE FUNCTION pam_bridge_guard_voucher_fn();

COMMIT;
