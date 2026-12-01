// JSON / CSV engine (RULE 8, Sai 2026-11-16): every table and every form exports and imports JSON; a report exports
// JSON or CSV only. Canonical: pracappsdesign/src/ui/jsonio.ts; see DESIGN.md section 6, "JSON export and import".
//
// File shape (one format across the suite, so a file from one screen or app can be read by another):
//   { "format": "pracsphere.json", "version": 1, "kind": "expenses", "exported_at": "2026-11-16T18:00:00.000Z",
//     "count": 2, "rows": [ {...}, {...} ] }          a table
//   { "format": "pracsphere.json", "version": 1, "kind": "expense", "exported_at": "...", "record": {...} }   a form
// Import also takes a bare array of objects or a bare object (hand-made files, other tools).

export const JSON_FORMAT = "pracsphere.json";
export const JSON_VERSION = 1;

export interface JsonFile<T = Record<string, unknown>> {
  format: typeof JSON_FORMAT;
  version: number;
  kind: string;
  exported_at: string;
  count?: number;
  rows?: T[];
  record?: T;
}

export const safeName = (name: string) => name.replace(/[\\/:*?"<>|]+/g, " ").trim() || "export";

/** Hand text to the browser as a download. */
export function downloadText(name: string, text: string, mime: string, ext: string): void {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${safeName(name)}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** The JSON file for rows (a table) or one record (a form). */
export function toJsonFile(kind: string, data: object[] | object, now = new Date()): JsonFile<object> {
  const base = { format: JSON_FORMAT, version: JSON_VERSION, kind, exported_at: now.toISOString() } as const;
  return Array.isArray(data) ? { ...base, count: data.length, rows: data } : { ...base, record: data };
}

export function downloadJson(name: string, kind: string, data: object[] | object): void {
  downloadText(name, JSON.stringify(toJsonFile(kind, data), null, 2), "application/json", "json");
}

/** RFC 4180 CSV (quotes where needed), with a byte-order mark so Excel reads ₹ and Indian names correctly. */
export function toCsv(header: string[], rows: unknown[][]): string {
  const cell = (v: unknown) => {
    if (v === null || v === undefined) return "";
    const s = v instanceof Date ? v.toISOString().slice(0, 10) : String(v);
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return "﻿" + [header, ...rows].map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
}

export function downloadCsv(name: string, header: string[], rows: unknown[][]): void {
  downloadText(name, toCsv(header, rows), "text/csv;charset=utf-8", "csv");
}

export class JsonImportError extends Error {}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

/** Read the text of a JSON file; a clear message when it is not JSON. */
export function parseJson(text: string): unknown {
  try { return JSON.parse(text.replace(/^﻿/, "")); }
  catch { throw new JsonImportError("This file is not JSON. Pick a .json file exported from PracSphere (or an array of objects)."); }
}

function checkKind(data: Record<string, unknown>, kind?: string | string[]) {
  if (data.format !== JSON_FORMAT || !kind || typeof data.kind !== "string") return;
  const ok = Array.isArray(kind) ? kind : [kind];
  if (!ok.includes(data.kind)) throw new JsonImportError(`This file holds "${data.kind}", not ${ok.map((k) => `"${k}"`).join(" or ")}.`);
}

/** The rows in a JSON file: `rows` of a PracSphere file (a form's `record` counts as one row), a bare array, or one object. */
export function rowsFromJson(data: unknown, kind?: string | string[]): Record<string, unknown>[] {
  let rows: unknown;
  if (Array.isArray(data)) rows = data;
  else if (isObj(data)) {
    checkKind(data, kind);
    rows = Array.isArray(data.rows) ? data.rows : isObj(data.record) ? [data.record] : data.format === JSON_FORMAT ? [] : [data];
  }
  if (!Array.isArray(rows) || rows.some((r) => !isObj(r))) throw new JsonImportError("The file must hold rows: objects with named fields.");
  if (!rows.length) throw new JsonImportError("The file has no rows.");
  return rows as Record<string, unknown>[];
}

/** The one record in a JSON file (a form's `record`, the only row of a table file, or a bare object). */
export function recordFromJson(data: unknown, kind?: string | string[]): Record<string, unknown> {
  if (isObj(data) && isObj(data.record)) { checkKind(data, kind); return data.record; }
  const rows = rowsFromJson(data, kind);
  if (rows.length !== 1) throw new JsonImportError(`The file holds ${rows.length} rows; a form takes one.`);
  return rows[0];
}

/**
 * Copy into `current` the fields of `incoming` that the form knows (same key; same kind of value, or null where the form
 * allows null). Unknown fields, ids and server-made values the form does not hold are left out, so an exported record
 * fills a new form safely.
 */
export function mergeKnown<T extends object>(current: T, incoming: Record<string, unknown>, skip: string[] = ["id"]): T {
  const out: Record<string, unknown> = { ...(current as Record<string, unknown>) };
  for (const [k, cur] of Object.entries(out)) {
    if (skip.includes(k) || !(k in incoming)) continue;
    const v = incoming[k];
    if (v === undefined) continue;
    if (cur === undefined) { out[k] = v; continue; }  // a field the form has but has not filled yet
    if (typeof cur === "number" && typeof v === "string" && v.trim() !== "" && !Number.isNaN(Number(v))) out[k] = Number(v);  // "5000.00"
    else if (cur === null || v === null || typeof cur === typeof v || (typeof cur === "string" && typeof v === "number")) {
      out[k] = typeof cur === "string" && typeof v === "number" ? String(v) : v;
    }
  }
  return out as T;
}

/** Let the person pick a file (resolves null when they cancel). */
export function pickFile(accept = ".json,application/json"): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    input.onchange = () => resolve(input.files?.[0] ?? null);
    input.addEventListener("cancel", () => resolve(null));
    input.click();
  });
}

/** Pick a JSON file and read it (null when cancelled). */
export async function pickJson(): Promise<unknown | null> {
  const f = await pickFile();
  return f ? parseJson(await f.text()) : null;
}

/** "Expense Sheet" -> "expense-sheet": the default `kind` for a table's file. */
export const kindOf = (name: string) => name.toLowerCase().replace(/\d{4}-\d{2}-\d{2}/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "rows";

export const str = (v: unknown) => (v === null || v === undefined ? "" : String(v)).trim();

/** The listed fields of a row (those present), for a create call. */
export const pickFields = (r: Record<string, unknown>, keys: string[]) =>
  Object.fromEntries(keys.filter((k) => k in r && r[k] !== undefined).map((k) => [k, r[k]]));

const errMessage = (e: unknown) => (e instanceof Error ? e.message : String(e));

/**
 * The usual table import (RULE 8): add each row through the app's own create call, unless a row with the same key
 * (name, code, number...) is already here; returns the summary, or throws it as a JsonImportError when any row failed,
 * naming the rows. Give `key: () => ""` with `allowNoKey` for records that have no natural key (each row is added).
 */
export async function addEach(rows: Record<string, unknown>[], o: { what: string; add: (r: Record<string, unknown>) => Promise<unknown>;
  key?: (r: Record<string, unknown>) => string; have?: Iterable<string>; allowNoKey?: boolean }): Promise<string> {
  const have = new Set([...(o.have ?? [])].map((k) => k.toLowerCase()));
  const keyOf = o.key ?? ((r: Record<string, unknown>) => str(r.name));
  let added = 0, skipped = 0;
  const failed: string[] = [];
  for (const [i, r] of rows.entries()) {
    const k = keyOf(r).toLowerCase();
    if (!k && !o.allowNoKey) { failed.push(`row ${i + 1}: no name`); continue; }
    if (k && have.has(k)) { skipped++; continue; }
    try { await o.add(r); added++; if (k) have.add(k); } catch (e) { failed.push(`row ${i + 1}${k ? ` (${keyOf(r)})` : ""}: ${errMessage(e)}`); }
  }
  const done = `Added ${added} ${o.what}${skipped ? `; ${skipped} already here, left as they are` : ""}`;
  if (failed.length) throw new JsonImportError(`${done}; ${failed.length} not added: ${failed.slice(0, 3).join("; ")}${failed.length > 3 ? "…" : ""}`);
  return done;
}
