BEGIN;

-- Feature Upgrade 6, Part 04, item 4.3: capital work in progress (docs/architecture/FU6-04-BILL-TO-STOCK-ASSETS-CWIP-PREPAID.md).
--
-- cwip_projects: a construction / installation project whose costs sit in a capital WIP account (an account holding the 'cwip' role) until
-- they are capitalised into assets. cwip_project_costs: what the project has accumulated and what has left it, one row per event:
--   bill_line       a supplier bill's capital WIP line (filled when the bill posts; the bill journal's debit line on the CWIP account)
--   journal_line    a manual journal line on the project's CWIP account, linked by hand ("link journal line"; never posts)
--   debit_note      a debit note's share of a capital WIP line (negative)
--   capitalisation  the cost moved to an asset by POST /assets/cwip-projects/{id}/capitalise (negative; one row per asset created)
-- The project's balance = SUM(amount); accumulated = SUM of the positive kinds; capitalised = -SUM(capitalisation).
-- A bill or journal line is linked to at most one project (partial unique index).
--
-- supplier_bill_lines.cwip_project_id (migration 165) gets its foreign key here.
--
-- Additive only. Re-runnable: CREATE TABLE / INDEX IF NOT EXISTS, guarded constraints. Identifiers are at most 63 characters.
-- Numbered 169 (was 175 on the FU6 branch; renumbered after FU5's 157-163 at the merge).

CREATE TABLE IF NOT EXISTS cwip_projects (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    code varchar(40) NOT NULL,
    name varchar(200) NOT NULL,
    cwip_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    status varchar(20) NOT NULL DEFAULT 'open',
    created_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    capitalised_at timestamptz,
    CONSTRAINT uq_cwip_projects_entity_code UNIQUE (legal_entity_id, code),
    CONSTRAINT ck_cwip_projects_status CHECK (status IN ('open', 'capitalised', 'closed'))
);
CREATE INDEX IF NOT EXISTS ix_cwip_projects_legal_entity_id ON cwip_projects (legal_entity_id);

CREATE TABLE IF NOT EXISTS cwip_project_costs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    project_id varchar(36) NOT NULL REFERENCES cwip_projects(id),
    kind varchar(20) NOT NULL,
    amount numeric(20, 6) NOT NULL,
    journal_id varchar(36) NOT NULL REFERENCES journals(id),
    journal_line_id varchar(36) REFERENCES journal_lines(id),
    bill_line_id varchar(36) REFERENCES supplier_bill_lines(id),
    asset_id varchar(36) REFERENCES assets(id),
    note text,
    created_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_cwip_project_costs_kind CHECK (kind IN ('bill_line', 'journal_line', 'debit_note', 'capitalisation'))
);
CREATE INDEX IF NOT EXISTS ix_cwip_project_costs_project_id ON cwip_project_costs (project_id);
CREATE INDEX IF NOT EXISTS ix_cwip_project_costs_bill_line_id ON cwip_project_costs (bill_line_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_cwip_project_costs_journal_line ON cwip_project_costs (journal_line_id)
    WHERE kind IN ('bill_line', 'journal_line');

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_supplier_bill_lines_cwip_project_id') THEN
    ALTER TABLE supplier_bill_lines ADD CONSTRAINT fk_supplier_bill_lines_cwip_project_id FOREIGN KEY (cwip_project_id) REFERENCES cwip_projects(id);
  END IF;
END
$$;

COMMIT;
