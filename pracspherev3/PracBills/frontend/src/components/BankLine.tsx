/** A bank statement line as the Banking screens show it: its type, the narration's reading (chips), what is suggested for
 * it and its processing status. Shared by the Statement tab and the review drawer (Banking 2.0). */
import { Space } from "antd";

import { StatusTag } from "./ui";

type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

/** What the narration says (services/bank_narration.py). */
export interface Parsed {
  channel: string; channel_label: string; counterparty: string; vpa: string; vpa_masked: boolean; bank: string; ifsc: string;
  account_tail: string; utr: string; note: string; hints: string[]; type_suggestion: string; next_step: string; reasons: string[];
  identifier: { type: string; value: string; masked: boolean } | null;
}
/** What a processed line is linked to (bank_line_links): matched records and records created from the line. */
export interface LineLink { key: string; kind: string; record_id: string; amount: string; origin: "matched" | "created"; level: number | null; score: number | null }
export interface Line {
  id: string; bank_account_id: string; date: string; description: string; reference: string; withdrawal: string | null; deposit: string | null;
  amount: string; balance: string | null; status: string; link_kind: string; link_id: string | null; suggestion: Any | null; candidates?: number;
  posting: "" | "matched" | "created"; reconciled: boolean; flag: string; exclude_reason: string; note: string; seq: number;
  parsed: Parsed; links: LineLink[];
  /** the last failed one-click posting of its suggestion (the exception queue, BK2-05) */
  exception?: { code: string; message: string; at?: string | null; by?: string; rule?: string | null } | null;
  match?: { count: number; best_level: number | null; best_label: string | null; exact: string | null };
}

/** How a remembered identifier reads on screen. */
export const identText = (i: { type: string; value: string } | null | undefined) =>
  !i ? "" : i.type === "ifsc_account" ? `account ...${i.value.slice(-4)} (${i.value.slice(0, 11)})`
    : i.type === "vpa" && i.value.startsWith("xx") ? `XX${i.value.slice(2)}` : i.value;

/** The narration's reading under it: channel, who, the payer's note and hints. */
export function NarrationChips({ p }: { p?: Parsed }) {
  if (!p || p.channel === "unknown") return null;
  const who = p.counterparty || p.vpa || (p.account_tail ? `account ...${p.account_tail}` : "");
  return (
    <Space size={4} wrap className="pb-narration">
      <StatusTag tone="slate" outline>{p.channel_label}</StatusTag>
      {who && <span>{who}{p.counterparty && p.vpa ? ` · ${p.vpa}` : ""}{p.bank ? ` · ${p.bank}` : ""}</span>}
      {p.note && <span className="pb-muted">"{p.note}"</span>}
      {p.hints.map((x) => <StatusTag key={x} tone="blue" outline>{x}</StatusTag>)}
    </Space>
  );
}

/** Where a suggestion comes from, as its tag reads. */
export function suggestionTag(s: Any): string {
  return s.source === "memory" ? `Remembered${s.confidence === "medium" ? " (check)" : ""}` : s.source === "own_account" ? "Own account"
    : `Rule: ${s.rule}${s.ready ? " (ready)" : s.confidence === "medium" ? " (check)" : ""}`;
}

/** What a suggestion would do, in words: an entry type, a split in n parts, or linking an existing entry. */
export function suggestionLabel(s: Any, types: { key: string; label: string }[]): string {
  if (s.kind === "match") return `link ${s.record ?? "an existing entry"}`;
  if (s.type === "split") return `split in ${(s.split ?? []).length} parts`;
  return types.find((t) => t.key === s.type)?.label ?? s.type;
}

/** What is suggested for a line still to process, and why. */
export function SuggestionLine({ l }: { l: Line }) {
  const s = l.suggestion;
  if (l.status !== "uncategorized") return null;
  const failed = l.exception?.message ? l.exception : s?.error;
  if (failed) return <div><StatusTag tone="red" outline>Could not post{s?.rule ? ` (rule ${s.rule})` : ""}: {failed.message}</StatusTag></div>;
  if (!s?.type && s?.kind !== "match") return l.parsed?.next_step ? <div className="pb-muted">Next: {l.parsed.next_step}</div> : null;
  return <div><StatusTag tone={s.confidence === "medium" ? "orange" : "green"} outline>{suggestionTag(s)}</StatusTag> <span className="pb-muted">{s.why}</span>
    {s.conflicts?.length > 0 && <> <StatusTag tone="orange">{s.conflicts.length === 1 ? `Rule ${s.conflicts[0].rule} disagrees` : `${s.conflicts.length} rules disagree`}</StatusTag></>}</div>;
}

/** A processed line's status: matched to one or several entries (and a fee recorded with it), recorded from the line, or
 * split into several entries ("+ 1 new": a fee or a split part made from the line). */
export function processedLabel(l: Pick<Line, "links">): string {
  const matched = (l.links ?? []).filter((x) => x.origin === "matched").length;
  const made = (l.links ?? []).length - matched;
  if (!matched) return made > 1 ? `Split in ${made}` : "Recorded";
  return `Matched${matched > 1 ? ` to ${matched}` : ""}${made ? ` + ${made} new` : ""}`;  // a fee or a split part made from the line
}

/** The processing status tag of a line: to process (orange), processed (green), excluded (slate). */
export function LineStatusTag({ l, reasonLabel }: { l: Line; reasonLabel: (k: string) => string }) {
  if (l.status === "uncategorized") {
    if (l.match?.exact) return <StatusTag tone="blue">Exact match</StatusTag>;
    if (l.candidates) return <StatusTag tone="blue" outline>{l.candidates} match{l.candidates > 1 ? "es" : ""}{l.match?.best_label ? ` (${l.match.best_label.toLowerCase()})` : ""}</StatusTag>;
    return <StatusTag tone="orange" outline>To process</StatusTag>;
  }
  if (l.status === "excluded") return <span title={l.note || undefined}><StatusTag tone="slate" outline>Excluded: {reasonLabel(l.exclude_reason)}</StatusTag></span>;
  return <StatusTag tone="green">{processedLabel(l)}</StatusTag>;
}
