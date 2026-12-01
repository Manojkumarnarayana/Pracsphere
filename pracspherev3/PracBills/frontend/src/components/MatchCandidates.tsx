/** Match candidates of a statement line (Banking 2.0, BK2-03): scored by services/bank_match.py, best first, each with
 * its level, score and reasons. A group or settlement links several records; when the bank kept a fee, the fee is recorded
 * with the match (GST inside it, the bank's GSTIN for input credit). Matching only links: nothing is posted. */
import { Button, Input, Select, Space } from "antd";
import { useState } from "react";

import { DataTable, EmptyState, StatusTag } from "./ui";
import { levelTone, matchBody, type MatchCandidate } from "../lib/bank";
import { dmy, money } from "../lib/format";

type FeeChoice = { tax_rate: string; gstin: string };

function Fee({ c, value, onChange }: { c: MatchCandidate; value: FeeChoice; onChange: (v: FeeChoice) => void }) {
  if (!c.fee) return null;
  return (
    <div className="pb-cand__fee">
      <div><strong>Bank's fee ₹ {money(c.fee.amount)}</strong> is recorded with this match, so the line closes exactly.</div>
      <Space size={8} wrap>
        <span className="pb-muted">GST in the fee</span>
        <Select size="small" style={{ width: 90 }} value={value.tax_rate} aria-label="GST in the fee" onChange={(v) => onChange({ ...value, tax_rate: v })}
                options={[{ value: "18", label: "18%" }, { value: "0", label: "None" }]} />
        {value.tax_rate !== "0" && <Input size="small" style={{ width: 190 }} maxLength={15} placeholder="Bank's GSTIN (for input credit)" aria-label="Bank's GSTIN"
                                          value={value.gstin} onChange={(e) => onChange({ ...value, gstin: e.target.value.toUpperCase() })} />}
      </Space>
    </div>
  );
}

const titleOf = (c: MatchCandidate) => `${c.label}${c.party ? `: ${c.party}` : ""}${c.type === "group" ? "" : ` ${c.number ?? ""}`}`.trim();

export default function MatchCandidates({ items, loading, saving, onMatch }: {
  items: MatchCandidate[]; loading?: boolean; saving?: boolean; onMatch: (body: Record<string, unknown>) => void;
}) {
  const [fees, setFees] = useState<Record<string, FeeChoice>>({});
  const feeOf = (c: MatchCandidate) => fees[c.key] ?? { tax_rate: c.fee?.tax_rate ?? "18", gstin: "" };
  return (
    <DataTable size="small" rowKey="key" loading={loading} dataSource={items} pagination={false} scroll={{ x: 560 }} className="pb-cands"
               locale={{ emptyText: <EmptyState compact title="No existing entry found" description="Nothing in the books fits this line. Categorize it instead." /> }}
               columns={[
                 { title: "Match", key: "lvl", width: 100, grid: { value: (c) => c.level, text: (c) => (c.tie ? "Tie" : c.level_label), filter: "choice" },
                   render: (_, c) => <Space size={4} wrap><StatusTag tone={levelTone(c)}>{c.tie ? "Tie" : c.level_label}</StatusTag>
                     <span className="pb-cand__score" title="How sure the match is (0-100)">{c.score}</span></Space> },
                 { title: "Entry and why", key: "what", grid: { value: titleOf, text: (c) => `${titleOf(c)} ${c.reasons.join(" ")}` },
                   render: (_, c) => <>
                     <div>{titleOf(c)}</div>
                     <div className="pb-muted">{c.date ? dmy(c.date) : ""}{c.partial ? ` · links ₹ ${money(c.link_amount)} of ₹ ${money(c.open_amount ?? c.link_amount)} open` : ""}</div>
                     <ul className="pb-cand__why">{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                     {c.items && <ul className="pb-cand__items">{c.items.map((x) => <li key={x.key}>
                       <span>{x.date ? dmy(x.date) : ""} {x.label}{x.party ? `: ${x.party}` : ""} {x.number}</span><span>₹ {money(x.link_amount)}</span></li>)}</ul>}
                     <Fee c={c} value={feeOf(c)} onChange={(v) => setFees((f) => ({ ...f, [c.key]: v }))} /></> },
                 { title: "Amount", key: "amt", width: 96, align: "right", grid: { value: (c) => Math.abs(Number(c.amount)) },
                   render: (_, c) => money(Math.abs(Number(c.amount))) },
                 { title: "", key: "m", width: 116, fixed: "right", render: (_, c) => (
                   <Button size="small" type="primary" loading={saving} onClick={() => onMatch(matchBody(c, c.fee ? feeOf(c) : undefined))}>
                     {c.fee ? "Match + fee" : c.type === "group" ? `Match all ${c.links.length}` : "Match"}
                   </Button>) },
               ]} />
  );
}
