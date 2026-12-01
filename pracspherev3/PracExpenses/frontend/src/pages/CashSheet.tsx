import { DownloadOutlined, FolderOpenOutlined, QuestionCircleOutlined, UploadOutlined } from "@ant-design/icons";
import { Alert, App, Button, Popover, Select, Space } from "antd";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { ApiError } from "../api/client";
import { GRID_SHORTCUTS, nextKey, useSheetGrid, type SheetChange, type SheetCol, type SheetRow } from "../components/SheetGrid";
import { JsonImportError, PageHeader, SectionCard, StatCard, StatGrid, downloadJson, pickJson, rowsFromJson } from "../components/ui";
import { useCategories, useGstOn } from "../expenses/api";
import { GST_RATES, ddmmyyyy, includedTax, money, num, todayIso } from "../expenses/shared";
import { gstOptions, matchOption, parseAmount, parseDate, todayDmy, type Opt } from "../expenses/sheetCore";
import { cashCellsFromJson } from "../jsonImports";
import { pc, useBooks, useEntries, useHeads, useParties, usePcRefresh } from "../pettycash/api";
import { ENTRY_FLAG_LABEL, KINDS_FOR, MODE_LABEL, RECORDED, projectRecorded, type Direction, type Entry, type EntryInput, type Head, type Mode } from "../pettycash/core";

/* Cash Sheet: a book's entries typed like an Excel sheet, on the grid the Expense Sheet uses (Sai, 17-11-2026). Ctrl+S saves
   every changed row (new rows are added, saved rows updated); a party not yet known is added as "Other". */

type Key = "date" | "side" | "amount" | "party" | "head" | "gst" | "mode" | "remarks" | "bill" | "receipt";
/** `saved`: what the server holds for a saved row (the projection adds only the change). */
type Row = SheetRow<Key> & { number: string; flags: string[]; time: string | null; can_edit: boolean; status?: string; saved?: { direction: Direction; amount: number } | null };

const KEYS: Key[] = ["date", "side", "amount", "party", "head", "gst", "mode", "remarks", "bill", "receipt"];
const CONTENT: Key[] = ["amount", "party", "head", "remarks", "bill", "receipt"]; // a row with none of these is blank
const IN = "Cash In", OUT = "Cash Out";
const SIDE_OPTS: Opt[] = [{ label: IN, keys: ["in", "+", "cr", "receipt"] }, { label: OUT, keys: ["out", "-", "dr", "paid", "payment"] }];
const MODE_OPTS: Opt[] = (Object.entries(MODE_LABEL) as [Mode, string][]).map(([k, label]) => ({ label, keys: [k, k.replace("_", " ")] }));
const GST_OPTS = gstOptions(GST_RATES);

export const CASH_SHORTCUTS: [string, string][] = [["Ctrl + S", "Save every changed row"], ...GRID_SHORTCUTS];

const errText = (e: unknown) => (e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e));
const gstLabel = (rate: string | number) => `${num(rate)}%`;
const isBlank = (r: Row) => !r.receipt_id && CONTENT.every((k) => !r[k].trim());
const locked = (r: Row) => !!r.id && !r.can_edit;
const dirOf = (r: Row): Direction => (matchOption(r.side, SIDE_OPTS)?.label === IN ? "in" : "out");
const blank = (): Row => ({ key: nextKey(), id: null, number: "", flags: [], time: null, can_edit: true, receipt_id: null, dirty: false, error: "",
  ...(Object.fromEntries(KEYS.map((k) => [k, ""])) as Record<Key, string>) });
const fromEntry = (e: Entry): Row => ({ ...blank(), id: e.id, number: e.number, flags: e.flags ?? [], time: e.entry_time, can_edit: e.can_edit, status: e.status,
  saved: { direction: e.direction, amount: num(e.amount) },
  receipt_id: e.receipt_id, date: ddmmyyyy(e.entry_date), side: e.direction === "in" ? IN : OUT, amount: String(num(e.amount)), party: e.party_name,
  head: e.head_name, gst: gstLabel(e.tax_rate ?? 0), mode: MODE_LABEL[e.mode], remarks: e.remarks, bill: e.bill_reference, receipt: e.receipt_name });

export default function CashSheet() {
  const { message, modal } = App.useApp();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const books = useBooks().data;
  const heads = useHeads().data;
  const parties = useParties(true).data;
  const cats = useCategories().data;
  const gstOn = useGstOn(); // a firm not registered under GST splits none out (Settings)
  const refresh = usePcRefresh();
  const [busy, setBusy] = useState(false);

  const recordable = useMemo(() => (books ?? []).filter((b) => b.active && b.can_record), [books]);
  const book = recordable.find((b) => b.id === params.get("book")) ?? recordable[0];
  const entries = useEntries(book?.id ?? "");

  const liveHeads = useMemo(() => (heads ?? []).filter((h) => h.active), [heads]);
  const headOpts = useMemo<Opt[]>(() => liveHeads.map((h) => ({ label: h.name, keys: [] })), [liveHeads]);
  const partyOpts = useMemo<Opt[]>(() => (parties ?? []).filter((p) => p.active).map((p) => ({ label: p.name, keys: [] })), [parties]);
  const headOf = (text: string): Head | undefined => liveHeads.find((h) => h.name.toLowerCase() === (matchOption(text, headOpts)?.label ?? text).trim().toLowerCase());
  /** The GST a head carries: its category's rate for an expense head, else 0. */
  const headRate = (h?: Head) => num((cats ?? []).find((c) => c.id === h?.expense_category_id)?.default_tax_rate);
  const rateOf = (r: Row) => { if (!gstOn) return 0; const o = matchOption(r.gst, GST_OPTS); return o ? num(o.label.replace("%", "")) : headRate(headOf(r.head)); };
  const amountOf = (r: Row) => { const a = parseAmount(r.amount); return Number.isNaN(a) ? 0 : a; };
  /** Mode is required: a cash box starts each row at Cash; a staff float (or a book whose type is not set) asks for it. */
  const defaultMode = book?.kind === "cash" ? MODE_LABEL.cash : "";
  /** What a row still lacks before it can be saved: party, head, mode (shown in Status and marked in the cell, before saving). */
  const missing = (r: Row): string[] => (isBlank(r) || locked(r) ? [] : [!r.party.trim() && "party", !r.head.trim() && "head", !r.mode.trim() && "mode"].filter(Boolean) as string[]);

  // The rows in the projection (new rows, and saved rows whose amount or side changed), worked out on each render from the grid's rows.
  const [projection, setProjection] = useState<{ balance: number; used: number[] }>({ balance: 0, used: [] });

  const cols = useMemo<SheetCol<Key>[]>(() => [
    { key: "date", label: "Date", width: 104, kind: "date", hint: "DD-MM-YYYY · Ctrl+; for today" },
    { key: "side", label: "In / Out", width: 92, kind: "list", opts: SIDE_OPTS, hint: "in or out (+ / -)" },
    { key: "amount", label: "Amount", width: 112, kind: "money", right: true, hint: "A number or a sum: 300 + 150*2" },
    { key: "party", label: "Party", width: 160, kind: "list", opts: partyOpts, free: true, hint: "A name not in the list is added as a party on save" },
    { key: "head", label: "Head", width: 170, kind: "list", opts: headOpts },
    ...(gstOn ? [{ key: "gst", label: "GST", width: 64, kind: "list", opts: GST_OPTS, right: true, hint: "Included in the amount; follows the head's category" } as SheetCol<Key>] : []),
    { key: "mode", label: "Mode", width: 112, kind: "list", opts: MODE_OPTS },
    { key: "remarks", label: "Remarks", width: 200, kind: "text" },
    { key: "bill", label: "Bill no.", width: 90, kind: "text" },
    { key: "receipt", label: "Receipt", width: 130, kind: "file" },
  ], [partyOpts, headOpts, gstOn]);

  const sheet = useSheetGrid<Key, Row>({
    cols, blank, isBlank, locked, ariaLabel: "Cash sheet",
    onCell: (r, old, k) => {
      if (k === "head") { // GST follows the head unless someone changed it
        const was = headOf(old.head), now = headOf(r.head);
        if (now && (!old.gst || (was && old.gst === gstLabel(headRate(was))))) r.gst = gstLabel(headRate(now));
        if (now && !r.side) r.side = KINDS_FOR.in.includes(now.kind) ? IN : OUT;
      }
      if (!isBlank(r)) { r.date ||= todayDmy(); r.side ||= OUT; r.mode ||= defaultMode; }
      return r;
    },
    display: (r, col) => {
      if (col.key === "amount" && r.amount && !Number.isNaN(parseAmount(r.amount))) return <span className={dirOf(r) === "in" ? "pc-in" : "pc-out"}>{money(amountOf(r))}</span>;
      if (col.key === "side" && r.side) return <span className={dirOf(r) === "in" ? "pc-in" : "pc-out"}>{r.side}</span>;
      return r[col.key];
    },
    missing: (r, col) => missing(r).includes(col.key), // party, head and mode are required: an empty one is shaded before saving
    invalid: (r, col) => {
      if (col.key !== "head" || !r.head.trim()) return false;
      const h = headOf(r.head);
      return !h || !KINDS_FOR[dirOf(r)].includes(h.kind);
    },
    status: (r) => {
      if (r.error) return <span className="ex-bad" title={r.error}>{r.error}</span>;
      if (r.id) return <Space size={4}><span className="ex-muted">{r.number}</span>
        {r.status === "pending" && <span className="ex-muted" title="Waiting approval by a manager">⏳</span>}
        {r.status === "refused" && <span className="ex-bad" title="Refused: correct it and save">Refused</span>}
        {r.flags.length > 0 && <span className="ex-bad" title={r.flags.map((f) => ENTRY_FLAG_LABEL[f] ?? f).join(", ")}>⚠</span>}
        {r.dirty && <span className="ex-sheet-dot" title="Changed, not saved">●</span>}
        {projection.used.includes(r.key) && <span className="ex-muted" title={`Counted in "${RECORDED} after saving" (the change from what is saved)`}>Σ</span>}</Space>;
      const lack = missing(r);
      if (lack.length) return <span className="ex-bad" title="Required before saving">⚠ Enter the {lack.join(", ")}</span>;
      if (r.dirty && !isBlank(r)) return <span className="ex-muted">Not saved{projection.used.includes(r.key) ? " · Σ in projection" : ""}</span>;
      return null;
    },
    serverKeys: ["number", "flags", "time", "can_edit", "status", "saved"],
    save: () => void save(),
    savedName: (r) => r.number,
    removeSaved: async (r) => { await pc.deleteEntry(r.id!, "Removed in the Cash Sheet"); void refresh(); },
    sumKey: "amount", sumOf: amountOf,
    footer: (filled) => {
      const inn = filled.filter((r) => dirOf(r) === "in").reduce((s, r) => s + amountOf(r), 0);
      const out = filled.filter((r) => dirOf(r) === "out").reduce((s, r) => s + amountOf(r), 0);
      return {
        date: <b>{filled.length} entr{filled.length === 1 ? "y" : "ies"}</b>,
        side: <span className="ex-muted">Net</span>,
        amount: <b className={inn - out >= 0 ? "pc-in" : "pc-out"}>{inn - out >= 0 ? "+" : "−"}{money(Math.abs(inn - out))}</b>,
        gst: <span className="ex-muted" title="GST included in the cash outs">{money(filled.filter((r) => dirOf(r) === "out").reduce((s, r) => s + includedTax(amountOf(r), rateOf(r)), 0))}</span>,
      };
    },
    hint: <><kbd>Ctrl</kbd>+<kbd>S</kbd> save · <kbd>Ctrl</kbd>+<kbd>D</kbd> fill down · <kbd>Ctrl</kbd>+<kbd>Z</kbd> undo · <kbd>Ctrl</kbd>+<kbd>-</kbd> delete row</>,
  });
  const { rowsRef, setRows, patchRow, apply, commit, focus, go, normalise, firstFree, filled } = sheet;
  const unsaved = filled.filter((r) => !locked(r) && (r.dirty || !r.id)).length;
  const lacking = filled.filter((r) => missing(r).length > 0);

  const projected = projectRecorded(num(book?.recorded_balance ?? book?.balance), filled.filter((r) => !locked(r)).map((r) => ({ key: r.key, id: r.id, direction: dirOf(r),
    amount: amountOf(r), dirty: r.dirty || !r.id, saved: r.saved })));
  useEffect(() => { if (projected.balance !== projection.balance || projected.used.join() !== projection.used.join()) setProjection(projected); }); // eslint-disable-line react-hooks/exhaustive-deps

  /* A new book starts a new sheet (asking first when rows are not saved). */
  useEffect(() => { setRows([]); }, [book?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  function pickBook(id: string) {
    const go2 = () => setParams({ book: id }, { replace: true });
    if (!unsaved) { go2(); return; }
    modal.confirm({ title: `${unsaved} row${unsaved > 1 ? "s are" : " is"} not saved`, content: "Another book starts a new sheet; unsaved rows are lost.", okText: "Switch book", onOk: go2 });
  }

  /** This month's entries open in the sheet (below the rows already there), to correct them together. */
  function openMonth() {
    const month = todayIso().slice(0, 7);
    const have = new Set(rowsRef.current.map((r) => r.id).filter(Boolean));
    const got = (entries.data ?? []).filter((e) => !e.deleted_at && e.entry_date.startsWith(month) && !have.has(e.id))
      .sort((a, b) => a.entry_date.localeCompare(b.entry_date) || a.number.localeCompare(b.number));
    if (!got.length) { message.info("No more entries this month"); return; }
    setRows([...rowsRef.current.filter((r) => !isBlank(r) || r.id), ...got.map(fromEntry)]);
    message.success(`Opened ${got.length} entr${got.length === 1 ? "y" : "ies"} of this month`);
    focus();
  }

  /* ---------------------------------------------------------------- save */
  function toInput(r: Row, partyId: string): { input?: EntryInput; error?: string } {
    const iso = r.date.trim() ? parseDate(r.date) : todayIso();
    if (!iso) return { error: `Date "${r.date}" not understood (DD-MM-YYYY)` };
    const a = parseAmount(r.amount);
    if (!(a > 0)) return { error: r.amount.trim() ? `Amount "${r.amount}" not understood` : "Enter the amount" };
    const dir = dirOf(r);
    if (r.side.trim() && !matchOption(r.side, SIDE_OPTS)) return { error: `In/Out "${r.side}" not understood` };
    if (!r.head.trim()) return { error: "Pick the head" };
    const h = headOf(r.head);
    if (!h) return { error: `No head "${r.head}"` };
    if (!KINDS_FOR[dir].includes(h.kind)) return { error: `${h.name} is not a cash-${dir} head` };
    const gstOpt = r.gst.trim() ? matchOption(r.gst, GST_OPTS) : null;
    if (r.gst.trim() && !gstOpt) return { error: `GST "${r.gst}" not understood` };
    const mode = r.mode.trim() ? matchOption(r.mode, MODE_OPTS) : null;
    if (!r.mode.trim()) return { error: "Enter the mode (cash, UPI, card…)" };
    if (!mode) return { error: `Mode "${r.mode}" not understood` };
    const modeKey = (Object.entries(MODE_LABEL) as [Mode, string][]).find(([, l]) => l === mode?.label)?.[0] ?? "cash";
    return { input: { direction: dir, entry_date: iso, entry_time: r.time, amount: a.toFixed(2), party_id: partyId, head_id: h.id, mode: modeKey,
      remarks: r.remarks.trim(), bill_reference: r.bill.trim(), receipt_id: r.receipt_id, tax_rate: gstOpt ? gstOpt.label.replace("%", "") : null } };
  }

  async function save() {
    if (busy || !book) return;
    commit();
    const todo = rowsRef.current.filter((r) => !locked(r) && !isBlank(r) && (r.dirty || !r.id));
    if (!todo.length) { message.info("Nothing new to save"); focus(); return; }
    const lack = todo.filter((r) => missing(r).length);
    if (lack.length) { // flagged before anything is saved: every row keeps what was typed
      lack.forEach((r) => patchRow(r.key, (x) => ({ ...x, error: `Enter the ${missing(x).join(", ")}` })));
      message.warning(`${lack.length} row${lack.length > 1 ? "s lack" : " lacks"} a party, head or mode (⚠ in Status). Nothing was saved; fill them in and save again.`, 6);
      focus();
      return;
    }
    setBusy(true);
    const known = new Map((parties ?? []).map((p) => [p.name.toLowerCase(), p.id]));
    let bad = 0, added = 0;
    try {
      for (const r of todo) { // one at a time, so the numbers follow the rows
        const name = r.party.trim();
        if (!name) { bad++; patchRow(r.key, (x) => ({ ...x, error: "Enter the party" })); continue; }
        try {
          let partyId = known.get(name.toLowerCase());
          const { error } = toInput(r, partyId ?? "");
          if (error) { bad++; patchRow(r.key, (x) => ({ ...x, error })); continue; }
          if (!partyId) { partyId = (await pc.createParty({ name, kind: "other" })).id; known.set(name.toLowerCase(), partyId); added++; }
          const input = toInput(r, partyId).input!;
          const saved = r.id ? await pc.updateEntry(r.id, input) : await pc.createEntry(book.id, input);
          patchRow(r.key, (x) => ({ ...x, id: saved.id, number: saved.number, flags: saved.flags ?? [], time: saved.entry_time, can_edit: saved.can_edit, status: saved.status,
            saved: { direction: saved.direction, amount: num(saved.amount) },
            gst: x.gst || gstLabel(saved.tax_rate), error: "", dirty: KEYS.some((k) => x[k] !== r[k]) }));
        } catch (e) { bad++; patchRow(r.key, (x) => ({ ...x, error: errText(e) })); }
      }
      await refresh();
      const ok = todo.length - bad;
      if (ok) message.success(`Saved ${ok} entr${ok === 1 ? "y" : "ies"}${added ? `; added ${added} new part${added === 1 ? "y" : "ies"} (as "Other")` : ""}`);
      if (bad) message.warning(`${bad} row${bad > 1 ? "s need" : " needs"} attention (see Status)`);
    } finally { setBusy(false); focus(); }
  }

  /* ---------------------------------------------------------------- JSON (RULE 8) */
  function exportJson() {
    const rows = rowsRef.current.filter((r) => !isBlank(r)).map((r) => ({
      ...Object.fromEntries(cols.filter((c) => c.kind !== "file").map((c) => [c.key, r[c.key]])), ...(r.number ? { number: r.number } : {}) }));
    downloadJson(`Cash sheet ${book?.name ?? ""} ${todayIso()}`, "cash-sheet", rows);
  }
  /** Rows from a JSON file (this sheet's own export, or a cash book's exported entries) go below the filled rows, to check and Ctrl+S. */
  async function importJson() {
    try {
      const data = await pickJson();
      if (data === null) return;
      const got = rowsFromJson(data, ["cash-sheet", "cash-entries", "cash-entry"]);
      const start = firstFree();
      const out: SheetChange<Key>[] = [];
      got.forEach((g, i) => {
        const cells = cashCellsFromJson(g, MODE_LABEL);
        for (const col of cols) if (col.kind !== "file" && cells[col.key]) out.push({ r: start + i, k: col.key, v: normalise(col, cells[col.key]) });
      });
      apply(out);
      go({ r: start, c: 0 });
      message.success(`Added ${got.length} row${got.length === 1 ? "" : "s"} to the sheet. Check them, then Ctrl+S to save.`);
    } catch (e) { message.error(e instanceof JsonImportError ? e.message : errText(e)); }
    finally { focus(); }
  }

  const inn = filled.filter((r) => dirOf(r) === "in").reduce((s, r) => s + amountOf(r), 0);
  const outs = filled.filter((r) => dirOf(r) === "out").reduce((s, r) => s + amountOf(r), 0);

  return (
    <div className="ex-stack">
      <PageHeader title="Cash Sheet" subtitle="Enter a cash book's entries like an Excel sheet: type, Tab, Enter, paste from Excel. Ctrl+S saves."
        actions={<>
          <Select className="pc-book-pick" value={book?.id} onChange={pickBook} placeholder="Cash book" style={{ minWidth: 200 }}
            options={recordable.map((b) => ({ value: b.id, label: `${b.name} · ${money(b.balance)}` }))} />
          <Popover placement="bottomRight" title="Keyboard" content={<dl className="ex-keys">{CASH_SHORTCUTS.map(([a, b]) => <div key={a}><dt><kbd>{a}</kbd></dt><dd>{b}</dd></div>)}</dl>}>
            <Button icon={<QuestionCircleOutlined />}>Shortcuts</Button>
          </Popover>
          <Button icon={<FolderOpenOutlined />} onClick={openMonth} disabled={!book || !entries.data} title="Open this month's entries in the sheet to correct them">This month</Button>
          <Button icon={<DownloadOutlined />} onClick={exportJson} disabled={!filled.length} title="Download the filled rows as a JSON file">JSON</Button>
          <Button icon={<UploadOutlined />} onClick={() => void importJson()} disabled={!book} title="Add rows from a JSON file (this sheet's export, or a cash book's entries)">Import JSON</Button>
          <Button type="primary" loading={busy} disabled={!book} onClick={() => void save()} title="Ctrl + S">Save{unsaved ? ` (${unsaved})` : ""}</Button></>} />
      {books && !recordable.length && <Alert type="info" showIcon title="No cash book you can record in. Open Cash Books to add one or ask its custodian for access."
        action={<Button size="small" onClick={() => navigate("/petty-cash")}>Cash Books</Button>} />}
      {heads && !liveHeads.length && <Alert type="info" showIcon title="No heads yet: add them under Configuration → Cash Heads." />}
      <Alert className="ex-sheet-mobile" type="info" showIcon title="On a phone, use Cash In / Cash Out in the cash book; this sheet is made for a keyboard." />
      {book && <StatGrid>
        <StatCard label={`${book.name}: ${RECORDED}`} value={money(book.recorded_balance)} hint={book.balance_label} />
        <StatCard label="In this sheet: cash in" value={money(inn)} />
        <StatCard label="Cash out" value={money(outs)} />
        <StatCard label={`${RECORDED} after saving`} value={money(projected.balance)} tone={projected.balance < 0 ? "red" : "blue"}
          hint={projected.used.length ? `uses ${projected.used.length} row${projected.used.length === 1 ? "" : "s"} marked Σ (new, or changed from what is saved)` : "no unsaved changes"} />
      </StatGrid>}
      {lacking.length > 0 && <Alert type="warning" showIcon title={`${lacking.length} row${lacking.length === 1 ? " lacks" : "s lack"} a party, head or payment mode: fill ${lacking.length === 1 ? "it" : "them"} in before saving (⚠ in Status).`} />}
      {book && book.kind !== "cash" && <div className="ex-hint">{book.kind === "float" ? "A staff float" : "A book whose type is not set"}: type the mode on each row (cash, UPI, card…).</div>}
      <SectionCard flush>{sheet.grid}</SectionCard>
    </div>
  );
}

