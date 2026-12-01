import { useEffect, useState } from "react";

async function call(path:string, init?:RequestInit){
  const r=await fetch(`/api/admin-access/${path}`,{...init,headers:{"Content-Type":"application/json","X-Prac2FA-Portal":"1",...(init?.headers||{})}});
  const text=await r.text(); let body:any=null; try{body=text?JSON.parse(text):null}catch{body=text}
  if(!r.ok) throw new Error(body?.error?.message||`HTTP ${r.status}`); return body;
}

export default function AdminAccessPage(){
  const [invitation,setInvitation]=useState(""); const [token,setToken]=useState("");
  const [challenge,setChallenge]=useState(""); const [membership,setMembership]=useState("");
  const [view,setView]=useState<any>(null); const [error,setError]=useState("");

  useEffect(()=>{
    const p=new URLSearchParams(location.hash.replace(/^#/,""));
    const i=p.get("invitation")||"", t=p.get("token")||"";
    if(i&&t){setInvitation(i);setToken(t);history.replaceState({},"","/admin-access");
      call(`invitations/${i}`,{headers:{Authorization:`Invitation ${t}`}}).then(setView).catch(e=>setError(e.message));
    }
  },[]);

  async function accept(){
    try{setError("");const r=await call(`invitations/${invitation}/accept`,{method:"POST",body:JSON.stringify({invitation_token:token,challenge_id:challenge})});setView(r.membership);location.assign("/dashboard");}
    catch(e){setError(e instanceof Error?e.message:String(e))}
  }
  async function login(){
    try{setError("");await call("login",{method:"POST",body:JSON.stringify({membership_id:membership,challenge_id:challenge})});location.assign("/dashboard");}
    catch(e){setError(e instanceof Error?e.message:String(e))}
  }

  return <main style={{minHeight:"100vh",display:"grid",placeItems:"center",background:"var(--pr-bg)",padding:24}}>
    <div style={{width:"100%",maxWidth:560,background:"var(--pr-surface)",padding:28,borderRadius:18,border:"1px solid var(--pr-border)"}}>
      <h1 style={{marginTop:0}}>Prac2FA Admin Access</h1>
      <p style={{color:"var(--pr-text-muted)"}}>Delegated administrator access requires a fresh approved Prac2FA MFA challenge.</p>
      {error&&<div style={{background:"var(--pr-red-bg)",color:"var(--pr-red-fg)",padding:12,borderRadius:10}}>{error}</div>}
      {view&&<pre style={{background:"var(--pr-surface-muted)",padding:12,borderRadius:10,overflow:"auto"}}>{JSON.stringify(view,null,2)}</pre>}
      {invitation&&token?<div>
        <label>Approved challenge ID</label><input style={{width:"100%",padding:12,margin:"8px 0 12px"}} value={challenge} onChange={e=>setChallenge(e.target.value)}/>
        <button style={{width:"100%",padding:13,background:"var(--pr-primary)",color:"var(--pr-on-dark)",border:0,borderRadius:10,fontWeight:800}} onClick={()=>void accept()}>Accept invitation</button>
      </div>:<div>
        <label>Membership ID</label><input style={{width:"100%",padding:12,margin:"8px 0"}} value={membership} onChange={e=>setMembership(e.target.value)}/>
        <label>Approved challenge ID</label><input style={{width:"100%",padding:12,margin:"8px 0 12px"}} value={challenge} onChange={e=>setChallenge(e.target.value)}/>
        <button style={{width:"100%",padding:13,background:"var(--pr-primary)",color:"var(--pr-on-dark)",border:0,borderRadius:10,fontWeight:800}} onClick={()=>void login()}>Sign in as administrator</button>
      </div>}
    </div>
  </main>
}
