import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import PageHeader from "../components/pr/PageHeader";
import { api, ApiError } from "../api";
import { Taxpayer, useWork } from "../ctx";
import { Badge, Field, Modal, MoreMenu, Notice, inr } from "../ui";
import Grid, { GridColumn } from "./Grid";
import { REG_LABEL } from "./shared";
import MessageClient from "./MessageClient"; // gap1 P1-06
import { PortalSearch, Registration } from "../gstnSearch";

const blank = {
  legal_name: "", trade_name: "", gstin: "", registration_type: "regular", filing_frequency: "monthly",
  aggregate_turnover: "0", email: "", is_ecom_operator: false, is_tds_deductor: false, is_isd: false,
};

function TaxpayerForm({ initial, onDone, onClose }: { initial?: Taxpayer; onDone: () => void; onClose: () => void }) {
  const [f, setF] = useState<any>(initial ? { ...initial, trade_name: initial.trade_name ?? "", email: initial.email ?? "" } : blank);
  const [gst, setGst] = useState<{ valid: boolean; errors: string[]; state_code?: string; pan?: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [searching, setSearching] = useState(false);
  const [reg, setReg] = useState<Registration | null>(null);
  const set = (k: string, v: unknown) => setF((p: any) => ({ ...p, [k]: v }));
  const g = String(f.gstin || "").toUpperCase().trim();
  function fill(r: Registration) {
    setSearching(false);
    setReg(r);
    setF((p: any) => ({ ...p, legal_name: r.legal_name || p.legal_name, trade_name: r.trade_name || p.trade_name,
      registration_type: r.registration_type === "composition" ? "composition" : p.registration_type }));
  }

  async function check(g: string) {
    if (g.length < 15) return setGst(null);
    try {
      setGst(await api("/meta/validate-gstin", { params: { gstin: g, registration_type: f.registration_type } }));
    } catch {
      setGst(null);
    }
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (gst && !gst.valid) return; // the GSTIN problem is already shown under the field
    setBusy(true);
    setErr(null);
    const body = {
      legal_name: f.legal_name, trade_name: f.trade_name || null, gstin: f.gstin.toUpperCase().trim(),
      registration_type: f.registration_type, filing_frequency: f.registration_type === "qrmp" ? "quarterly" : f.filing_frequency,
      aggregate_turnover: Number(f.aggregate_turnover || 0), email: f.email || null, is_active: true,
      is_ecom_operator: !!f.is_ecom_operator, is_tds_deductor: !!f.is_tds_deductor, is_isd: !!f.is_isd,
    };
    try {
      if (initial) await api(`/taxpayers/${initial.id}`, { method: "PUT", body });
      else {
        const t = await api<Taxpayer>("/taxpayers", { body });
        // keep the details "Get details" read (address, jurisdiction, activities, HSN) on the new taxpayer
        if (reg) await api("/gstn/search/attach", { body: { taxpayer_id: t.id } }).catch(() => undefined);
      }
      onDone();
    } catch (ex) {
      setErr((ex as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (searching) return <PortalSearch gstin={g} onDone={fill} onClose={() => setSearching(false)} />;
  return (
    <Modal title={initial ? "Edit taxpayer" : "Add taxpayer"} onClose={onClose}>
      <form onSubmit={submit} className="form-grid">
        <Field label="Legal name"><input required value={f.legal_name} onChange={(e) => set("legal_name", e.target.value)} /></Field>
        <Field label="Trade name"><input value={f.trade_name} onChange={(e) => set("trade_name", e.target.value)} /></Field>
        <Field label="GSTIN" hint="State code, PAN and checksum are validated; state and PAN are derived from it.">
          <div className="row">
            <input required maxLength={15} value={f.gstin} className="mono" style={{ flex: 1, minWidth: 0 }}
              onChange={(e) => { const v = e.target.value.toUpperCase(); set("gstin", v); setReg(null); check(v); }} />
            {!initial && (
              <button type="button" className="btn" disabled={g.length !== 15 || (!!gst && !gst.valid)} onClick={() => setSearching(true)}
                title="Read the name and registration details from the GST portal's public search (one CAPTCHA, no portal login)">Get details</button>
            )}
          </div>
        </Field>
        {reg && <div className="span2"><Badge tone="blue">Details read from the GST portal: {reg.status || "status not shown"}, {reg.constitution || reg.taxpayer_type}</Badge></div>}
        {gst && (
          <div className="span2">
            {gst.valid ? <Badge tone="green">Valid - state {gst.state_code}{gst.pan ? `, PAN ${gst.pan}` : ""}</Badge> : <Badge tone="red">{gst.errors.join("; ")}</Badge>}
          </div>
        )}
        <Field label="Registration type">
          <select value={f.registration_type} onChange={(e) => set("registration_type", e.target.value)}>
            <option value="regular">Regular</option><option value="composition">Composition</option><option value="qrmp">QRMP</option>
            <option value="non_resident">Non-resident taxable person (GSTR-5)</option><option value="uin">UIN holder - embassy / UN body (GSTR-11)</option>
          </select>
        </Field>
        <Field label="Filing frequency">
          <select value={f.registration_type === "qrmp" ? "quarterly" : f.filing_frequency} disabled={f.registration_type === "qrmp"}
            onChange={(e) => set("filing_frequency", e.target.value)}>
            <option value="monthly">Monthly</option><option value="quarterly">Quarterly</option>
          </select>
        </Field>
        <Field label="Aggregate turnover, previous FY (Rs)" hint="Drives e-invoice applicability and late-fee caps.">
          <input type="number" min={0} step="0.01" value={f.aggregate_turnover} onChange={(e) => set("aggregate_turnover", e.target.value)} />
        </Field>
        <Field label="Email"><input type="email" value={f.email} onChange={(e) => set("email", e.target.value)} /></Field>
        <label className="check span2"><input type="checkbox" checked={!!f.is_ecom_operator} onChange={(e) => set("is_ecom_operator", e.target.checked)} /> E-commerce operator collecting TCS (files GSTR-8)</label>
        <label className="check span2"><input type="checkbox" checked={!!f.is_tds_deductor} onChange={(e) => set("is_tds_deductor", e.target.checked)} /> TDS deductor under Section 51 (files GSTR-7)</label>
        <label className="check span2"><input type="checkbox" checked={!!f.is_isd} onChange={(e) => set("is_isd", e.target.checked)} /> Input Service Distributor registration (files GSTR-6)</label>
        {err && !(gst && !gst.valid && err.startsWith("gstin:")) && <div className="span2"><Notice tone="error">{err}</Notice></div>}
        <div className="span2 row end">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? "Saving..." : "Save"}</button>
        </div>
      </form>
    </Modal>
  );
}

interface PartySnap { party_id: string; party_name: string; party_entity_type: string; party_identifier: string }
interface DupeSnap extends PartySnap { score?: number; reasons?: string[] }

/** PracHub entity types a PAN's 4th letter allows (PracHub checks it again), first = the usual one for a GST registrant. */
const ENTITY_BY_PAN4: Record<string, [string, string][]> = {
  C: [["company", "Company"]],
  F: [["partnership_firm", "Partnership firm"], ["llp", "LLP"]],
  P: [["sole_proprietorship", "Sole proprietorship"], ["individual", "Individual"]],
  H: [["huf", "HUF"]],
  A: [["aop", "AOP"], ["cooperative_society", "Co-operative society"], ["society", "Society"]],
  T: [["trust", "Trust"], ["society", "Society"]],
  B: [["boi", "BOI"]],
  L: [["local_authority", "Local authority"], ["society", "Society"]],
  J: [["artificial_juridical_person", "Artificial juridical person"]],
  G: [["government_body", "Government body"]],
};
const ALL_ENTITIES: [string, string][] = Object.values(ENTITY_BY_PAN4).flat().filter(([k], i, a) => a.findIndex(([x]) => x === k) === i);
/** Sub-types PracHub needs (company, partnership firm) or accepts (LLP, trust), first = default. */
const SUB_TYPES: Record<string, [string, string][]> = {
  company: [["private_limited", "Private limited"], ["opc", "One person company"], ["public_unlisted", "Public, unlisted"],
    ["public_listed", "Public, listed"], ["section_8", "Section 8"], ["nidhi", "Nidhi"], ["producer", "Producer company"],
    ["government", "Government company"], ["foreign_company", "Foreign company"], ["unlimited", "Unlimited"]],
  partnership_firm: [["registered", "Registered"], ["unregistered", "Unregistered"]],
  llp: [["indian", "Indian"], ["foreign", "Foreign"]],
  trust: [["public_charitable", "Public charitable"], ["private", "Private"], ["religious", "Religious"]],
};

function guessSubType(entity: string, name: string): string {
  const subs = SUB_TYPES[entity];
  if (!subs) return "";
  const n = name.toLowerCase();
  if (entity === "company") {
    if (/\(opc\)|one person/.test(n)) return "opc";
    if (/section 8|foundation$/.test(n)) return "section_8";
    if (/nidhi/.test(n)) return "nidhi";
    if (/producer company/.test(n)) return "producer";
    if (/\bpublic\b|\blimited\b/.test(n) && !/private|pvt/.test(n)) return "public_unlisted";
  }
  return subs[0][0];
}

/** "Create in PracHub & link": fills the record from this taxpayer (name, PAN, GSTIN, address, e-mail), lets the user fix the
 * type, and links it. PracHub's possible-duplicate answer lists the matches to link instead, or "Create anyway". */
function CreatePartyForm({ t, busy, onCreate, onLink }: {
  t: Taxpayer; busy: boolean; onLink: (party_id: string) => void;
  onCreate: (body: { entity_type: string; sub_type: string | null; legal_name: string; confirm_new: boolean }) => Promise<DupeSnap[] | null>;
}) {
  const pan4 = (t.pan || "").charAt(3).toUpperCase();
  const options = ENTITY_BY_PAN4[pan4] ?? ALL_ENTITIES;
  const [name, setName] = useState(t.legal_name);
  const [entity, setEntity] = useState(options[0][0]);
  const [sub, setSub] = useState(guessSubType(options[0][0], t.legal_name));
  const [dupes, setDupes] = useState<DupeSnap[] | null>(null);
  const subs = SUB_TYPES[entity];
  async function create(confirm_new: boolean) {
    setDupes(await onCreate({ entity_type: entity, sub_type: sub || null, legal_name: name.trim(), confirm_new }));
  }
  if (dupes) {
    return (
      <div style={{ margin: "10px 0" }}>
        <Notice tone="warn">PracHub has records that look like this one. Link the right one, or create a new record if none of them is this business.</Notice>
        {dupes.map((d) => (
          <div key={d.party_id} className="row between" style={{ margin: "8px 0" }}>
            <div><b>{d.party_name}</b><div className="muted small">{d.party_entity_type} {d.party_identifier && `· ${d.party_identifier}`}
              {d.reasons?.length ? ` · same ${d.reasons.join(", ")}` : ""}</div></div>
            <button className="btn primary" disabled={busy} onClick={() => onLink(d.party_id)}>Link</button>
          </div>
        ))}
        <div className="row end">
          <button className="btn" disabled={busy} onClick={() => setDupes(null)}>Back</button>
          <button className="btn" disabled={busy} onClick={() => create(true)}>{busy ? "Creating..." : "Create anyway"}</button>
        </div>
      </div>
    );
  }
  return (
    <div className="form-grid" style={{ margin: "10px 0" }}>
      <div className="span2 muted small">Create the PracHub record here: PAN {t.pan || "-"} and GSTIN {t.gstin}, the GST address and
        e-mail go in with it, marked as a client. It is then linked to this GSTIN.</div>
      <div className="span2"><Field label="Legal name"><input value={name} onChange={(e) => setName(e.target.value)} /></Field></div>
      <Field label="Type" hint={ENTITY_BY_PAN4[pan4] ? `From the PAN's 4th letter (${pan4})` : undefined}>
        <select value={entity} onChange={(e) => { setEntity(e.target.value); setSub(guessSubType(e.target.value, name)); }}>
          {options.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
      </Field>
      {subs ? (
        <Field label="Sub-type">
          <select value={sub} onChange={(e) => setSub(e.target.value)}>
            {subs.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
        </Field>
      ) : <div />}
      <div className="span2 row end">
        <button className="btn primary" disabled={busy || !name.trim()} onClick={() => create(false)}>
          {busy ? "Creating..." : "Create in PracHub & link"}</button>
      </div>
    </div>
  );
}

function PartyPanel({ taxpayer, onClose }: { taxpayer: Taxpayer; onClose: () => void }) {
  const [t, setT] = useState<Taxpayer>(taxpayer);
  const [found, setFound] = useState<{ party: PartySnap | null; matched_on: string | null } | null>(null);
  const [manual, setManual] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function run(fn: () => Promise<Taxpayer | void>) {
    setBusy(true);
    setErr(null);
    try {
      const out = await fn();
      if (out) { setT(out); setFound(null); setManual(""); }
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const find = () => run(async () => { setFound(await api(`/taxpayers/${t.id}/party-suggestion`)); });
  const link = (party_id: string) => run(() => api<Taxpayer>(`/taxpayers/${t.id}/party`, { method: "PUT", body: { party_id } }));
  const unlink = () => {
    if (!confirm(`Unlink ${t.gstin} from ${t.party_name}? It will also be hidden from the client portal.`)) return;
    void run(() => api<Taxpayer>(`/taxpayers/${t.id}/party`, { method: "DELETE" }));
  };
  const portal = (on: boolean) => run(() => api<Taxpayer>(`/taxpayers/${t.id}/portal`, { method: "PUT", body: { portal_visible: on } }));
  /** Creates and links; returns PracHub's likely duplicates (409) for the form to show, null otherwise. */
  async function createParty(body: { entity_type: string; sub_type: string | null; legal_name: string; confirm_new: boolean }) {
    setBusy(true);
    setErr(null);
    try {
      setT(await api<Taxpayer>(`/taxpayers/${t.id}/party/new`, { body }));
      setFound(null);
      return null;
    } catch (e) {
      const d = e instanceof ApiError ? (e.detail as { code?: string; candidates?: DupeSnap[] } | undefined) : undefined;
      if (e instanceof ApiError && e.status === 409 && d?.candidates?.length) return d.candidates;
      setErr((e as Error).message);
      return null;
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title={`${t.trade_name || t.legal_name}: PracHub record`} onClose={onClose}>
      <p className="muted small">PracHub keeps one record per person or business across PracSphere. All GSTINs of the same PAN link
        to the same record. Linking puts this GSTIN in the firm-wide activity feed and, if you allow it, in the client portal.</p>
      {err && <Notice tone="error">{err}</Notice>}
      {t.party_id ? (
        <>
          <p><b>{t.party_name || t.party_id}</b> <span className="muted small">{t.party_entity_type} {t.party_identifier && `· ${t.party_identifier}`}</span></p>
          <label className="row">
            <input type="checkbox" checked={!!t.portal_visible} disabled={busy} onChange={(e) => portal(e.target.checked)} />
            Show this GSTIN's return status, due dates and ARNs to the client in the portal
          </label>
          <p className="muted small">Only admins can change this. Invoices and notes are never shared.</p>
          <div className="row end"><button className="btn danger" disabled={busy} onClick={unlink}>Unlink</button></div>
        </>
      ) : (
        <>
          <div className="row"><span>Not linked.</span>
            <button className="btn primary" disabled={busy} onClick={find}>{busy ? "Searching..." : "Find in PracHub"}</button></div>
          {found && !found.party && (
            <>
              <Notice tone="warn">PracHub has no record with GSTIN {t.gstin}{t.pan ? ` or PAN ${t.pan}` : ""}.</Notice>
              <CreatePartyForm t={t} busy={busy} onCreate={createParty} onLink={link} />
            </>
          )}
          {found?.party && (
            <div className="row between" style={{ margin: "10px 0" }}>
              <div><b>{found.party.party_name}</b><div className="muted small">matched on {found.matched_on} · {found.party.party_identifier}</div></div>
              <button className="btn primary" disabled={busy} onClick={() => link(found.party!.party_id)}>Link</button>
            </div>
          )}
          <Field label="Or link by PracHub record id" hint="Copy it from the record's page in PracHub">
            <div className="row"><input value={manual} onChange={(e) => setManual(e.target.value.trim())} placeholder="e.g. 3f2a9c1e-..." />
              <button className="btn" disabled={busy || !manual} onClick={() => link(manual)}>Link</button></div>
          </Field>
        </>
      )}
    </Modal>
  );
}

export default function Taxpayers() {
  const { taxpayers, loading, error, reloadTaxpayers, setTaxpayerId, enterWorkspace } = useWork();
  const nav = useNavigate();
  const [edit, setEdit] = useState<Taxpayer | "new" | null>(null);
  const [linking, setLinking] = useState<Taxpayer | null>(null);
  const [messaging, setMessaging] = useState<Taxpayer | null>(null); // gap1 P1-06
  const [msg, setMsg] = useState<string | null>(null);

  async function remove(t: Taxpayer) {
    if (!confirm(`Delete ${t.legal_name} and ALL its invoices, returns and reconciliation data?`)) return;
    try {
      await api(`/taxpayers/${t.id}`, { method: "DELETE" });
      reloadTaxpayers();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }

  const sameName = (t: Taxpayer) => !t.trade_name || t.trade_name.trim().toLowerCase() === t.legal_name.trim().toLowerCase();
  const columns: GridColumn<Taxpayer>[] = [
    {
      key: "name", title: "Name", value: (t) => `${t.trade_name || t.legal_name} ${t.legal_name}`,
      // the legal name is repeated under the trade name only when the two differ
      render: (t) => <div style={{ minWidth: 150 }}><b>{t.trade_name || t.legal_name}</b>{!sameName(t) && <div className="muted small">{t.legal_name}</div>}</div>,
    },
    { key: "gstin", title: "GSTIN", value: (t) => t.gstin, render: (t) => <span className="mono">{t.gstin}</span> },
    { key: "state", title: "State", value: (t) => `${t.state_code} ${t.state_name}` },
    {
      key: "type", title: "Type", value: (t) => t.registration_type, options: Object.entries(REG_LABEL) as [string, string][],
      render: (t) => <Badge tone={t.registration_type === "regular" ? "blue" : "amber"}>{REG_LABEL[t.registration_type]}</Badge>,
    },
    { key: "filing", title: "Filing", value: (t) => t.filing_frequency },
    { key: "turnover", title: "Turnover (Rs)", num: true, value: (t) => Number(t.aggregate_turnover) || 0, render: (t) => inr(t.aggregate_turnover) },
    {
      key: "prachub", title: "PracHub", value: (t) => (t.party_id ? "Linked" : "Not linked"), options: [["Linked", "Linked"], ["Not linked", "Not linked"]],
      render: (t) => <>{t.party_id ? <Badge tone="green">Linked</Badge> : <Badge>Not linked</Badge>}{t.portal_visible && <> <Badge tone="blue">In portal</Badge></>}</>,
    },
    {
      key: "actions", title: "", value: () => "", plain: true,
      // one line per row: the common actions as buttons, the rest under More (the old wrapping cell made rows 3 lines tall)
      render: (t) => (
        <div className="row-actions">
          <button className="btn sm primary" onClick={() => { enterWorkspace(t.id); nav("/workspace"); }}>Open workspace</button>
          <button data-write="" className="btn sm" onClick={() => setEdit(t)}>Edit</button>
          <MoreMenu items={[
            { label: "Select", onClick: () => setTaxpayerId(t.id) },
            { label: "PracHub record", onClick: () => setLinking(t), write: true },
            { label: "Message client", onClick: () => setMessaging(t), write: true, hidden: !t.party_id },
            { label: "Delete", onClick: () => remove(t), write: true, danger: true },
          ]} />
        </div>
      ),
    },
  ];

  return (
    <>
      <PageHeader title="Taxpayers" actions={<button data-write="" className="btn primary" onClick={() => setEdit("new")}>Add taxpayer</button>} />
      {msg && <Notice tone="error">{msg}</Notice>}
      {loading && !taxpayers.length ? <div className="state">Loading...</div> : error ? (
        <div className="state error">{error} <button className="btn sm" onClick={reloadTaxpayers}>Retry</button></div>
      ) : taxpayers.length === 0 ? (
        <div className="state">No taxpayers yet. Add a client to start recording invoices and tracking returns.</div>
      ) : (
        <Grid rows={taxpayers} rowKey={(t) => t.id} columns={columns} />
      )}
      {edit && (
        <TaxpayerForm initial={edit === "new" ? undefined : edit} onClose={() => setEdit(null)}
          onDone={() => { setEdit(null); reloadTaxpayers(); }} />
      )}
      {messaging && <MessageClient taxpayer={messaging} onClose={() => setMessaging(null)} />}
      {linking && <PartyPanel taxpayer={linking} onClose={() => { setLinking(null); reloadTaxpayers(); }} />}
    </>
  );
}
