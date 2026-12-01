BEGIN;

-- Feature Upgrade 6, Part 07, item 7.2: unregistered asset balances - GL lines on register accounts that no register asset explains (e.g.
-- NIVAH's nivah.import journals) are linked to the assets made from them, with NO GL posting (link only).
-- (docs/architecture/FU6-07-RECONCILIATION-AND-CLEANUP.md).
--
-- Additive only: one new table. A journal line is linked at most once (unique). Lines on capital WIP accounts are linked to a CWIP project
-- through cwip_project_costs (migration 169, its own unique index), not here.
-- Re-runnable: CREATE ... IF NOT EXISTS. FU6 used 170-183 on its branch; renumbered 164-177 after FU5's 157-163 at the merge.

CREATE TABLE IF NOT EXISTS asset_gl_links (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    link_batch_id varchar(36) NOT NULL,
    journal_line_id varchar(36) NOT NULL REFERENCES journal_lines(id),
    journal_id varchar(36) NOT NULL REFERENCES journals(id),
    account_id varchar(36) NOT NULL REFERENCES accounts(id),
    link_kind varchar(12) NOT NULL,
    amount numeric(20,6) NOT NULL,
    note text,
    created_by varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ux_asset_gl_links_journal_line UNIQUE (journal_line_id),
    CONSTRAINT ck_asset_gl_links_kind CHECK (link_kind IN ('cost', 'accumulated'))
);
CREATE INDEX IF NOT EXISTS ix_asset_gl_links_legal_entity_id ON asset_gl_links (legal_entity_id);
CREATE INDEX IF NOT EXISTS ix_asset_gl_links_link_batch_id ON asset_gl_links (link_batch_id);

COMMIT;
