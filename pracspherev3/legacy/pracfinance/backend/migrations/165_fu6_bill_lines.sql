BEGIN;

-- Feature Upgrade 6, Part 01, item 1.2: line-level debit accounts and line types on supplier bills
-- (docs/architecture/FU6-01-BILL-LINES-AND-ACCOUNT-ROLES.md).
--
-- Until now supplier_bills.expense_account_id was the ONLY debit account of a bill. Each line now carries its own line type and debit account (and
-- posts its own debit line); the header account becomes optional and is the default a line without an account inherits. Inventory, fixed asset,
-- capital WIP and prepaid lines get their columns here; their side effects come in FU6 Part 04 (until then the API refuses those line types).
-- cwip_project_id gets its foreign key in Part 04 (the CWIP project table does not exist yet).
--
-- Additive only: nullable columns, a dropped NOT NULL, a backfill of NULLs. Re-runnable: ADD COLUMN IF NOT EXISTS, guarded constraint creation,
-- the backfill only touches rows whose line_type is still NULL. Identifiers are at most 63 characters.
-- Numbered 165 (was 171 on the FU6 branch; renumbered after FU5's 157-163 at the merge).

ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS line_no integer;
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS line_type varchar(20);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS account_id varchar(36) REFERENCES accounts(id);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS cost_centre_id varchar(36) REFERENCES cost_centres(id);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS dimension_set_id varchar(36) REFERENCES dimension_sets(id);
-- inventory lines
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS item_id varchar(36) REFERENCES inventory_items(id);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS warehouse_id varchar(36) REFERENCES warehouses(id);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS uom varchar(40);
-- fixed asset lines
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS asset_class_id varchar(36) REFERENCES asset_classes(id);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS asset_name varchar(200);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS location varchar(200);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS custodian varchar(160);
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS put_to_use_date date;
-- capital WIP lines (foreign key added in FU6 Part 04)
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS cwip_project_id varchar(36);
-- prepaid lines
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS prepaid_start date;
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS prepaid_end date;
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS prepaid_expense_account_id varchar(36) REFERENCES accounts(id);
-- what a smart suggestion proposed for the line and whether the user accepted it (FU6 Part 02); never posts by itself
ALTER TABLE supplier_bill_lines ADD COLUMN IF NOT EXISTS suggestion_json jsonb;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_supplier_bill_lines_line_type') THEN
    ALTER TABLE supplier_bill_lines ADD CONSTRAINT ck_supplier_bill_lines_line_type
      CHECK (line_type IS NULL OR line_type IN ('expense', 'inventory', 'fixed_asset', 'cwip', 'prepaid', 'advance'));
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_supplier_bill_lines_prepaid_dates') THEN
    ALTER TABLE supplier_bill_lines ADD CONSTRAINT ck_supplier_bill_lines_prepaid_dates
      CHECK (prepaid_start IS NULL OR prepaid_end IS NULL OR prepaid_end >= prepaid_start);
  END IF;
END
$$;

CREATE INDEX IF NOT EXISTS ix_supplier_bill_lines_account_id ON supplier_bill_lines (account_id);

-- The header debit account is now only the default for lines that name none.
ALTER TABLE supplier_bills ALTER COLUMN expense_account_id DROP NOT NULL;

-- Backfill: every existing line debits the header account, as it was posted. An expense header account makes an 'expense' line, any other
-- (an asset account, the only other type the old validation allowed) an 'advance' line - the type the old posting effectively was.
UPDATE supplier_bill_lines l
SET line_type = CASE WHEN a.account_type = 'expense' THEN 'expense' ELSE 'advance' END,
    account_id = b.expense_account_id
FROM supplier_bills b
JOIN accounts a ON a.id = b.expense_account_id
WHERE l.bill_id = b.id AND l.line_type IS NULL;

-- Line numbers for old lines (they had no order; the id order is stable).
UPDATE supplier_bill_lines l
SET line_no = n.rn
FROM (SELECT id, row_number() OVER (PARTITION BY bill_id ORDER BY id) AS rn FROM supplier_bill_lines) n
WHERE l.id = n.id AND l.line_no IS NULL;

COMMIT;
