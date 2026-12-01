BEGIN;

-- Feature Upgrade 6, Part 04, item 4.4: prepaid bill lines and the monthly amortisation run
-- (docs/architecture/FU6-04-BILL-TO-STOCK-ASSETS-CWIP-PREPAID.md).
--
-- A supplier bill's prepaid line debits a prepaid account (role 'prepaid'); when the bill posts, a prepaid_schedules row spreads the line's cost
-- (net + ineligible tax) over prepaid_start..prepaid_end, daily pro rata per month, to the line's expense account. The monthly run
-- (prepaid_amortisation_runs, one per company and month) posts ONE journal 'payables.prepaid_amortisation': Dr each schedule's expense account
-- (with the line's cost-centre dimension set) / Cr the prepaid accounts; prepaid_amortisation_entries keep what each schedule was charged.
--
-- Additive only. Re-runnable: CREATE TABLE / INDEX IF NOT EXISTS. Identifiers are at most 63 characters.
-- Numbered 170 (was 176 on the FU6 branch; renumbered after FU5's 157-163 at the merge).

CREATE TABLE IF NOT EXISTS prepaid_schedules (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    bill_id varchar(36) NOT NULL REFERENCES supplier_bills(id),
    bill_line_id varchar(36) NOT NULL REFERENCES supplier_bill_lines(id),
    prepaid_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    expense_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    dimension_set_id varchar(36) REFERENCES dimension_sets(id),
    description text,
    start_date date NOT NULL,
    end_date date NOT NULL,
    amount numeric(20, 6) NOT NULL,
    amortised_to_date numeric(20, 6) NOT NULL DEFAULT 0,
    status varchar(20) NOT NULL DEFAULT 'active',
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_prepaid_schedules_bill_line UNIQUE (bill_line_id),
    CONSTRAINT ck_prepaid_schedules_dates CHECK (end_date >= start_date),
    CONSTRAINT ck_prepaid_schedules_status CHECK (status IN ('active', 'completed'))
);
CREATE INDEX IF NOT EXISTS ix_prepaid_schedules_legal_entity_id ON prepaid_schedules (legal_entity_id);

CREATE TABLE IF NOT EXISTS prepaid_amortisation_runs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    period_month date NOT NULL,
    period_end date NOT NULL,
    total numeric(20, 6) NOT NULL DEFAULT 0,
    journal_id varchar(36) REFERENCES journals(id),
    created_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_prepaid_amortisation_runs_entity_month UNIQUE (legal_entity_id, period_month)
);

CREATE TABLE IF NOT EXISTS prepaid_amortisation_entries (
    id varchar(36) PRIMARY KEY,
    run_id varchar(36) NOT NULL REFERENCES prepaid_amortisation_runs(id),
    schedule_id varchar(36) NOT NULL REFERENCES prepaid_schedules(id),
    amount numeric(20, 6) NOT NULL,
    CONSTRAINT uq_prepaid_amortisation_entries_run_schedule UNIQUE (run_id, schedule_id)
);
CREATE INDEX IF NOT EXISTS ix_prepaid_amortisation_entries_schedule_id ON prepaid_amortisation_entries (schedule_id);

COMMIT;
