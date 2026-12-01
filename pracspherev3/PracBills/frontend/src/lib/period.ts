/**
 * The working period: preset date ranges on the Indian financial year (1 April - 31 March).
 *
 * Every preset is worked out from "today" (Asia/Kolkata, `todayIso()`) each time it is read, never stored as dates,
 * so "This Month" saved in November is December's month in December. Only a custom range keeps its own dates.
 *
 * Words used here:
 * - "This X" is the whole period (This Month = 1st to the last day), "X to date" stops at today.
 * - Financial quarters: Q1 Apr-Jun, Q2 Jul-Sep, Q3 Oct-Dec, Q4 Jan-Mar. Half-years: H1 Apr-Sep, H2 Oct-Mar.
 * - Weeks run Monday to Sunday.
 * All dates are plain "YYYY-MM-DD" strings, both ends included.
 */

export interface Range { from: string; to: string }

/** What is remembered: a preset key, plus the dates only for "custom". */
export interface PeriodValue { preset: string; from?: string; to?: string }

export interface ResolvedPeriod extends Range { preset: string; label: string }

export const DEFAULT_PERIOD: PeriodValue = { preset: "this_month" };

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const ISO_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

// ---- plain date arithmetic on ISO strings (UTC maths, so the browser's time zone never shifts a day) ----

function pad(n: number): string { return String(n).padStart(2, "0"); }

function iso(y: number, m: number, d: number): string { return `${y}-${pad(m)}-${pad(d)}`; }

function parts(s: string): [number, number, number] {
  return [Number(s.slice(0, 4)), Number(s.slice(5, 7)), Number(s.slice(8, 10))];
}

/** A real calendar date in "YYYY-MM-DD" form (rejects 2026-02-30). */
export function isIsoDate(s: unknown): s is string {
  if (typeof s !== "string") return false;
  const m = ISO_RE.exec(s);
  if (!m) return false;
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])];
  return mo >= 1 && mo <= 12 && d >= 1 && d <= lastDay(y, mo);
}

export function lastDay(y: number, m: number): number { return new Date(Date.UTC(y, m, 0)).getUTCDate(); }

export function addDays(s: string, n: number): string {
  const [y, m, d] = parts(s);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
}

/** Add months to a (year, month) pair. */
function shiftMonth(y: number, m: number, n: number): [number, number] {
  const t = y * 12 + (m - 1) + n;
  return [Math.floor(t / 12), (t % 12) + 1];
}

function monthOf(y: number, m: number): Range { return { from: iso(y, m, 1), to: iso(y, m, lastDay(y, m)) }; }

/** Monday = 0 ... Sunday = 6. */
function weekday(s: string): number {
  const [y, m, d] = parts(s);
  return (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7;
}

// ---- the financial year ----

/** Start year of the FY a date falls in: 2026-11-21 -> 2026, 2027-02-10 -> 2026. */
export function fyStartYear(s: string): number {
  const [y, m] = parts(s);
  return m >= 4 ? y : y - 1;
}

export function fyName(startYear: number): string { return `${startYear}-${pad((startYear + 1) % 100)}`; }

export function fyRangeOf(startYear: number): Range { return { from: iso(startYear, 4, 1), to: iso(startYear + 1, 3, 31) }; }

/** Financial quarter index of a date: 0 = Q1 (Apr-Jun) ... 3 = Q4 (Jan-Mar). */
export function fyQuarter(s: string): number { return Math.floor(((parts(s)[1] + 8) % 12) / 3); }

export function quarterRange(startYear: number, q: number): Range {
  const [y1, m1] = shiftMonth(startYear, 4, q * 3);
  const [y3, m3] = shiftMonth(startYear, 4, q * 3 + 2);
  return { from: iso(y1, m1, 1), to: iso(y3, m3, lastDay(y3, m3)) };
}

/** 0 = H1 (Apr-Sep), 1 = H2 (Oct-Mar). */
export function fyHalf(s: string): number { return fyQuarter(s) < 2 ? 0 : 1; }

export function halfRange(startYear: number, h: number): Range {
  return { from: quarterRange(startYear, h * 2).from, to: quarterRange(startYear, h * 2 + 1).to };
}

const Q_MONTHS = ["Apr-Jun", "Jul-Sep", "Oct-Dec", "Jan-Mar"];
const H_MONTHS = ["Apr-Sep", "Oct-Mar"];

// ---- presets ----

interface Preset { key: string; group: string; label: (t: string) => string; range: (t: string) => Range; toDate?: boolean }

/** Earlier of two dates (a "to date" preset stops at today). */
function minIso(a: string, b: string): string { return a < b ? a : b; }

const fyOfT = (t: string) => fyStartYear(t);

const PRESETS: Preset[] = [
  { key: "today", group: "Days", label: () => "Today", range: (t) => ({ from: t, to: t }) },
  { key: "yesterday", group: "Days", label: () => "Yesterday", range: (t) => ({ from: addDays(t, -1), to: addDays(t, -1) }) },
  { key: "last_7_days", group: "Days", label: () => "Last 7 days", range: (t) => ({ from: addDays(t, -6), to: t }) },
  { key: "last_30_days", group: "Days", label: () => "Last 30 days", range: (t) => ({ from: addDays(t, -29), to: t }) },
  { key: "this_week", group: "Weeks and months", label: () => "This Week", range: (t) => { const s = addDays(t, -weekday(t)); return { from: s, to: addDays(s, 6) }; } },
  { key: "last_week", group: "Weeks and months", label: () => "Last Week", range: (t) => { const s = addDays(t, -weekday(t) - 7); return { from: s, to: addDays(s, 6) }; } },
  { key: "this_month", group: "Weeks and months", label: () => "This Month", range: (t) => monthOf(parts(t)[0], parts(t)[1]) },
  { key: "mtd", group: "Weeks and months", label: () => "Month to Date", toDate: true, range: (t) => ({ from: monthOf(parts(t)[0], parts(t)[1]).from, to: t }) },
  { key: "last_month", group: "Weeks and months", label: () => "Last Month", range: (t) => { const [y, m] = shiftMonth(parts(t)[0], parts(t)[1], -1); return monthOf(y, m); } },
  { key: "this_quarter", group: "Quarters", label: (t) => `This Quarter (Q${fyQuarter(t) + 1}, ${Q_MONTHS[fyQuarter(t)]})`, range: (t) => quarterRange(fyOfT(t), fyQuarter(t)) },
  { key: "qtd", group: "Quarters", label: () => "Quarter to Date", toDate: true, range: (t) => ({ from: quarterRange(fyOfT(t), fyQuarter(t)).from, to: t }) },
  { key: "last_quarter", group: "Quarters", label: () => "Last Quarter",
    range: (t) => (fyQuarter(t) === 0 ? quarterRange(fyOfT(t) - 1, 3) : quarterRange(fyOfT(t), fyQuarter(t) - 1)) },
  ...[0, 1, 2, 3].map((q): Preset => ({ key: `q${q + 1}`, group: "Quarters", label: (t) => `Q${q + 1} FY ${fyName(fyOfT(t))} (${Q_MONTHS[q]})`, range: (t) => quarterRange(fyOfT(t), q) })),
  { key: "this_half", group: "Half-years", label: (t) => `This Half-year (H${fyHalf(t) + 1}, ${H_MONTHS[fyHalf(t)]})`, range: (t) => halfRange(fyOfT(t), fyHalf(t)) },
  { key: "last_half", group: "Half-years", label: () => "Last Half-year",
    range: (t) => (fyHalf(t) === 0 ? halfRange(fyOfT(t) - 1, 1) : halfRange(fyOfT(t), 0)) },
  ...[0, 1].map((h): Preset => ({ key: `h${h + 1}`, group: "Half-years", label: (t) => `H${h + 1} FY ${fyName(fyOfT(t))} (${H_MONTHS[h]})`, range: (t) => halfRange(fyOfT(t), h) })),
  { key: "this_fy", group: "Financial years", label: (t) => `This Financial Year (FY ${fyName(fyOfT(t))})`, range: (t) => fyRangeOf(fyOfT(t)) },
  { key: "fytd", group: "Financial years", label: () => "Financial Year to Date", toDate: true, range: (t) => ({ from: fyRangeOf(fyOfT(t)).from, to: t }) },
  { key: "last_fy", group: "Financial years", label: (t) => `Last Financial Year (FY ${fyName(fyOfT(t) - 1)})`, range: (t) => fyRangeOf(fyOfT(t) - 1) },
];

const BY_KEY = new Map(PRESETS.map((p) => [p.key, p]));
const FY_KEY = /^fy:(\d{4})-(\d{2})$/;

/** "fy:2024-25" names a whole earlier financial year. */
export function fyKey(startYear: number): string { return `fy:${fyName(startYear)}`; }

function fyFromKey(key: string): number | null {
  const m = FY_KEY.exec(key);
  if (!m) return null;
  const y = Number(m[1]);
  return pad((y + 1) % 100) === m[2] ? y : null;
}

export function isKnownPreset(key: string): boolean { return key === "custom" || BY_KEY.has(key) || fyFromKey(key) !== null; }

/** True for presets that stop at today (MTD, QTD, FYTD). */
export function isToDate(key: string): boolean { return !!BY_KEY.get(key)?.toDate; }

/** The dates a period covers on `today`, or null when a custom range is incomplete or the wrong way round. */
export function resolvePeriod(v: PeriodValue, today: string): ResolvedPeriod | null {
  if (v.preset === "custom") {
    if (!isIsoDate(v.from) || !isIsoDate(v.to) || v.from > v.to) return null;
    return { preset: "custom", from: v.from, to: v.to, label: "Custom Range" };
  }
  const fy = fyFromKey(v.preset);
  if (fy !== null) return { preset: v.preset, ...fyRangeOf(fy), label: `FY ${fyName(fy)}` };
  const p = BY_KEY.get(v.preset);
  if (!p) return null;
  const r = p.range(today);
  return { preset: p.key, from: r.from, to: p.toDate ? minIso(r.to, today) : r.to, label: p.label(today) };
}

/** Never fails: an unknown or broken value falls back to the default (This Month). */
export function resolveOrDefault(v: PeriodValue | null | undefined, today: string): ResolvedPeriod {
  return (v && resolvePeriod(v, today)) || (resolvePeriod(DEFAULT_PERIOD, today) as ResolvedPeriod);
}

/**
 * Options for the selector, grouped; earlier financial years from the one before last, `fyCount` in all, none before
 * `firstFy` (the F.Y. the business began in, when its date of incorporation is known).
 */
export function presetGroups(today: string, fyCount = 10, firstFy?: number): { label: string; options: { value: string; label: string }[] }[] {
  const groups: { label: string; options: { value: string; label: string }[] }[] = [];
  for (const p of PRESETS) {
    let g = groups.find((x) => x.label === p.group);
    if (!g) { g = { label: p.group, options: [] }; groups.push(g); }
    g.options.push({ value: p.key, label: p.label(today) });
  }
  const cur = fyStartYear(today);
  const older = Array.from({ length: Math.max(0, fyCount - 2) }, (_, i) => cur - 2 - i).filter((y) => firstFy === undefined || y >= firstFy);
  if (older.length) groups.find((g) => g.label === "Financial years")!.options.push(...older.map((y) => ({ value: fyKey(y), label: `FY ${fyName(y)}` })));
  groups.push({ label: "Other", options: [{ value: "custom", label: "Custom Range" }] });
  return groups;
}

// ---- showing and passing a period ----

/** "2026-11-01" -> "01 Nov 2026". */
export function longDate(s: string): string {
  const [y, m, d] = parts(s);
  return `${pad(d)} ${MON[m - 1]} ${y}`;
}

/** "01 Nov 2026 – 30 Nov 2026" (one date when both ends are the same day). */
export function formatRange(r: Range): string {
  return r.from === r.to ? longDate(r.from) : `${longDate(r.from)} – ${longDate(r.to)}`;
}

/** For export file names: "01-11-2026_to_30-11-2026". */
export function rangeTag(r: Range): string {
  const dm = (s: string) => `${s.slice(8, 10)}-${s.slice(5, 7)}-${s.slice(0, 4)}`;
  return r.from === r.to ? dm(r.from) : `${dm(r.from)}_to_${dm(r.to)}`;
}

/** "Sales Register" + period -> "Sales Register 01-11-2026_to_30-11-2026". */
export function exportName(title: string, r: Range): string { return `${title} ${rangeTag(r)}`; }

/**
 * The date an "as on" view (outstanding, ageing, balance sheet) is worked out for: the end of the period,
 * or today when the period is still running (an outstanding report as on 31 March next year would age bills
 * by days that have not happened yet).
 */
export function asOnDate(r: Range, today: string): string { return r.from <= today && today < r.to ? today : r.to; }

/**
 * Read a period from a URL: `?period=this_quarter` or `?period=custom&from=...&to=...`. A bare `from` is not a period
 * (the document editor uses `?from=<document id>` for "convert from").
 */
export function periodFromSearch(sp: URLSearchParams): PeriodValue | null {
  const preset = sp.get("period");
  if (!preset) return null;
  if (preset !== "custom") return isKnownPreset(preset) ? { preset } : null;
  const from = sp.get("from") ?? undefined;
  const to = sp.get("to") ?? undefined;
  return isIsoDate(from) && isIsoDate(to) && from <= to ? { preset: "custom", from, to } : null;
}

/** Take a period out of a URL's parameters (after the person picks another one, a stale link must not win on reload). */
export function stripPeriod(sp: URLSearchParams): URLSearchParams {
  const out = new URLSearchParams(sp);
  if (out.get("period") === "custom") { out.delete("from"); out.delete("to"); }
  out.delete("period");
  return out;
}

/** The URL parameters for a period (presets travel as their key, so a shared link stays "This Month"). */
export function periodToSearch(v: PeriodValue): Record<string, string> {
  return v.preset === "custom" && v.from && v.to ? { period: "custom", from: v.from, to: v.to } : { period: v.preset };
}

/** Parse what was saved in the browser; anything unexpected is dropped. */
export function parseStored(raw: string | null): PeriodValue | null {
  if (!raw) return null;
  try {
    const v = JSON.parse(raw) as PeriodValue;
    if (!v || typeof v.preset !== "string" || !isKnownPreset(v.preset)) return null;
    if (v.preset === "custom") return isIsoDate(v.from) && isIsoDate(v.to) && v.from <= v.to ? { preset: "custom", from: v.from, to: v.to } : null;
    return { preset: v.preset };
  } catch {
    return null;
  }
}

// ---- comparing with another period ----

export type CompareMode = "off" | "previous" | "last_year";

/** Move a date by whole months; the last day of a month stays the last day ("2026-11-30" - 1 month = "2026-10-31"). */
export function shiftMonths(s: string, n: number): string {
  const [y, m, d] = parts(s);
  const [ty, tm] = shiftMonth(y, m, n);
  const end = d === lastDay(y, m);
  return iso(ty, tm, end ? lastDay(ty, tm) : Math.min(d, lastDay(ty, tm)));
}

const PREV_MONTHS: Record<string, number> = { mtd: 1, qtd: 3, fytd: 12 };

/**
 * The period to compare with.
 * - "last_year": the same dates a year earlier (29 Feb becomes 28 Feb).
 * - "previous": the period just before, of the same kind: Month to Date against the same days of last month, Quarter to
 *   Date against last quarter, FY to Date against last year to the same day; a run of whole months against the same
 *   number of months before it (This Quarter against last quarter, This F.Y. against last F.Y.); anything else against the
 *   same number of days just before it.
 */
export function compareRange(p: { preset?: string; from: string; to: string }, mode: Exclude<CompareMode, "off">): Range {
  if (mode === "last_year") return { from: shiftMonths(p.from, -12), to: shiftMonths(p.to, -12) };
  const k = p.preset ? PREV_MONTHS[p.preset] : undefined;
  if (k) return { from: shiftMonths(p.from, -k), to: shiftMonths(p.to, -k) };
  const [fy, fm, fd] = parts(p.from);
  const [ty, tm, td] = parts(p.to);
  if (fd === 1 && td === lastDay(ty, tm)) {
    const months = (ty - fy) * 12 + (tm - fm) + 1;
    const [sy, sm] = shiftMonth(fy, fm, -months);
    const [ey, em] = shiftMonth(ty, tm, -months);
    return { from: iso(sy, sm, 1), to: iso(ey, em, lastDay(ey, em)) };
  }
  const days = Math.round((Date.UTC(ty, tm - 1, td) - Date.UTC(fy, fm - 1, fd)) / 86_400_000) + 1;
  return { from: addDays(p.from, -days), to: addDays(p.from, -1) };
}

/** "+12.5%" / "-3.0%" / "new" (nothing before) / "" (both nil). */
export function changeText(now: number, before: number): string {
  if (!before) return now ? "new" : "";
  const pct = ((now - before) / Math.abs(before)) * 100;
  return `${pct >= 0 ? "+" : ""}${pct.toFixed(1)}%`;
}

