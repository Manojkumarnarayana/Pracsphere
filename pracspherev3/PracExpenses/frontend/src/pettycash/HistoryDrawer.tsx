import { Button, Drawer, Empty, Timeline } from "antd";

import { ddmmyyyy } from "../expenses/shared";
import type { Expense } from "../expenses/types";
import { useOpenExpense } from "../pages/opener";
import { useEntryHistory } from "./api";
import type { Entry, HistoryLine } from "./core";

const when = (ts: string) => `${ddmmyyyy(ts)} ${ts.slice(11, 16)}`;
const lines = (rows: HistoryLine[]) => <Timeline items={rows.map((h) => ({ children: <><b>{h.action.replace(/^[a-z_]+\./, "").replace(/_/g, " ")}</b>
  <span className="ex-muted"> · {when(h.ts)} · {h.actor}</span>{h.summary && <div>{h.summary}</div>}</> }))} />;

/** Where an entry came from and what happened to it: its own audit trail and, for a reimbursement or an expense moved here, the
 *  expense's (kept by number, so it shows even after the expense moved). The voucher number and receipt stay on the entry. */
export default function HistoryDrawer({ entry, onClose }: { entry: Entry; onClose: () => void }) {
  const q = useEntryHistory(entry.id);
  const open = useOpenExpense();
  const h = q.data;
  const src = entry.source_kind === "reimbursement" ? "Reimbursement of" : entry.source_kind === "moved_from_expense" ? "Moved from My Expenses:" : "";
  return (
    <Drawer open width={560} title={`${entry.number} · history`} onClose={onClose} loading={q.isLoading}>
      {entry.source_ref && <p>{src} <b>{entry.source_ref}</b>{" "}
        {entry.source_expense_id
          ? <Button size="small" type="link" onClick={() => { open({ id: entry.source_expense_id } as Expense); onClose(); }}>Open the expense</Button>
          : <span className="ex-muted">(the expense now lives only here; its history is below)</span>}</p>}
      {entry.receipt_name && <p className="ex-muted">Receipt kept: {entry.receipt_name}</p>}
      <h4>This entry</h4>
      {h?.entry.length ? lines(h.entry) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No changes recorded" />}
      {entry.source_ref && <><h4>Expense {entry.source_ref}</h4>
        {h?.source.length ? lines(h.source) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No history for that number" />}</>}
    </Drawer>
  );
}
