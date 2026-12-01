BEGIN;

-- PracAutoMate file formats and foreign currency (PAM-045; GAP-PAM-33; decisions in PAM-000-DECISIONS "PAM-045"). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- pam_bank_imports.source_kind   'xls' joins csv, xlsx and pdf: a statement may now be a legacy Excel 97-2003 workbook.
-- pam_vouchers.fx_*              the exchange-rate terms of a voucher in a foreign currency: the rate (base currency per one foreign unit), where it came from, the date it applies to,
--                                the citation of a reference rate, the base-currency total, and the rounding adjustment the base amounts needed. NULL for a voucher in the company
--                                currency. Ledger cannot hold any of this (GAP-ACC-03), which is why such a voucher cannot be posted: these columns are PracAutoMate's record of the terms.
-- pam_voucher_lines.base_amount  the line in the company currency (the amount times the rate, rounded half up per line, plus the rounding adjustment on the line that took it).
-- pam_voucher_lines.fx_rate      the rate of the open item a party line settles, when it differs from the voucher's (the forex difference policy).
-- pam_voucher_lines.line_kind    'forex_diff' joins the kinds: a line in the company currency, entered by a person, that books a realised exchange difference.

ALTER TABLE pam_bank_imports DROP CONSTRAINT IF EXISTS ck_pam_bank_imports_kind;
ALTER TABLE pam_bank_imports ADD CONSTRAINT ck_pam_bank_imports_kind CHECK (source_kind IN ('csv', 'xlsx', 'xls', 'pdf'));

ALTER TABLE pam_vouchers ADD COLUMN IF NOT EXISTS fx_rate numeric(20, 8);
ALTER TABLE pam_vouchers ADD COLUMN IF NOT EXISTS fx_rate_source varchar(12);
ALTER TABLE pam_vouchers ADD COLUMN IF NOT EXISTS fx_rate_date date;
ALTER TABLE pam_vouchers ADD COLUMN IF NOT EXISTS fx_rate_reference varchar(200);
ALTER TABLE pam_vouchers ADD COLUMN IF NOT EXISTS fx_base_total numeric(20, 2);
ALTER TABLE pam_vouchers ADD COLUMN IF NOT EXISTS fx_rounding_adjustment numeric(20, 2);

ALTER TABLE pam_vouchers DROP CONSTRAINT IF EXISTS ck_pam_vouchers_fx_source;
ALTER TABLE pam_vouchers ADD CONSTRAINT ck_pam_vouchers_fx_source CHECK (fx_rate_source IS NULL OR fx_rate_source IN ('document', 'manual', 'reference', 'bank_advice'));
ALTER TABLE pam_vouchers DROP CONSTRAINT IF EXISTS ck_pam_vouchers_fx_rate;
ALTER TABLE pam_vouchers ADD CONSTRAINT ck_pam_vouchers_fx_rate CHECK (fx_rate IS NULL OR (fx_rate > 0 AND fx_rate <= 1000000));

ALTER TABLE pam_voucher_lines DROP CONSTRAINT IF EXISTS ck_pam_voucher_lines_kind;
ALTER TABLE pam_voucher_lines ADD CONSTRAINT ck_pam_voucher_lines_kind CHECK (line_kind IN ('party', 'item', 'tax', 'round_off', 'bank', 'other', 'forex_diff'));
ALTER TABLE pam_voucher_lines ADD COLUMN IF NOT EXISTS base_amount numeric(20, 2);
ALTER TABLE pam_voucher_lines ADD COLUMN IF NOT EXISTS fx_rate numeric(20, 8);
ALTER TABLE pam_voucher_lines DROP CONSTRAINT IF EXISTS ck_pam_voucher_lines_fx_rate;
ALTER TABLE pam_voucher_lines ADD CONSTRAINT ck_pam_voucher_lines_fx_rate CHECK (fx_rate IS NULL OR (fx_rate > 0 AND fx_rate <= 1000000));

COMMIT;
