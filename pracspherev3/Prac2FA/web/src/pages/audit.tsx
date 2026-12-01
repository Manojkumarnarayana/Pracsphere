
import { useEffect, useState } from "react";
import { adminFetch } from "../lib/api";
import { usePortal } from "../components/portal-context";
import { Card, CodeBlock, Empty, Notice } from "../components/ui";

export default function AuditPage(){
 const p=usePortal();const[items,setItems]=useState<any[]>([]);const[verify,setVerify]=useState<any>(null);const[detail,setDetail]=useState<any>(null);const[error,setError]=useState("");
 async function load(){const q=new URLSearchParams({limit:"100",offset:"0"});if(p.applicationId)q.set("application_id",p.applicationId);const d=await adminFetch<any>(`audit-logs?${q}`);setItems(d.items||[]);}
 async function verifyChain(){if(!p.tenantId)return;setVerify(await adminFetch(`tenants/${p.tenantId}/audit-chain/verify`));}
 async function inspect(id:string){try{setDetail(await adminFetch(`audit-logs/${id}`));}catch(e){setError(e instanceof Error?e.message:String(e));}}
 useEffect(()=>{void load().catch(e=>setError(e.message));},[p.applicationId]);
 return <div className="stack"><div className="pageTitle"><div><span className="eyebrow">Evidence</span><h1>Audit trail</h1><p>Tamper-evident administrative and authentication event history.</p></div><button className="btn" disabled={!p.tenantId} onClick={()=>void verifyChain()}>Verify tenant hash chain</button></div>{error&&<Notice tone="danger">{error}</Notice>}{verify&&<Card title="Hash-chain verification"><CodeBlock value={verify}/></Card>}
 {detail&&<Card title="Audit event detail" actions={<button className="btn small" onClick={()=>setDetail(null)}>Close</button>}><CodeBlock value={detail}/></Card>}
 <Card title="Audit events" actions={<button className="btn small" onClick={()=>void load()}>Refresh</button>}>{items.length===0?<Empty/>:<div className="tableWrap"><table><thead><tr><th>Time</th><th>Event</th><th>Result</th><th>Actor</th><th>Request</th><th>ID</th><th></th></tr></thead><tbody>{items.map(e=><tr key={e.id}><td>{new Date(e.created_at).toLocaleString()}</td><td><strong>{e.event_type}</strong></td><td>{e.result}</td><td>{e.actor_type||"—"}</td><td className="mono">{e.request_id||"—"}</td><td className="mono">{e.id}</td><td><button className="btn small" onClick={()=>void inspect(e.id)}>Details</button></td></tr>)}</tbody></table></div>}</Card></div>;
}
