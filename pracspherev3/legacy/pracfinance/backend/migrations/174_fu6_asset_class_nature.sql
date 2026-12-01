BEGIN;

-- Feature Upgrade 6, Part 06, item 6.1: the fixed asset register in the Schedule III format shows tangible assets (Note on property, plant and
-- equipment) and intangible assets separately (docs/architecture/FU6-06-ASSET-REPORTS.md).
--
-- A class says which it is. The income-tax block cannot be used for this: computer software is an intangible asset in the books (AS 26 /
-- Ind AS 38) but sits in the 40% computers block for tax.
--
-- Additive only: one column with a default. Re-runnable: ADD COLUMN IF NOT EXISTS, constraint guarded by name, the backfill only touches
-- classes still at the default that come from the intangibles template or use the intangibles tax block.
-- FU6 used 170-183 on its branch; renumbered 164-177 after FU5's 157-163 at the merge.

ALTER TABLE asset_classes ADD COLUMN IF NOT EXISTS asset_nature varchar(12) NOT NULL DEFAULT 'tangible';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_asset_classes_asset_nature') THEN
        ALTER TABLE asset_classes ADD CONSTRAINT ck_asset_classes_asset_nature CHECK (asset_nature IN ('tangible', 'intangible'));
    END IF;
END $$;

UPDATE asset_classes
   SET asset_nature = 'intangible'
 WHERE asset_nature = 'tangible'
   AND (template_key = 'intangibles_ipr' OR it_block = 'intangibles_25');

COMMIT;
