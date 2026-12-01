import { CopyOutlined } from "@ant-design/icons";
import { Alert, App, Button, Checkbox, Input, Modal } from "antd";
import { useMemo, useState } from "react";

import { ApiError } from "../api/client";
import { DataTable, StatusTag, type DataColumn } from "../components/ui";
import { ddmmyyyy, money, num } from "../expenses/shared";
import { parseDate, parseTsv, toTsv } from "../expenses/sheetCore";
import { pc, useHeads, useParties, usePcRefresh } from "./api";
import { BULK_COLUMNS, KINDS_FOR, MODE_LABEL, readBulk, type Book, type BulkRow } from "./core";
import { errText } from "./dialogs";

interface Line extends BulkRow { n: number; problem: string; newParty: boolean }

/**
 * one-cashbook "Bulk Import", the PracSphere way: copy rows from Excel or Google Sheets (Date, In/Out, Amount, Party, Head, Mode, Remarks,
 * Bill no.) and paste them here. Each row is checked before saving (date, amount or sum, side, head of the right side, mode); parties not
 * yet known are added, if ticked. Saved all together or not at all.
 */
export default function BulkDialog({ book, onClose }: { book: Book; onClose: () => void }) {
  const { message } = App.useApp();
  const refresh = usePcRefresh();
  const heads = useHeads().data ?? [];
  const parties = useParties(true).data ?? [];
  const [text, setText] = useState("");
  const [createParties, setCreateParties] = useState(true);
  const [serverProblems, setServerProblems] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);

  const lines: Line[] = useMemo(() => {
    const { rows, problems } = readBulk(parseTsv(text), (t) => parseDate(t));
    const byRow = Object.fromEntries(problems.map((p) => [p.row, p.message]));
    const known = new Set(parties.map((p) => p.name.toLowerCase()));
    return rows.map((r, i) => {
      const why = [byRow[i + 1]].filter(Boolean) as string[];
      const h = heads.find((x) => x.name.toLowerCase() === r.head_name.toLowerCase());
      if (r.head_name && !h) why.push(`head "${r.head_name}" not found`);
      else if (h && !KINDS_FOR[r.direction].includes(h.kind)) why.push(`${h.name} is not a cash-${r.direction} head`);
      const newParty = !!r.party_name && !known.has(r.party_name.toLowerCase());
      if (newParty && !createParties) why.push(`party "${r.party_name}" not found`);
      if (serverProblems[i + 1]) why.push(serverProblems[i + 1]);
      return { ...r, n: i + 1, problem: why.join("; "), newParty };
    });
  }, [text, heads, parties, createParties, serverProblems]);
  const bad = lines.filter((l) => l.problem).length;
  const net = lines.reduce((s, l) => s + (l.direction === "in" ? 1 : -1) * num(l.amount), 0);

  async function save() {
    setBusy(true);
    try {
      const rows = lines.map(({ n: _n, problem: _p, newParty: _np, ...r }) => r); // eslint-disable-line @typescript-eslint/no-unused-vars
      const saved = await pc.bulk(book.id, rows, createParties);
      await refresh();
      message.success(`${saved.length} entries saved (${saved[0]?.number} to ${saved[saved.length - 1]?.number})`);
      onClose();
    } catch (e) {
      const details = e instanceof ApiError ? (e.data as { details?: { row: number; message: string }[] } | undefined)?.details : undefined;
      if (details?.length) setServerProblems(Object.fromEntries(details.map((d) => [d.row, d.message])));
      message.error(errText(e));
    } finally { setBusy(false); }
  }

  const cols: DataColumn<Line>[] = [
    { title: "Date", dataIndex: "entry_date", render: (v: string) => ddmmyyyy(v) || "—" },
    { title: "In/Out", dataIndex: "direction", render: (v: string) => <span className={v === "in" ? "pc-in" : "pc-out"}>{v === "in" ? "Cash In" : "Cash Out"}</span>,
      grid: { value: (l) => (l.direction === "in" ? "Cash In" : "Cash Out") } },
    { title: "Amount", dataIndex: "amount", align: "right", render: (v: string) => (v ? money(v) : "—"), grid: { value: (l) => num(l.amount) } },
    { title: "Party", dataIndex: "party_name", render: (v: string, l) => <>{v}{l.newParty && createParties && <StatusTag tone="blue">New</StatusTag>}</>, grid: { value: (l) => l.party_name } },
    { title: "Head", dataIndex: "head_name" },
    { title: "Mode", dataIndex: "mode", render: (v: BulkRow["mode"]) => MODE_LABEL[v], grid: { value: (l) => MODE_LABEL[l.mode] } },
    { title: "Remarks", dataIndex: "remarks" },
    { title: "Bill no.", dataIndex: "bill_reference" },
    { title: "Check", dataIndex: "problem", render: (v: string) => (v ? <span className="ex-bad">{v}</span> : <StatusTag tone="green">OK</StatusTag>), grid: { value: (l) => l.problem || "OK" } },
  ];
  const template = toTsv([BULK_COLUMNS, [ddmmyyyy(new Date().toISOString().slice(0, 10)), "In", "5000", "Owner", "Imprest top-up", "Cash", "Opening cash", ""]]);

  return (
    <Modal open width={1100} title={`Bulk entry · ${book.name}`} onCancel={onClose} destroyOnHidden
      okText={lines.length ? `Save ${lines.length} entries` : "Save"} okButtonProps={{ disabled: !lines.length || bad > 0, loading: busy }} onOk={save}>
      <p className="ex-muted">Copy rows from Excel or Google Sheets with the columns <b>{BULK_COLUMNS.join(", ")}</b> and paste them below. Leave In/Out empty
        when the amount is signed (−450 is cash out); an amount may be a sum (100+200*3).</p>
      <Button size="small" icon={<CopyOutlined />} onClick={() => void navigator.clipboard?.writeText(template).then(() => message.success("Header row copied: paste it in Excel"))}>
        Copy column headings</Button>
      <Input.TextArea className="pc-paste" rows={5} value={text} placeholder="Paste rows here (Ctrl + V)" onChange={(e) => { setText(e.target.value); setServerProblems({}); }} />
      <Checkbox checked={createParties} onChange={(e) => setCreateParties(e.target.checked)}>Add parties that are not in the list yet (as "Other"; change their type later)</Checkbox>
      {!!lines.length && <>
        {bad > 0 ? <Alert type="error" showIcon className="ex-gap" title={`${bad} of ${lines.length} rows need fixing. Correct them in the sheet and paste again; nothing is saved until every row is OK.`} />
          : <Alert type="success" showIcon className="ex-gap" title={`${lines.length} rows ready · net ${net >= 0 ? "+" : "−"}${money(Math.abs(net))}`} />}
        <DataTable<Line> rowKey="n" size="small" columns={cols} dataSource={lines} pagination={false} exportable={false} scroll={{ y: 320 }} />
      </>}
    </Modal>
  );
}
