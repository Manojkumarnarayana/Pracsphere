export type EntityType = "individual" | "huf" | "firm" | "company";

export type AccessLevel = "admin" | "manager" | "member" | "viewer";

export interface User {
  id: number;
  username: string;
  full_name: string;
  is_admin: boolean;
  access_level: AccessLevel;
  can_write: boolean; // false = view-only (PracAuth app:practax:viewer, or a local viewer)
  active?: boolean;
}

/** GET /api/tax/config: the rate set for one year plus the server's current FY and filing season. */
export interface TaxConfig {
  rates_version: string;
  financial_year: string;
  assessment_year: string;
  requested_fy: string;
  rates_fy: string;
  rates_exact: boolean;
  rates_verified: boolean;
  rates?: RatesStatus;
  act: string;
  year_label: string;
  filing_label: string;
  current_fy: string;
  filing_ay: string;
  known_fys: string[];
  section_labels: Record<string, string>;
  tds_form_labels: Record<string, string>;
  itr_due_dates: Record<string, string>;
  disclaimer: string;
}

export interface Presumptive {
  scheme: "44AD" | "44ADA" | "44AE";
  eligible: boolean;
  deemed_income: number;
  income: number;
  limit?: number;
  turnover?: number;
  enhanced_limit_applied?: boolean;
  advance_tax_single_instalment: boolean;
  notes: string[];
}

export interface ActivityRow {
  id: string;
  ts: string;
  actor: string;
  actor_kind: string;
  action: string;
  entity_type: string;
  entity_id: string;
  label: string;
  summary: string;
  ip: string;
}

export interface Client {
  id: number;
  name: string;
  pan: string;
  entity_type: EntityType;
  dob_or_incorporation: string | null;
  regime_preference: "old" | "new" | "auto";
  resident: boolean;
  tan: string | null;
  is_tds_deductor: boolean;
  tds_forms: string[];
  advance_tax_applicable: boolean;
  tax_audit_applicable: boolean;
  tp_applicable: boolean;
  has_business_income: boolean;
  email: string | null;
  phone: string | null;
  notes: string | null;
  active: boolean;
  // PracHub party link (PLATFORM-CONTRACTS.md, contract 1); PracHub owns the party, PracTax keeps id + snapshot
  party_id?: string | null;
  party_name?: string;
  party_entity_type?: string;
  party_identifier?: string;
  portal_visible?: boolean;
}

export interface PartySnapshot {
  party_id: string;
  party_name: string;
  party_entity_type: string;
  party_identifier: string;
}

export interface CalendarEvent {
  key: string;
  client_id: number;
  client_name: string;
  category: string;
  title: string;
  due_date: string;
  status: "completed" | "overdue" | "due_soon" | "upcoming";
  days_left: number;
  completed_via?: string | null;
}

export interface Dashboard {
  as_of: string;
  financial_year: string;
  filing_ay: string;
  counts: Record<string, number>;
  itr_by_status: Record<string, number>;
  overdue: CalendarEvent[];
  upcoming: CalendarEvent[];
  overdue_notices: { id: number; client_name: string; section: string; response_due_date: string }[];
  regime_snapshot: {
    client_id: number;
    client_name: string;
    label: string;
    old_tax: number | null;
    new_tax: number | null;
    recommended: string;
    savings: number;
    computed_on: string;
  }[];
}

export interface RegimeResult {
  regime: string;
  age_category?: string;
  heads: Record<string, number>;
  gross_total_income: number;
  deductions: Record<string, number>;
  total_deductions: number;
  total_income: number;
  slab_breakdown: { from: number; to: number | null; rate: number; income_in_slab: number; tax: number }[];
  special_tax_detail: { label: string; amount: number; rate: number; tax: number }[];
  tax_on_normal_income: number;
  tax_on_special_income: number;
  rebate_87a: number;
  rebate_marginal_relief: number;
  tax_after_rebate: number;
  surcharge_rate: number;
  surcharge: number;
  surcharge_marginal_relief: number;
  dividend_surcharge_capped?: boolean;
  cess: number;
  total_tax: number;
  tax_already_paid: number;
  net_payable: number;
  effective_rate: number;
  /** Firms / companies: loss set-off and carry-forward (Schedule CFL). */
  losses?: LossSchedule;
}

export interface BfLossRow {
  ay: string;
  amount: number;
  eligible: boolean;
  reason: string;
  set_off: number;
  carried_forward: number;
  last_ay_to_set_off: string;
}

export interface LossSchedule {
  assessment_year: string;
  current_year_business_loss: number;
  set_off_against_other_income: number;
  current_year_loss_carried_forward: number;
  current_year_last_ay_to_set_off: string | null;
  brought_forward: BfLossRow[];
  brought_forward_set_off: number;
  carried_forward_total: number;
  note: string;
}

export interface Comparison {
  old: RegimeResult | null;
  new: RegimeResult | null;
  single: RegimeResult | null;
  recommended: string;
  savings: number;
  rates_version: string;
  financial_year: string;
  assessment_year: string;
  act: string;
  year_label: string;
  section_labels: Record<string, string>;
  rates_verified: boolean;
  rates?: RatesStatus;
  rates_exact: boolean;
  rates_fy: string;
  saved_id?: number;
  losses_note?: string;
}

export interface TdsEntry {
  id: number;
  client_id: number;
  fy: string;
  section: string;
  deductee_name: string;
  deductee_pan: string | null;
  payee_type: string;
  payment_date: string;
  amount: number;
  cumulative_before: number;
  rate_applied: number;
  tds_computed: number;
  tds_deducted: number;
  deduction_date: string;
  challan_id: number | null;
  quarter: string;
  form: string;
  due_date: string;
  deposit_date: string | null;
  flags: string[];
  short_deduction: number;
  late_deposit_interest: number;
  late_deduction_interest: number;
  challan: { id: number; bsr_code: string; serial_no: string; challan_date: string; amount: number } | null;
}

export interface Challan {
  id: number;
  client_id: number;
  fy: string;
  bsr_code: string;
  serial_no: string;
  challan_date: string;
  amount: number;
  interest_paid: number;
  allocated: number;
  balance: number;
}

export interface TdsReturn {
  id: number | null;
  client_id: number;
  fy: string;
  quarter: string;
  form: string;
  status: string;
  filed_date: string | null;
  token_number: string | null;
  notes?: string | null;
  form_label: string; // "26Q", or "Form 140 (was 26Q)" from tax year 2026-27
  certificate: string | null; // "Form 16A", or "Form 131 (was Form 16A)" from tax year 2026-27
  certificate_due_date: string | null;
  certificates_issued_date: string | null;
  certificate_overdue: boolean;
  due_date: string;
  overdue: boolean;
  late_filed: boolean;
  entries: number;
  tds_total: number;
  fee_234e: number;
}

export interface TdsSection {
  section: string;
  rate: number;
  rate_individual: number | null;
  threshold: number;
  kind: string;
  form: string;
  description: string;
  manual: boolean;
}

export interface Itr {
  id: number;
  client_id: number;
  client_name: string;
  ay: string;
  form_suggested: string | null;
  form_filed: string | null;
  status: string;
  due_date: string;
  filed_date: string | null;
  ack_number: string | null;
  is_revised: boolean;
  overdue: boolean;
  days_left: number;
  belated: boolean;
  belated_after_last_date?: boolean;
  belated_revised_last_date?: string; // = belated_last_date (kept for compatibility)
  belated_last_date?: string;
  revised_last_date?: string;
  revised_after_last_date?: boolean;
  fee_late_revision?: number | null;
  next_statuses: string[];
  notes: string | null;
  total_income: number | null;
  tax_unpaid: number | null;
  fee_234f: number | null;
  interest_234a: { months: number; base: number; interest: number } | null;
  /** gap1 P2-12: last day to e-verify a filed return (30 days, cited and unverified); null once e-verified. */
  everify_by?: string | null;
  everify_overdue?: boolean;
  everify_source?: string;
  /** Notified CBDT extension behind the stored due date (base date and circular), if any. */
  due_extension?: { base_due_date: string; citation: string } | null;
  review?: ItrReview;
  rates?: RatesStatus | null;
}

export interface Notice {
  id: number;
  client_id: number;
  client_name: string;
  ay: string | null;
  section: string;
  din: string | null;
  notice_date: string | null;
  received_date: string;
  response_due_date: string | null;
  status: string;
  reply_date: string | null;
  hearing_date: string | null;
  demand_amount: number | null;
  description: string | null;
  notes: string | null;
  overdue: boolean;
  days_left: number | null;
}

export interface AdvancePosition {
  fy: string;
  estimated_tax: number;
  regime_used: string | null;
  tax_source: string;
  tds_tcs_credit: number;
  net_liability: number;
  applicable: boolean;
  exempt_senior_no_business: boolean;
  schedule: {
    instalment: number;
    due_date: string;
    cumulative_percent: number;
    this_instalment: number;
    cumulative_required: number;
    paid_up_to_date: number;
    shortfall: number;
    interest_234c: number;
    status: string;
  }[];
  interest_234c: number;
  interest_234b: { applicable: boolean; months: number; shortfall: number; interest: number };
  total_interest: number;
  advance_tax_paid: number;
  self_assessment_paid: number;
  balance_after_advance: number;
  plan: { regime: string; tds_tcs_credit: number; manual_tax: number | null; presumptive: boolean; inputs: Record<string, unknown> | null } | null;
  payments: { id: number; kind: string; paid_date: string; amount: number; bsr_code: string | null; serial_no: string | null }[];
}

// ---- gap1 P0-07: rate-set register, unverified-rates guard, ITR maker-checker
export interface RatesStatus {
  rate_set: string;
  rates_exact?: boolean;
  rates_version: string;
  verified: boolean;
  verified_by: string | null;
  verified_on: string | null;
  warning: string | null;
  lock_reason: string | null;
}

export interface ReviewStep {
  key: "prepared" | "approved";
  label: string;
  done: boolean;
  by: string | null;
  at: string | null;
  lock: string | null;
}

export interface ItrReview {
  steps: ReviewStep[];
  done: number;
  total: number;
  filing_lock: string | null;
  maker_checker: boolean;
}

export interface SavedComputation {
  id: number;
  client_id: number;
  ay: string;
  label: string;
  recommended: string;
  savings: number;
  old_tax: number | null;
  new_tax: number | null;
  created_at: string;
  rates_fy: string | null;
  rates_version: string | null;
  is_final: boolean;
  finalized_by_name: string | null;
  finalized_at: string | null;
  rates: RatesStatus | null;
  rates_stale: boolean;
  final_lock_reason: string | null;
}

export interface RateVerification {
  id: number;
  rate_set: string;
  rates_version: string;
  verifier_name: string;
  verified_on: string;
  source: string;
  notes: string | null;
  recorded_by_name: string;
  recorded_at: string;
  revoked_at: string | null;
  revoked_by_name: string | null;
  revoke_reason: string | null;
}

export interface RateSet {
  key: string;
  label: string;
  act: string;
  rates_version: string;
  status: "verified" | "unverified";
  verified_by: string | null;
  verified_on: string | null;
  citation_count: number;
  citation_note: string;
  history: RateVerification[];
  citations?: { name: string; citation: string }[];
}
