/* The period filter shared by the cash book, the petty cash reports and the expense pages (one-cashbook's "Duration", Sai 17-11-2026):
   All time, Today, This week, This month, Last month, This financial year (April to March) or a custom range. */
import { DatePicker, Select, Space } from "antd";
import dayjs, { type Dayjs } from "dayjs";
import { useState, type ReactNode } from "react";

import { ddmmyyyy } from "../expenses/shared";

export type Duration = "all" | "today" | "week" | "month" | "last_month" | "fy" | "custom";
export const DURATIONS: Record<Duration, string> = { all: "All time", today: "Today", week: "This week", month: "This month", last_month: "Last month",
  fy: "This financial year", custom: "Custom range" };

/** The dates a duration covers (Indian financial year: April to March). */
export function rangeOf(d: Duration, custom: [Dayjs, Dayjs] | null, now = dayjs()): [string | null, string | null] {
  const f = (x: Dayjs) => x.format("YYYY-MM-DD");
  switch (d) {
    case "today": return [f(now), f(now)];
    case "week": return [f(now.subtract((now.day() + 6) % 7, "day")), f(now)];
    case "month": return [f(now.startOf("month")), f(now)];
    case "last_month": { const m = now.subtract(1, "month"); return [f(m.startOf("month")), f(m.endOf("month"))]; }
    case "fy": { const y = now.month() >= 3 ? now.year() : now.year() - 1; return [`${y}-04-01`, `${y + 1}-03-31`]; }
    case "custom": return custom ? [f(custom[0]), f(custom[1])] : [null, null];
    default: return [null, null];
  }
}

export interface Period {
  dur: Duration; from: string | null; to: string | null;
  /** "All time", or "01-11-2026 to 17-11-2026". */
  label: string;
  /** Whether an ISO date (YYYY-MM-DD...) falls in the period. */
  has: (iso: string | null | undefined) => boolean;
  picker: ReactNode;
}

/** A period and its picker (a Select, plus a range picker for Custom). */
export function usePeriod(initial: Duration = "all", size: "small" | "middle" = "middle"): Period {
  const [dur, setDur] = useState<Duration>(initial);
  const [custom, setCustom] = useState<[Dayjs, Dayjs] | null>(null);
  const [from, to] = rangeOf(dur, custom);
  const has = (iso: string | null | undefined) => { const d = (iso ?? "").slice(0, 10); return !!d && (!from || d >= from) && (!to || d <= to); };
  const label = dur === "all" ? DURATIONS.all : from || to ? `${ddmmyyyy(from) || "start"} to ${ddmmyyyy(to) || "today"}` : DURATIONS[dur];
  const picker = (
    <Space size={6} wrap>
      <Select size={size} aria-label="Period" value={dur} onChange={setDur} style={{ width: size === "small" ? 170 : 190 }}
        options={(Object.keys(DURATIONS) as Duration[]).map((k) => ({ value: k, label: DURATIONS[k] }))} />
      {dur === "custom" && <DatePicker.RangePicker size={size} format="DD-MM-YYYY" value={custom} onChange={(v) => setCustom(v && v[0] && v[1] ? [v[0], v[1]] : null)} />}
    </Space>
  );
  return { dur, from, to, label, has: (iso) => dur === "all" || has(iso), picker };
}
