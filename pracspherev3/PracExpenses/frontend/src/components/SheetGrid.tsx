/* The Excel-style entry grid shared by the Expense Sheet and the Cash Sheet (Sai, 16/17-11-2026). The grid owns cells,
   selection, editing, keys, clipboard, undo and receipts; each sheet gives its columns and what its rows mean (defaults,
   checks, totals, save). Excel keys: arrows, Tab, Enter, F2, Esc, Delete, Ctrl+C / X / V (to and from Excel), Ctrl+D / R,
   Ctrl+;, Ctrl+Z / Y, Ctrl+Shift++ / Ctrl+-, Shift+arrows, Ctrl+A; Ctrl+S and Ctrl+Enter call the sheet's save and submit. */
import { PaperClipOutlined } from "@ant-design/icons";
import { App, Modal } from "antd";
import { useEffect, useRef, useState, type ClipboardEvent, type KeyboardEvent, type ReactNode } from "react";

import { ApiError } from "../api/client";
import { openReceipt, uploadReceipt } from "../expenses/api";
import { money } from "../expenses/shared";
import { filterOptions, matchOption, normDate, parseAmount, parseDate, parseTsv, todayDmy, toTsv, type Opt } from "../expenses/sheetCore";

export type SheetKind = "date" | "text" | "money" | "list" | "file";
export interface SheetCol<K extends string> { key: K; label: string; width: number; kind: SheetKind; opts?: Opt[]; right?: boolean; hint?: string;
  /** Show each pick-list option's code beside it (category codes). */
  codes?: boolean;
  /** A pick list that also takes new names (a new party is added on save): suggestions only, never forced. */
  free?: boolean }
export type SheetRow<K extends string> = Record<K, string> & { key: number; id: string | null; receipt_id: string | null; dirty: boolean; error: string };
export interface SheetChange<K extends string> { r: number; k: K; v: string; receipt_id?: string | null }

export interface SheetModel<K extends string, R extends SheetRow<K>> {
  cols: SheetCol<K>[];
  /** A new empty row (give it `key: nextKey()`). */
  blank: () => R;
  /** Rows without content; the grid keeps a few blank rows at the end. */
  isBlank: (r: R) => boolean;
  /** Rows that can no longer change (submitted...). */
  locked?: (r: R) => boolean;
  canEdit?: (r: R, k: K) => boolean;
  /** The row after one cell changed: fill defaults, follow-on values (GST from the category...). */
  onCell?: (next: R, old: R, k: K) => R;
  /** Text copied for a cell (default: the cell). */
  cellText?: (r: R, k: K) => string;
  /** What a cell shows (default: the text; amounts as rupees). */
  display?: (r: R, col: SheetCol<K>) => ReactNode;
  dim?: (r: R, col: SheetCol<K>) => boolean;
  /** Extra checks beyond the kind's own (date, amount, pick list). */
  invalid?: (r: R, col: SheetCol<K>) => boolean;
  /** An empty cell the row needs before it can be saved: shaded, so it shows before saving (Cash Sheet: party, head, mode). */
  missing?: (r: R, col: SheetCol<K>) => boolean;
  status: (r: R) => ReactNode;
  /** Server fields kept when undo brings a row back (so a saved row is updated, never created twice). */
  serverKeys?: (keyof R)[];
  save?: () => void;
  submit?: () => void;
  /** Saved rows the person deletes with Ctrl+-: how each is named in the confirm, and how it is deleted. */
  savedName?: (r: R) => string;
  removeSaved?: (r: R) => Promise<void>;
  /** Column whose selected cells are summed in the bar (amounts). */
  sumKey?: K;
  sumOf?: (r: R) => number;
  footer?: (filled: R[]) => Partial<Record<K, ReactNode>>;
  ariaLabel: string;
  hint?: ReactNode;
}

const errText = (e: unknown) => (e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e));
const isMod = (e: { ctrlKey: boolean; metaKey: boolean }) => e.ctrlKey || e.metaKey;
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const MIN_ROWS = 12, TAIL = 3;
interface Pos { r: number; c: number }
interface Edit extends Pos { text: string; caret: boolean; hi: number; nav?: boolean }

let seq = 0;
export const nextKey = () => ++seq;

export function useSheetGrid<K extends string, R extends SheetRow<K>>(m: SheetModel<K, R>) {
  const { message } = App.useApp();
  const cols = m.cols;
  const locked = (r: R) => !!m.locked?.(r);
  const canEdit = (r: R, k: K) => !locked(r) && (m.canEdit ? m.canEdit(r, k) : true);
  const withTail = (rows: R[]): R[] => {
    let tail = 0;
    for (let i = rows.length - 1; i >= 0 && m.isBlank(rows[i]) && !rows[i].id; i--) tail++;
    const out = rows.slice();
    while (tail < TAIL || out.length < MIN_ROWS) { out.push(m.blank()); tail++; }
    return out;
  };

  const [rows, setRowsState] = useState<R[]>(() => withTail([]));
  const rowsRef = useRef(rows);
  const setRows = (next: R[]) => { const t = withTail(next); rowsRef.current = t; setRowsState(t); };
  const patchRow = (key: number, fn: (r: R) => R) => setRows(rowsRef.current.map((r) => (r.key === key ? fn(r) : r)));
  const past = useRef<R[][]>([]), future = useRef<R[][]>([]);
  const [sel, setSel] = useState<Pos>({ r: 0, c: 0 });
  const [anchor, setAnchor] = useState<Pos>({ r: 0, c: 0 });
  const [edit, setEdit] = useState<Edit | null>(null);
  const editRef = useRef<Edit | null>(null);
  editRef.current = edit;
  const gridRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const fileFor = useRef(0);
  const dragging = useRef(false);
  const focus = () => gridRef.current?.focus();

  /* Unsaved rows: the browser asks before leaving. */
  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => { if (rowsRef.current.some((r) => r.dirty && !m.isBlank(r))) { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { focus(); }, []);
  useEffect(() => { gridRef.current?.querySelector(`[data-cell="${sel.r}-${sel.c}"]`)?.scrollIntoView({ block: "nearest", inline: "nearest" }); }, [sel]);
  useEffect(() => { const up = () => { dragging.current = false; }; window.addEventListener("mouseup", up); return () => window.removeEventListener("mouseup", up); }, []);

  const range = { r1: Math.min(sel.r, anchor.r), r2: Math.max(sel.r, anchor.r), c1: Math.min(sel.c, anchor.c), c2: Math.max(sel.c, anchor.c) };
  const inRange = (r: number, c: number) => r >= range.r1 && r <= range.r2 && c >= range.c1 && c <= range.c2;

  /* ---------------------------------------------------------------- changing cells (every change can be undone) */
  function snapshot() { past.current.push(rowsRef.current); if (past.current.length > 100) past.current.shift(); future.current = []; }
  function normalise(col: SheetCol<K>, text: string): string {
    const t = text.trim();
    if (!t) return "";
    if (col.kind === "date") return normDate(t);
    if (col.kind === "list" && col.free) return (col.opts ?? []).find((o) => o.label.toLowerCase() === t.toLowerCase())?.label ?? t;
    if (col.kind === "list") return matchOption(t, col.opts ?? [])?.label ?? t;
    return col.kind === "money" ? t.replace(/^₹\s*/, "") : text;
  }
  function apply(changes: SheetChange<K>[], undoable = true) {
    if (!changes.length) return;
    if (undoable) snapshot();
    const next = rowsRef.current.slice();
    for (const ch of changes) {
      while (ch.r >= next.length) next.push(m.blank());
      const old = next[ch.r];
      if (locked(old)) continue;
      let r = { ...old, [ch.k]: ch.v, dirty: true, error: "" } as R;
      if (cols.find((c) => c.key === ch.k)?.kind === "file") r.receipt_id = ch.v ? (ch.receipt_id ?? old.receipt_id) : null;
      if (m.onCell) r = m.onCell(r, old, ch.k);
      next[ch.r] = r;
    }
    setRows(next);
  }
  function restore(to: R[]) {
    const now = new Map(rowsRef.current.map((r) => [r.key, r]));
    const keep = ["id", "error", ...(m.serverKeys ?? [])] as (keyof R)[];
    setRows(to.map((r) => {
      const cur = now.get(r.key);
      if (!cur) return r;
      const changed = cols.some((c) => cur[c.key] !== r[c.key]);
      const out = { ...r, dirty: changed ? true : cur.dirty } as R;
      for (const k of keep) out[k] = cur[k];
      return out;
    }));
  }
  const undo = () => { const p = past.current.pop(); if (p) { future.current.push(rowsRef.current); restore(p); } };
  const redo = () => { const f = future.current.pop(); if (f) { past.current.push(rowsRef.current); restore(f); } };

  /* ---------------------------------------------------------------- editing a cell */
  function startEdit(p: Pos, text?: string) {
    const row = rowsRef.current[p.r], col = cols[p.c];
    if (!row || !canEdit(row, col.key)) return;
    if (col.kind === "file") { fileFor.current = p.r; fileRef.current?.click(); return; }
    setEdit({ ...p, text: text ?? row[col.key], caret: text === undefined, hi: 0 });
  }
  function commit(e = editRef.current, pick?: string) {
    if (!e) return;
    editRef.current = null;
    setEdit(null);
    const col = cols[e.c];
    let v = pick ?? e.text;
    if (pick === undefined && col.kind === "list" && e.text.trim() && (!col.free || e.nav)) v = filterOptions(e.text, col.opts ?? [])[e.hi]?.label ?? e.text;
    v = normalise(col, v);
    if (v !== (rowsRef.current[e.r]?.[col.key] ?? "")) apply([{ r: e.r, k: col.key, v }]);
  }
  const cancel = () => { editRef.current = null; setEdit(null); focus(); };

  /* ---------------------------------------------------------------- moving */
  function go(p: Pos, extend = false) {
    const r = clamp(p.r, 0, rowsRef.current.length - 1), c = clamp(p.c, 0, cols.length - 1);
    if (r === rowsRef.current.length - 1) setRows([...rowsRef.current, m.blank()]);
    setSel({ r, c });
    if (!extend) setAnchor({ r, c });
  }
  function tab(back: boolean) {
    let { r, c } = sel;
    c += back ? -1 : 1;
    if (c >= cols.length) { c = 0; r++; } else if (c < 0) { c = cols.length - 1; r = Math.max(0, r - 1); }
    go({ r, c });
  }
  const lastFilled = () => { for (let i = rowsRef.current.length - 1; i >= 0; i--) if (!m.isBlank(rowsRef.current[i])) return i; return 0; };
  const firstFree = () => (rowsRef.current.some((r) => !m.isBlank(r)) ? lastFilled() + 1 : 0);

  /* ---------------------------------------------------------------- range actions */
  function cellsIn(fn: (r: number, col: SheetCol<K>) => SheetChange<K> | null): SheetChange<K>[] {
    const out: SheetChange<K>[] = [];
    for (let r = range.r1; r <= range.r2; r++) for (let c = range.c1; c <= range.c2; c++) {
      const row = rowsRef.current[r];
      if (row && canEdit(row, cols[c].key)) { const ch = fn(r, cols[c]); if (ch) out.push(ch); }
    }
    return out;
  }
  const clearRange = () => apply(cellsIn((r, col) => (rowsRef.current[r][col.key] ? { r, k: col.key, v: "" } : null)));
  function fill(down: boolean) {
    const rs = rowsRef.current, out: SheetChange<K>[] = [];
    for (let r = range.r1; r <= range.r2; r++) for (let c = range.c1; c <= range.c2; c++) {
      const col = cols[c];
      const src = down ? (range.r1 === range.r2 ? r - 1 : range.r1) : r;
      const srcC = down ? c : (range.c1 === range.c2 ? c - 1 : range.c1);
      if ((down && src === r) || (!down && srcC === c) || src < 0 || srcC < 0 || col.kind === "file" || cols[srcC].kind === "file") continue;
      if (!down && cols[srcC].kind !== col.kind) continue;
      if (rs[r] && canEdit(rs[r], col.key)) out.push({ r, k: col.key, v: normalise(col, rs[src][cols[srcC].key]) });
    }
    apply(out);
  }
  const cellText = (r: R, k: K) => (m.cellText ? m.cellText(r, k) : r[k]);
  function selectionTsv() {
    const out: string[][] = [];
    for (let r = range.r1; r <= range.r2; r++) out.push(cols.slice(range.c1, range.c2 + 1).map((c) => cellText(rowsRef.current[r], c.key)));
    return toTsv(out);
  }
  function insertRows() {
    snapshot();
    const n = range.r2 - range.r1 + 1, next = rowsRef.current.slice();
    next.splice(range.r1, 0, ...Array.from({ length: n }, m.blank));
    setRows(next);
  }
  function deleteRows() {
    const doomed = rowsRef.current.slice(range.r1, range.r2 + 1);
    const saved = doomed.filter((r) => r.id && !locked(r));
    const drop = async () => {
      snapshot();
      if (saved.length && m.removeSaved) {
        past.current = []; future.current = []; // a deleted saved row cannot be brought back here
        for (const r of saved) { try { await m.removeSaved(r); } catch (e) { message.error(`${m.savedName?.(r) ?? ""}: ${errText(e)}`); return; } }
      }
      const keys = new Set(doomed.map((r) => r.key));
      setRows(rowsRef.current.filter((r) => !keys.has(r.key)));
      go({ r: range.r1, c: sel.c });
      focus();
    };
    if (!saved.length) { void drop(); return; }
    if (!m.removeSaved) { message.info("Saved rows are deleted from their own page"); return; }
    Modal.confirm({ title: `Delete ${saved.length} saved row${saved.length > 1 ? "s" : ""}?`, content: saved.map((r) => m.savedName?.(r) ?? "").join(", ") + ". This cannot be undone here.",
      okText: "Delete", okButtonProps: { danger: true }, autoFocusButton: "cancel", onOk: drop, afterClose: focus });
  }

  /* ---------------------------------------------------------------- receipts */
  const fileKey = cols.find((c) => c.kind === "file")?.key;
  async function attach(r: number, f: File) {
    if (!fileKey) return;
    try {
      const rec = await uploadReceipt(f);
      apply([{ r, k: fileKey, v: rec.filename, receipt_id: rec.id }]);
      if (rec.used_on.length) message.warning(`${rec.filename} is already on ${rec.used_on.join(", ")}`);
    } catch (e) { message.error(errText(e)); }
  }

  /* ---------------------------------------------------------------- keyboard */
  function onGridKey(e: KeyboardEvent) {
    if (editRef.current) return; // the cell editor handles its own keys
    const k = e.key, mod = isMod(e);
    const handled = () => { e.preventDefault(); e.stopPropagation(); };
    if (mod && (k === "s" || k === "S")) { handled(); m.save?.(); return; }
    if (mod && k === "Enter") { handled(); m.submit?.(); return; }
    if (mod && (k === "z" || k === "Z")) { handled(); if (e.shiftKey) redo(); else undo(); return; }
    if (mod && (k === "y" || k === "Y")) { handled(); redo(); return; }
    if (mod && (k === "d" || k === "D")) { handled(); fill(true); return; }
    if (mod && (k === "r" || k === "R")) { handled(); fill(false); return; }
    if (mod && (k === "a" || k === "A")) { handled(); setAnchor({ r: 0, c: 0 }); setSel({ r: rowsRef.current.length - 1, c: cols.length - 1 }); return; }
    if (mod && k === ";") { // today in the selected date cells, else in this row's date
      handled();
      const dateKey = cols.find((c) => c.kind === "date")?.key;
      if (!dateKey) return;
      const inSel = cellsIn((r, col) => (col.kind === "date" ? { r, k: col.key, v: todayDmy() } : null));
      apply(inSel.length ? inSel : [{ r: sel.r, k: dateKey, v: todayDmy() }]);
      return;
    }
    if (mod && (k === "+" || (k === "=" && e.shiftKey))) { handled(); insertRows(); return; }
    if (mod && (k === "-" || k === "_")) { handled(); deleteRows(); return; }
    const ext = e.shiftKey;
    switch (k) {
      case "ArrowUp": handled(); go(mod ? { r: 0, c: sel.c } : { r: sel.r - 1, c: sel.c }, ext); return;
      case "ArrowDown": handled(); go(mod ? { r: lastFilled(), c: sel.c } : { r: sel.r + 1, c: sel.c }, ext); return;
      case "ArrowLeft": handled(); go({ r: sel.r, c: mod ? 0 : sel.c - 1 }, ext); return;
      case "ArrowRight": handled(); go({ r: sel.r, c: mod ? cols.length - 1 : sel.c + 1 }, ext); return;
      case "Home": handled(); go(mod ? { r: 0, c: 0 } : { r: sel.r, c: 0 }, ext); return;
      case "End": handled(); go(mod ? { r: lastFilled(), c: cols.length - 1 } : { r: sel.r, c: cols.length - 1 }, ext); return;
      case "PageDown": handled(); go({ r: sel.r + 10, c: sel.c }, ext); return;
      case "PageUp": handled(); go({ r: sel.r - 10, c: sel.c }, ext); return;
      case "Tab": handled(); tab(e.shiftKey); return;
      case "Enter": handled(); if (cols[sel.c].kind === "file") startEdit(sel); else go({ r: sel.r + (e.shiftKey ? -1 : 1), c: sel.c }); return;
      case "F2": handled(); startEdit(sel); return;
      case "Delete": case "Backspace": handled(); clearRange(); return;
      case "Escape": handled(); setAnchor(sel); return;
    }
    if (k.length === 1 && !mod && !e.altKey) { handled(); setAnchor(sel); startEdit(sel, k); }
  }
  function onEditKey(e: KeyboardEvent<HTMLInputElement>) {
    const ed = editRef.current!;
    const col = cols[ed.c], k = e.key, mod = isMod(e);
    const list = col.kind === "list" ? filterOptions(ed.text, col.opts ?? []) : [];
    const after = (p: Pos) => { commit(); go(p); focus(); };
    if (mod && (k === "s" || k === "S")) { e.preventDefault(); commit(); focus(); m.save?.(); return; }
    if (mod && k === "Enter") { e.preventDefault(); commit(); focus(); m.submit?.(); return; }
    if (mod && k === ";") { e.preventDefault(); setEdit({ ...ed, text: col.kind === "date" ? todayDmy() : ed.text + todayDmy() }); return; }
    if (list.length && (k === "ArrowDown" || k === "ArrowUp") && (ed.text.trim() || e.altKey || ed.caret)) {
      e.preventDefault(); setEdit({ ...ed, nav: true, hi: clamp(ed.hi + (k === "ArrowDown" ? 1 : -1), 0, list.length - 1) }); return;
    }
    switch (k) {
      case "Enter": e.preventDefault(); after({ r: ed.r + (e.shiftKey ? -1 : 1), c: ed.c }); return;
      case "Tab": e.preventDefault(); commit(); tab(e.shiftKey); focus(); return;
      case "Escape": e.preventDefault(); cancel(); return;
      case "ArrowUp": case "ArrowDown": e.preventDefault(); after({ r: ed.r + (k === "ArrowUp" ? -1 : 1), c: ed.c }); return;
      case "ArrowLeft": case "ArrowRight": if (!ed.caret) { e.preventDefault(); after({ r: ed.r, c: ed.c + (k === "ArrowLeft" ? -1 : 1) }); } return;
    }
  }
  function onCopy(e: ClipboardEvent, cut = false) {
    if (editRef.current) return;
    e.preventDefault();
    e.clipboardData.setData("text/plain", selectionTsv());
    if (cut) clearRange();
  }
  function onPaste(e: ClipboardEvent) {
    if (editRef.current) return;
    e.preventDefault();
    const file = e.clipboardData.files?.[0];
    if (file && cols[sel.c].kind === "file") { void attach(sel.r, file); return; }
    const grid = parseTsv(e.clipboardData.getData("text/plain"));
    if (!grid.length) return;
    const one = grid.length === 1 && grid[0].length === 1;
    const multi = range.r1 !== range.r2 || range.c1 !== range.c2;
    const out: SheetChange<K>[] = [];
    if (one && multi) { // one value into a selection: fill it, as Excel does
      out.push(...cellsIn((r, col) => (col.kind === "file" ? null : { r, k: col.key, v: normalise(col, grid[0][0]) })));
    } else {
      grid.forEach((cells, i) => cells.forEach((v, j) => {
        const r = range.r1 + i, col = cols[range.c1 + j], row = rowsRef.current[r];
        if (!col || col.kind === "file" || (row && !canEdit(row, col.key))) return;
        out.push({ r, k: col.key, v: normalise(col, v) });
      }));
      setAnchor({ r: range.r1, c: range.c1 });
      setSel({ r: range.r1 + grid.length - 1, c: Math.min(cols.length - 1, range.c1 + Math.max(...grid.map((g) => g.length)) - 1) });
    }
    apply(out);
  }

  /* ---------------------------------------------------------------- what a cell shows */
  function invalid(r: R, col: SheetCol<K>): boolean {
    const v = r[col.key].trim();
    if (!v || locked(r)) return false;
    if (col.kind === "date" && !parseDate(v)) return true;
    if (col.kind === "money" && Number.isNaN(parseAmount(v))) return true;
    if (col.kind === "list" && !col.free && !matchOption(v, col.opts ?? [])) return true;
    return !!m.invalid?.(r, col);
  }
  const show = (r: R, col: SheetCol<K>): ReactNode => {
    if (m.display) return m.display(r, col);
    const v = r[col.key];
    if (col.kind === "money" && v && !Number.isNaN(parseAmount(v))) return money(parseAmount(v));
    return v;
  };

  const filled = rows.filter((r) => !m.isBlank(r));
  const sums: number[] = [];
  if (m.sumKey && m.sumOf) for (let r = range.r1; r <= range.r2; r++) for (let c = range.c1; c <= range.c2; c++) {
    if (cols[c]?.key === m.sumKey && rows[r] && !m.isBlank(rows[r])) sums.push(m.sumOf(rows[r]));
  }
  const foot: Partial<Record<K, ReactNode>> = m.footer?.(filled) ?? {};
  const editList = edit && cols[edit.c].kind === "list" ? filterOptions(edit.text, cols[edit.c].opts ?? []) : [];

  const grid = (
    <>
      {/* Editable entry sheet, not a data list: DESIGN.md section 6 exception (lines being entered keep their order; no sort or filter). */}
      <div ref={gridRef} className="ex-sheet" tabIndex={0} role="grid" aria-label={m.ariaLabel} aria-rowcount={rows.length}
        onKeyDown={onGridKey} onCopy={(e) => onCopy(e)} onCut={(e) => onCopy(e, true)} onPaste={onPaste}>
        <table className="pr-grid ex-sheet-grid">
          <colgroup><col style={{ width: 44 }} />{cols.map((c) => <col key={c.key} style={{ width: c.width }} />)}<col style={{ width: 170 }} /></colgroup>
          <thead><tr><th className="ex-sheet-sn">S.No</th>{cols.map((c, i) => (
            <th key={c.key} title={c.hint} className={(c.right ? "ex-num " : "") + (i >= range.c1 && i <= range.c2 ? "ex-sheet-hl" : "")}>{c.label}</th>))}<th>Status</th></tr></thead>
          <tbody>{rows.map((row, r) => (
            <tr key={row.key} className={locked(row) ? "ex-sheet-locked" : row.error ? "ex-sheet-err" : undefined}
              onDragOver={(e) => { if (!locked(row) && fileKey) e.preventDefault(); }}
              onDrop={(e) => { const f = e.dataTransfer.files?.[0]; if (f && !locked(row) && fileKey) { e.preventDefault(); void attach(r, f); } }}>
              <td className={"ex-sheet-sn" + (r >= range.r1 && r <= range.r2 ? " ex-sheet-hl" : "")}
                onMouseDown={(e) => { e.preventDefault(); commit(); setAnchor({ r, c: 0 }); setSel({ r, c: cols.length - 1 }); focus(); }}>{r + 1}</td>
              {cols.map((col, c) => {
                const active = sel.r === r && sel.c === c, editing = edit?.r === r && edit.c === c;
                const cls = ["ex-sheet-cell", col.right ? "ex-num" : "", active ? "is-active" : inRange(r, c) ? "is-sel" : "",
                  invalid(row, col) ? "is-bad" : "", !row[col.key].trim() && !locked(row) && m.missing?.(row, col) ? "is-missing" : "",
                  m.dim?.(row, col) ? "is-dim" : ""].join(" ");
                return (
                  <td key={col.key} data-cell={`${r}-${c}`} className={cls} role="gridcell" aria-selected={inRange(r, c)}
                    onMouseDown={(e) => {
                      if (editing) return;
                      e.preventDefault(); commit();
                      if (e.shiftKey) setSel({ r, c }); else { setSel({ r, c }); setAnchor({ r, c }); }
                      dragging.current = true; focus();
                    }}
                    onMouseEnter={() => { if (dragging.current) setSel({ r, c }); }}
                    onDoubleClick={() => startEdit({ r, c })}>
                    {editing ? <>
                      <input autoFocus className="ex-sheet-input" value={edit.text} spellCheck={false} placeholder={col.kind === "date" ? "DD-MM-YYYY" : undefined}
                        inputMode={col.kind === "money" ? "decimal" : undefined}
                        onChange={(e) => setEdit({ ...edit, text: e.target.value, hi: 0, nav: false })} onKeyDown={onEditKey} onBlur={() => commit()}
                        onFocus={(e) => { const n = e.target.value.length; e.target.setSelectionRange(n, n); }} />
                      {!!editList.length && <ul className="ex-sheet-list" role="listbox">{editList.slice(0, 12).map((o, i) => (
                        <li key={o.label} role="option" aria-selected={i === edit.hi} className={i === edit.hi ? "is-hi" : undefined}
                          onMouseDown={(e) => { e.preventDefault(); commit(edit, o.label); focus(); }}>{o.label}{col.codes && o.keys?.[0] ? <small> {o.keys[0]}</small> : null}</li>))}</ul>}
                    </> : col.kind === "file" ? (row.receipt_id
                      ? <a className="ex-sheet-file" onMouseDown={(e) => e.stopPropagation()} onClick={() => void openReceipt(row.receipt_id!)} title="Open the receipt"><PaperClipOutlined /> {row[col.key] || "Receipt"}</a>
                      : !locked(row) && <span className="ex-sheet-attach" onMouseDown={(e) => e.stopPropagation()} onClick={() => { fileFor.current = r; fileRef.current?.click(); }}><PaperClipOutlined /> Attach</span>)
                      : show(row, col)}
                  </td>);
              })}
              <td className="ex-sheet-status">{m.status(row)}</td>
            </tr>))}
          </tbody>
          <tfoot><tr><td />{cols.map((c) => <td key={c.key} className={c.right ? "ex-num" : undefined}>{foot[c.key] ?? null}</td>)}<td /></tr></tfoot>
        </table>
      </div>
      <div className="ex-sheet-bar">
        <span>{sums.length > 1 ? <>Selected {sums.length} amounts · Sum <b>{money(sums.reduce((a, b) => a + b, 0))}</b></> : <span className="ex-muted">Click a cell and start typing{fileKey ? " · drop a bill on a row to attach it" : ""}</span>}</span>
        <span className="ex-muted">{m.hint}</span>
      </div>
      <input ref={fileRef} type="file" hidden accept="image/*,application/pdf"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) void attach(fileFor.current, f); e.target.value = ""; focus(); }} />
    </>
  );

  return { grid, rows, rowsRef, setRows, patchRow, apply, commit, focus, go, normalise, firstFree, filled };
}

/** The keys both sheets share, for their Shortcuts list. */
export const GRID_SHORTCUTS: [string, string][] = [
  ["Arrows, Tab, Enter", "Move between cells"], ["Type / F2", "Overwrite / edit the cell"], ["Esc", "Cancel the edit"],
  ["Ctrl + C / X / V", "Copy, cut, paste (also from Excel)"], ["Delete", "Clear the cells"], ["Ctrl + D / R", "Fill down / right"],
  ["Ctrl + ;", "Today's date"], ["Ctrl + Z / Y", "Undo / redo"], ["Ctrl + Shift + +", "Insert a row"], ["Ctrl + -", "Delete the rows"],
  ["Shift + arrows, Ctrl + A", "Select cells / everything"], ["F2 or Enter on Receipt", "Attach the bill (or drop a file on the row)"],
];
