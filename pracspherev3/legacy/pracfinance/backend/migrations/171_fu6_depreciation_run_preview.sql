BEGIN;

-- Feature Upgrade 6, Part 05, item 5.1: depreciation run preview -> post.
-- (docs/architecture/FU6-05-ASSET-LIFECYCLE-DEPRECIATION-IMPORT.md).
--
-- Additive only: new defaulted / nullable columns and named CHECKs. Existing runs are 'posted' (the only kind there was).
-- UNIQUE(legal_entity_id, period_end) of 008 is kept as it is: a period has ONE run row, a preview until it is posted (a new preview re-uses
-- the row, posting turns it into the posted run), so no constraint has to be relaxed.
-- Re-runnable: ADD COLUMN IF NOT EXISTS, CREATE ... IF NOT EXISTS, constraints guarded by name, backfills only touch NULLs.
-- FU6 used 170-183 on its branch; renumbered 164-177 after FU5's 157-163 at the merge.

-- ---------------------------------------------------------------------------------------------------------------------------------------
-- 5.1 depreciation_runs: preview -> post
-- ---------------------------------------------------------------------------------------------------------------------------------------
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS status varchar(10) NOT NULL DEFAULT 'posted';
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS book varchar(10) NOT NULL DEFAULT 'BOOK';
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS preview_json jsonb;
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS previewed_by varchar(36) REFERENCES security_users(id);
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS previewed_at timestamptz;
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS posted_by varchar(36) REFERENCES security_users(id);
ALTER TABLE depreciation_runs ADD COLUMN IF NOT EXISTS posted_at timestamptz;
UPDATE depreciation_runs SET posted_at = created_at WHERE status = 'posted' AND posted_at IS NULL;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_depreciation_runs_status') THEN
    ALTER TABLE depreciation_runs ADD CONSTRAINT ck_depreciation_runs_status CHECK (status IN ('preview', 'posted'));
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_depreciation_runs_book') THEN
    ALTER TABLE depreciation_runs ADD CONSTRAINT ck_depreciation_runs_book CHECK (book IN ('BOOK'));
  END IF;
END
$$;

COMMIT;
