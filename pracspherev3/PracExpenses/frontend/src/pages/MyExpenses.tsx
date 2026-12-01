import { CloseOutlined, EllipsisOutlined, PlusOutlined, TableOutlined, UploadOutlined } from "@ant-design/icons";
import { Alert, App, Button, Dropdown, Space, Tag } from "antd";
import { Fragment, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { usePeriod } from "../components/Period";
import { JsonImportError, PageHeader, SectionCard, pickJson, rowsFromJson } from "../components/ui";
import { atLeast, useAuth } from "../auth";
import { useCategories, useEmployees, useExpenses, usePeople, useRefresh } from "../expenses/api";
import { importExpenses } from "../jsonImports";
import ExpenseTable from "../expenses/ExpenseTable";
import { isWaitingReimbursement, money, sum } from "../expenses/shared";
import type { Expense } from "../expenses/types";
import { useBooks } from "../pettycash/api";
import { MoveToCashDialog, canMoveExpense } from "../pettycash/MoveDialogs";
import { useOpenExpense } from "./opener";

type Tile = "" | "draft" | "submitted" | "reimburse";

/** Odoo "My Expenses": the three stage cards (To submit > Waiting approval > Waiting reimbursement) filter the list, with the filter
 *  shown above it and one click to clear; Upload receipt, New expense and Add multiple up front; Import JSON in the "More" menu. */
export default function MyExpenses() {
  const { user } = useAuth();
  const { message } = App.useApp();
  const q = useExpenses("mine");
  const cats = useCategories().data ?? [];
  const emps = useEmployees().data ?? [];
  const refreshAll = useRefresh();
  const people = usePeople().data;
  const open = useOpenExpense();
  const navigate = useNavigate();
  const [tile, setTile] = useState<Tile>("");
  const upload = useRef<HTMLInputElement>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [moving, setMoving] = useState(false);
  const cashBooks = (useBooks().data ?? []).filter((b) => b.can_record && b.active);
  const period = usePeriod("all", "small");
  const rows = useMemo(() => (q.data ?? []).filter((r) => period.has(r.expense_date)), [q.data, period.from, period.to, period.dur]); // eslint-disable-line react-hooks/exhaustive-deps
  const groups = useMemo(() => ({
    draft: rows.filter((r) => r.status === "draft"),
    submitted: rows.filter((r) => r.status === "submitted"),
    reimburse: rows.filter(isWaitingReimbursement), // the same rule as To Reimburse and Analysis
  }), [rows]);
  const shown: Expense[] = tile ? groups[tile] : rows;
  const picked = rows.filter((r) => sel.includes(r.id) && canMoveExpense(r));
  const canRecord = atLeast(user, "member");
  const tiles: [Exclude<Tile, "">, string][] = [["draft", "To submit"], ["submitted", "Waiting approval"], ["reimburse", "Waiting reimbursement"]];
  const returned = groups.draft.filter((r) => r.returned_at).length;
  async function importJson() { // RULE 8: still here, in the More menu (Sai's review: not a primary action)
    try {
      const data = await pickJson();
      if (data === null) return;
      const got = rowsFromJson(data, ["expenses", "expense"]);
      message.success(await importExpenses(got, { cats, emps, people }), 8);
    } catch (e) { message.error(e instanceof JsonImportError ? e.message : `Import stopped: ${e instanceof Error ? e.message : String(e)}`, 8); }
    finally { void refreshAll(); }
  }
  return (
    <div className="ex-stack">
      <PageHeader title="My Expenses" subtitle="Record what you spent, attach the bill and submit it for approval"
        actions={canRecord && <>
          <input ref={upload} type="file" hidden accept="image/*,application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f) open("new", f); e.target.value = ""; }} />
          <Button icon={<UploadOutlined />} onClick={() => upload.current?.click()} title="Start a new expense from a photo or PDF of the bill">Upload receipt</Button>
          <Button icon={<TableOutlined />} onClick={() => navigate("/sheet")} title="Enter many expenses like an Excel sheet">Add multiple</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => open("new")}>New expense</Button>
          <Dropdown trigger={["click"]} menu={{ items: [{ key: "json", icon: <UploadOutlined />, label: "Import JSON", onClick: () => void importJson() }] }}>
            <Button icon={<EllipsisOutlined />} aria-label="More actions" title="More" />
          </Dropdown></>} />
      {canRecord && people && !people.my_employee_id && !atLeast(user, "manager") &&
        <Alert type="info" showIcon title="Your sign-in is not linked to an employee yet, so you cannot record expenses. Ask an admin to link you under Configuration → Employees." />}
      {returned > 0 && tile !== "draft" && <Alert type="warning" showIcon title={`${returned} expense${returned === 1 ? " was" : "s were"} returned for correction: open, correct and submit again.`}
        action={<Button size="small" onClick={() => setTile("draft")}>Show</Button>} />}
      <div className="ex-tiles" role="group" aria-label="My expenses by stage">
        {tiles.map(([k, label], i) => (
          <Fragment key={k}>
            {i > 0 && <span className="ex-arrow" aria-hidden="true">›</span>}
            <button type="button" className={"ex-tile" + (tile === k ? " active" : "")} aria-pressed={tile === k} onClick={() => setTile((t) => (t === k ? "" : k))}>
              <b>{money(sum(groups[k]))}</b><span>{label}</span><small>{groups[k].length} expense{groups[k].length === 1 ? "" : "s"}</small>
            </button>
          </Fragment>))}
      </div>
      <SectionCard title={`${tile ? tiles.find((t) => t[0] === tile)![1] : "All my expenses"}${period.dur === "all" ? "" : ` · ${period.label}`}`} flush
        extra={<Space wrap size={6}>
          {tile && <Tag closable closeIcon={<CloseOutlined />} onClose={(e) => { e.preventDefault(); setTile(""); }}>Filter: {tiles.find((t) => t[0] === tile)![1]}</Tag>}
          {tile && <Button size="small" type="link" onClick={() => setTile("")}>Show all</Button>}
          {period.picker}{picked.length > 0 && <>
          <b>{picked.length} selected · {money(sum(picked))}</b>
          <Button size="small" type="primary" onClick={() => setMoving(true)} title="Entered here by mistake? They become cash outs in a petty cash book">Move to petty cash</Button>
          <Button size="small" type="link" onClick={() => setSel([])}>Clear</Button></>}
        </Space>}>
        <ExpenseTable rows={shown} loading={q.isLoading} onOpen={(e) => open(e)} exportName="My expenses"
          emptyText={tile ? "Nothing at this stage. Show all to see every expense." : "No expenses yet. Use New expense or Upload receipt."}
          selection={cashBooks.length ? { selectedRowKeys: sel, onChange: (keys) => setSel(keys as string[]),
            getCheckboxProps: (r) => ({ disabled: !canMoveExpense(r), title: canMoveExpense(r) ? undefined : "Approved: it can no longer move to petty cash" }) } : undefined} />
      </SectionCard>
      {moving && <MoveToCashDialog expenses={picked} onClose={() => setMoving(false)} onDone={() => setSel([])} />}
    </div>
  );
}
