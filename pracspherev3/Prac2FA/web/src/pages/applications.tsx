
import { useEffect, useState } from "react";
import { adminFetch, jsonBody } from "../lib/api";
import { usePortal } from "../components/portal-context";
import { Card, CodeBlock, Empty, Notice, StatusPill } from "../components/ui";

type App = { id: string; tenant_id: string; name: string; slug: string; status: string };
type ApiKey = { id: string; name: string; prefix: string; scopes: string[]; revoked_at?: string | null; secret?: string };

const defaultScopes = ["identity:read","identity:write","factor:read","factor:write","device:read","device:write","challenge:create","challenge:read","challenge:cancel","challenge:verify","push:start","push:read","push:respond","policy:read","audit:read","security:read","risk:read","oidc:read","oidc:issue","session:read","session:write","governance:read","governance:write","federation:read","federation:issue","conditional_access:read","conditional_access:simulate","assurance:read","assurance:write","transaction:create","transaction:read","transaction:approve","security_ops:read","security_ops:manage","security_ops:export","webhook:read","webhook:write"];

export default function ApplicationsPage() {
  const portal = usePortal();
  const [apps, setApps] = useState<App[]>([]);
  const [name,setName]=useState(""); const [slug,setSlug]=useState("");
  const [keys,setKeys]=useState<ApiKey[]>([]); const [secret,setSecret]=useState("");
  const [policy,setPolicy]=useState<any>(null); const [error,setError]=useState("");

  async function loadApps(){ if(!portal.tenantId){setApps([]);return;} const d=await adminFetch<{items:App[]}>(`tenants/${portal.tenantId}/applications`); setApps(d.items||[]); }
  async function loadAppDetail(){ if(!portal.applicationId){setKeys([]);setPolicy(null);return;} const [k,p]=await Promise.all([adminFetch<{items:ApiKey[]}>(`applications/${portal.applicationId}/api-keys`),adminFetch<any>(`applications/${portal.applicationId}/policy`)]); setKeys(k.items||[]);setPolicy(p); }
  async function create(){ try{const a=await adminFetch<App>(`tenants/${portal.tenantId}/applications`,{method:"POST",...jsonBody({name,slug})});setName("");setSlug("");portal.setApplicationId(a.id);await loadApps();}catch(e){setError(e instanceof Error?e.message:String(e));}}
  async function createKey(){ try{const k=await adminFetch<ApiKey>(`applications/${portal.applicationId}/api-keys`,{method:"POST",...jsonBody({name:"Portal Developer Key",scopes:defaultScopes})}); if(k.secret){setSecret(k.secret);portal.setApplicationKey(k.secret);} await loadAppDetail();}catch(e){setError(e instanceof Error?e.message:String(e));}}
  async function revoke(id:string){await adminFetch(`api-keys/${id}/revoke`,{method:"POST"}); if(keys.find(k=>k.id===id)?.prefix && portal.applicationKey.startsWith(keys.find(k=>k.id===id)!.prefix)){portal.clearApplicationKey();} await loadAppDetail();}
  async function setStatus(id:string,status:"ACTIVE"|"DISABLED"){ try{await adminFetch(`applications/${id}/status`,{method:"PATCH",...jsonBody({status})});await loadApps();}catch(e){setError(e instanceof Error?e.message:String(e));}}

  useEffect(()=>{if(portal.ready)void loadApps().catch(e=>setError(e.message));},[portal.ready,portal.tenantId]);
  useEffect(()=>{if(portal.ready)void loadAppDetail().catch(e=>setError(e.message));},[portal.ready,portal.applicationId]);

  return <div className="stack">
    <div className="pageTitle"><div><span className="eyebrow">Control plane</span><h1>Applications & API keys</h1><p>Choose an active application and issue scoped developer credentials.</p></div></div>
    {error&&<Notice tone="danger">{error}</Notice>}
    {!portal.tenantId&&<Notice tone="warn">Select a tenant first on the Tenants page.</Notice>}
    <div className="grid grid2">
      <Card title="Create application"><div className="formGrid"><div className="field"><label>Name</label><input className="input" value={name} onChange={e=>setName(e.target.value)}/></div><div className="field"><label>Slug</label><input className="input" value={slug} onChange={e=>setSlug(e.target.value)}/></div><button className="btn primary" disabled={!portal.tenantId||!name||!slug} onClick={()=>void create()}>Create application</button></div></Card>
      <Card title="Active application"><div className="cardBody"><div className="mono">{portal.applicationId||"Not selected"}</div><div className="divider"/><button className="btn primary" disabled={!portal.applicationId} onClick={()=>void createKey()}>Create full developer API key</button><p className="muted">The plaintext key is returned once and stored only in sessionStorage for this browser tab.</p></div></Card>
    </div>
    {secret&&<Card title="New API key — copy now"><div className="cardBody"><div className="secret">{secret}</div><div className="inline" style={{marginTop:10}}><button className="btn" onClick={()=>navigator.clipboard.writeText(secret)}>Copy</button><button className="btn" onClick={()=>setSecret("")}>Hide</button></div></div></Card>}
    <Card title="Applications">{apps.length===0?<Empty/>:<div className="tableWrap"><table><thead><tr><th>Name</th><th>Slug</th><th>Status</th><th>ID</th><th></th></tr></thead><tbody>{apps.map(a=><tr key={a.id}><td><strong>{a.name}</strong></td><td>{a.slug}</td><td><StatusPill value={a.status}/></td><td className="mono">{a.id}</td><td><div className="inline"><button className="btn small primary" onClick={()=>portal.setApplicationId(a.id)}>Use</button>{a.status==="ACTIVE"?<button className="btn small danger" onClick={()=>void setStatus(a.id,"DISABLED")}>Disable</button>:<button className="btn small" onClick={()=>void setStatus(a.id,"ACTIVE")}>Activate</button>}</div></td></tr>)}</tbody></table></div>}</Card>
    <div className="grid grid2">
      <Card title="API keys" actions={<button className="btn small" onClick={()=>void loadAppDetail()}>Refresh</button>}>{keys.length===0?<Empty/>:<div className="tableWrap"><table><thead><tr><th>Name</th><th>Prefix</th><th>Scopes</th><th>Status</th><th></th></tr></thead><tbody>{keys.map(k=><tr key={k.id}><td>{k.name}</td><td className="mono">{k.prefix}</td><td>{(k.scopes||[]).length}</td><td><StatusPill value={k.revoked_at?"REVOKED":"ACTIVE"}/></td><td>{!k.revoked_at&&<button className="btn small danger" onClick={()=>void revoke(k.id)}>Revoke</button>}</td></tr>)}</tbody></table></div>}</Card>
      <Card title="Authentication policy"><CodeBlock value={policy||{message:"Select an application"}}/></Card>
    </div>
  </div>;
}





