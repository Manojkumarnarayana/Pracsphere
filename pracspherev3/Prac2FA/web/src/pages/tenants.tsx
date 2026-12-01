
import { useEffect, useState } from "react";
import { adminFetch, jsonBody } from "../lib/api";
import { usePortal } from "../components/portal-context";
import { Card, Empty, Notice, StatusPill } from "../components/ui";

type Tenant = { id: string; name: string; slug: string; status: string; created_at: string };

export default function TenantsPage() {
  const portal = usePortal();
  const [items, setItems] = useState<Tenant[]>([]);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [error, setError] = useState("");

  async function load() {
    const data = await adminFetch<{ items: Tenant[] }>("tenants");
    setItems(data.items || []);
  }

  async function create() {
    setError("");
    try {
      const tenant = await adminFetch<Tenant>("tenants", {
        method: "POST",
        ...jsonBody({ name, slug }),
      });
      setName(""); setSlug(""); portal.setTenantId(tenant.id); await load();
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }

  async function setStatus(id: string, status: string) {
    await adminFetch(`tenants/${id}/status`, { method: "PATCH", ...jsonBody({ status }) });
    await load();
  }

  useEffect(() => { void load().catch((e) => setError(e.message)); }, []);

  return <div className="stack">
    <div className="pageTitle"><div><span className="eyebrow">Control plane</span><h1>Tenants</h1><p>Create and manage isolated Prac2FA tenant boundaries.</p></div></div>
    {error && <Notice tone="danger">{error}</Notice>}
    <Card title="Create tenant">
      <div className="formGrid">
        <div className="formRow"><div className="field"><label>Name</label><input className="input" value={name} onChange={(e)=>setName(e.target.value)} /></div><div className="field"><label>Slug</label><input className="input" value={slug} onChange={(e)=>setSlug(e.target.value)} /></div></div>
        <div><button className="btn primary" disabled={!name || !slug} onClick={() => void create()}>Create tenant</button></div>
      </div>
    </Card>
    <Card title="Tenant inventory" actions={<button className="btn small" onClick={() => void load()}>Refresh</button>}>
      {items.length === 0 ? <Empty /> : <div className="tableWrap"><table><thead><tr><th>Name</th><th>Slug</th><th>Status</th><th>ID</th><th>Actions</th></tr></thead><tbody>{items.map((t)=><tr key={t.id}><td><strong>{t.name}</strong></td><td>{t.slug}</td><td><StatusPill value={t.status}/></td><td className="mono">{t.id}</td><td><div className="inline"><button className="btn small primary" onClick={()=>portal.setTenantId(t.id)}>Use</button>{t.status === "ACTIVE" ? <button className="btn small" onClick={()=>void setStatus(t.id,"SUSPENDED")}>Suspend</button> : <button className="btn small" onClick={()=>void setStatus(t.id,"ACTIVE")}>Activate</button>}</div></td></tr>)}</tbody></table></div>}
    </Card>
  </div>;
}
