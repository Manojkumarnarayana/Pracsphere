/** Client workspace (2026-11-13), as in PracROC's company workspace and PracLegal's client workspace. Opening a
 * client from Clients goes to /clients/:clientId/...: Layout swaps the sidebar for that client's sections and shows
 * the client bar (Switch client, Focus, Exit client); every screen under it is held to that client. */
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useFetch } from "./hooks";
import type { Client } from "./types";
import { label } from "./format";

export const CLIENT_SECTIONS: [string, string][] = [
  ["", "Overview"],
  ["compute", "Tax computation"],
  ["books", "Books"],
  ["advance-tax", "Advance tax"],
  ["itr", "ITR tracker"],
  ["notices", "Notices"],
  ["appeals", "Appeals"],
  ["remittances", "Remittances (15CA/15CB)"],
  ["calendar", "Compliance calendar"],
];

/** Id of the client whose workspace is open (the :clientId of /clients/:clientId/...), else null. */
export function useWorkspaceId(): number | null {
  const { clientId } = useParams();
  const n = clientId ? Number(clientId) : NaN;
  return Number.isFinite(n) ? n : null;
}

/** Path of a screen: inside the open client's workspace when there is one, else the firm-wide screen. */
export function useWsPath(): (path: string) => string {
  const ws = useWorkspaceId();
  return (path) => (ws === null ? path : `/clients/${ws}${path}`);
}

/** A screen's client filter. In a workspace it is the open client and cannot be changed. */
export function useClientFilter(initial: number | "" = ""): [number | "", (id: number | "") => void] {
  const ws = useWorkspaceId();
  const [value, setValue] = useState<number | "">(initial);
  return ws === null ? [value, setValue] : [ws, () => undefined];
}

export function useWorkspaceClient(id: number | null) {
  const all = useFetch<Client[]>(id === null ? null : "/clients");
  return { client: all.data?.find((c) => c.id === id) ?? null, clients: all.data ?? [], loading: all.loading, error: all.error };
}

const FOCUS_KEY = "practax_ws_focus";
/** Focus mode hides the sidebar while a client is open; kept for the browser tab. Esc leaves it. */
export function useFocus(): [boolean, (on: boolean) => void] {
  const [focus, setFocus] = useState(() => { try { return sessionStorage.getItem(FOCUS_KEY) === "1"; } catch { return false; } });
  const set = (on: boolean) => { setFocus(on); try { sessionStorage.setItem(FOCUS_KEY, on ? "1" : "0"); } catch { /* ignore */ } };
  useEffect(() => {
    if (!focus) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !document.querySelector(".modal, .modal-backdrop")) set(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [focus]);
  return [focus, set];
}

export const initials = (s: string) => s.trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";

/** Bar above every page while a client is open: who it is, Switch client, Focus and Exit client. */
export function ClientBar({ id, focus, setFocus }: { id: number; focus: boolean; setFocus: (on: boolean) => void }) {
  const nav = useNavigate();
  const { client, clients, loading } = useWorkspaceClient(id);
  const name = client?.name || (loading ? "Loading..." : "Client");
  return (
    <div className="ws-bar" role="region" aria-label="Client workspace">
      <Link to={`/clients/${id}`} className="ws-who">
        <span className="ws-avatar">{initials(name)}</span>
        <span className="ws-who-text"><small>Working on client</small><b>{name}</b></span>
      </Link>
      {client && !focus && <span className="ws-meta">{client.pan} · {label(client.entity_type)}{!client.active ? " · Inactive" : ""}</span>}
      <span className="grow" />
      {!focus && (
        <select aria-label="Switch client" value="" onChange={(e) => e.target.value && nav(`/clients/${e.target.value}`)}>
          <option value="">Switch client...</option>
          {clients.filter((c) => c.id !== id && c.active).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.pan})</option>)}
        </select>
      )}
      <button type="button" className="btn" aria-pressed={focus} title={focus ? "Show the client sidebar again (Esc)" : "Focus: hide the sidebar and work on this page only"}
        onClick={() => setFocus(!focus)}>{focus ? "Exit focus" : "Focus"}</button>
      <button type="button" className="btn" onClick={() => { setFocus(false); nav("/clients"); }}>Exit client</button>
    </div>
  );
}
