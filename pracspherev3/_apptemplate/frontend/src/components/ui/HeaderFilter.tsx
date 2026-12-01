import { Input, Select } from "antd";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";

/*
 * Header filter (DESIGN.md section 6, "Column filters", Sai 2026-11-13). The column title itself is the filter: click
 * it and the title turns into a box in the header; rows narrow as you type or tick, with no icon, panel or Apply button.
 *   - search: a text box. Plain text keeps the rows containing it; on amount columns ">5000", "<=100" and "=250" compare
 *     by value; dates are found as shown (01-11-2026) or as stored (2026-11-01).
 *   - choice: a multi-select of the column's values, open as soon as the title is clicked.
 * Esc clears the filter; leaving an empty box brings the title back; a set filter stays visible in the header.
 * `DataTable` puts this in every data column. Sorting stays on the arrows beside the title.
 * antd also draws every title in a hidden, zero-height measure row (tables with `scroll.x`), so each box exists twice:
 * only the copy in the real header takes focus or opens its list, else the hidden copy steals focus and the box
 * closes as soon as it opens (2026-11-13, PracBills bank statement).
 */

export type HeaderFilterMode = "search" | "choice";

interface Props {
  title: ReactNode;
  label: string;                // lower-case column name for accessible names: "Filter by date"
  mode: HeaderFilterMode;
  options?: string[];           // choice mode: the column's values
  value: string[];              // search: [query]; choice: the ticked values
  editing: boolean;             // just clicked: show the box and focus it
  onOpen: () => void;
  onClose: () => void;
  onChange: (value: string[]) => void;
}

const stop = (e: { stopPropagation: () => void }) => e.stopPropagation();  // keep clicks and keys from sorting the column

const inMeasureRow = (el: Element | null): boolean => !!el?.closest(".ant-table-measure-row");

export default function HeaderFilter({ title, label, mode, options = [], value, editing, onOpen, onClose, onChange }: Props) {
  const box = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const on = editing || value.length > 0;
  useLayoutEffect(() => {  // focus (and open the list of) the copy in the real header only
    if (!editing || !box.current || inMeasureRow(box.current)) return;
    if (mode === "choice") setOpen(true);
    box.current.querySelector<HTMLInputElement>("input")?.focus();
  }, [editing, mode, on]);
  if (!on) {
    return (
      <button type="button" className="pr-th-filter" aria-label={`Filter by ${label}`} title="Click to filter"
        onClick={(e) => { e.stopPropagation(); onOpen(); }} onKeyDown={stop}>{title}</button>
    );
  }
  const esc = (e: { key: string }) => { if (e.key === "Escape") { onChange([]); onClose(); } };
  return (
    <span ref={box} className="pr-th-filter pr-th-filter--on" onClick={stop} onKeyDown={(e) => { stop(e); esc(e); }}>
      {mode === "choice" ? (
        <Select<string[]> mode="multiple" size="small" open={open} onOpenChange={setOpen} allowClear showSearch
          maxTagCount="responsive" popupMatchSelectWidth={false} placeholder={typeof title === "string" ? title : label}
          aria-label={`Filter by ${label}`} value={value} options={options.map((o) => ({ value: o, label: o }))}
          onChange={(v) => onChange(v)} onBlur={() => { setOpen(false); onClose(); }} />
      ) : (
        <Input size="small" allowClear placeholder={typeof title === "string" ? title : label}
          aria-label={`Filter by ${label}`} value={value[0] ?? ""}
          onChange={(e) => onChange(e.target.value ? [e.target.value] : [])} onBlur={onClose} />
      )}
    </span>
  );
}

const NUM = /^-?\d+(\.\d+)?$/;
const num = (v: unknown): number => {
  if (typeof v === "number") return v;
  if (typeof v !== "string") return NaN;
  const t = v.replace(/[₹,\s]/g, "");
  return NUM.test(t) ? Number(t) : NaN;
};
const OP = /^(>=|<=|>|<|=)\s*(.+)$/;
const ISO = /^(\d{4})-(\d{2})-(\d{2})/;

/** Does a cell match what was typed in its header box? `text` is what the cell shows or is found by, `value` its raw value. */
export function matchCell(query: string, text: string, value?: unknown): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  const op = OP.exec(q);
  if (op) {
    const want = num(op[2]);
    if (!Number.isNaN(want)) {
      const got = Number.isNaN(num(value)) ? num(text) : num(value);
      if (Number.isNaN(got)) return false;
      return op[1] === ">" ? got > want : op[1] === "<" ? got < want : op[1] === ">=" ? got >= want : op[1] === "<=" ? got <= want : got === want;
    }
  }
  const hay = text.toLowerCase();
  if (hay.includes(q)) return true;
  if (/\d/.test(q) && hay.replace(/,/g, "").includes(q.replace(/,/g, ""))) return true;  // 1,23,456.00 found by 123456
  const d = typeof value === "string" ? ISO.exec(value) : null;  // a date typed the way it is shown
  return !!d && (`${d[3]}-${d[2]}-${d[1]}`.includes(q) || `${d[3]}/${d[2]}/${d[1]}`.includes(q));
}
