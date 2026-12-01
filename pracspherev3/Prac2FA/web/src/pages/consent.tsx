
import { useEffect, useMemo, useState } from "react";

function readFragment() {
  if (typeof window === "undefined") return { requestId: "", token: "" };
  const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  return {
    requestId: params.get("request") || sessionStorage.getItem("prac2fa.consent.request") || "",
    token: params.get("token") || sessionStorage.getItem("prac2fa.consent.token") || "",
  };
}

async function consentFetch(path: string, token: string, init?: RequestInit) {
  const response = await fetch(`/api/consent/${path.replace(/^\//, "")}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Consent ${token}`,
      ...(init?.headers || {}),
    },
  });
  const text = await response.text();
  let body: any = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = text; }
  if (!response.ok) throw new Error(body?.error?.message || body?.message || `HTTP ${response.status}`);
  return body;
}

export default function ConsentPage() {
  const [requestId, setRequestId] = useState("");
  const [token, setToken] = useState("");
  const [view, setView] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const parsed = readFragment();
    if (parsed.requestId && parsed.token) {
      sessionStorage.setItem("prac2fa.consent.request", parsed.requestId);
      sessionStorage.setItem("prac2fa.consent.token", parsed.token);
      history.replaceState(null, "", `${location.pathname}${location.search}`);
      setRequestId(parsed.requestId);
      setToken(parsed.token);
    } else {
      setError("This consent request is missing or has already been cleared.");
    }
  }, []);

  useEffect(() => {
    if (!requestId || !token) return;
    consentFetch(`requests/${requestId}`, token)
      .then(setView)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [requestId, token]);

  const sensitive = useMemo(
    () => (view?.requested_scopes || []).some((x: any) => ["SENSITIVE", "HIGH"].includes(x.sensitivity)),
    [view],
  );

  async function decide(decision: "approve" | "deny") {
    if (!requestId || !token) return;
    setBusy(true);
    setError("");
    try {
      const result = await consentFetch(`requests/${requestId}/${decision}`, token, { method: "POST", body: "{}" });
      sessionStorage.removeItem("prac2fa.consent.request");
      sessionStorage.removeItem("prac2fa.consent.token");
      window.location.assign(result.redirect_url);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }

  return (
    <main style={{minHeight:"100vh",background:"var(--pr-bg)",display:"grid",placeItems:"center",padding:24,fontFamily:"Inter,system-ui,sans-serif"}}>
      <section style={{width:"min(560px,100%)",background:"var(--pr-surface)",border:"1px solid var(--pr-border)",borderRadius:18,padding:26,boxShadow:"var(--pr-shadow-raised)"}}>
        <div style={{width:48,height:48,borderRadius:13,background:"var(--pr-navy)",color:"var(--pr-on-dark)",display:"grid",placeItems:"center",fontWeight:900}}>2F</div>
        <h1 style={{margin:"18px 0 6px",fontSize:26,color:"var(--pr-text)"}}>Authorize application</h1>
        {view && <p style={{margin:0,color:"var(--pr-text-secondary)"}}><strong>{view.client_name}</strong> is requesting permission to access your Prac2FA-authorized identity data.</p>}

        {error && <div style={{marginTop:18,padding:12,borderRadius:10,background:"var(--pr-red-bg)",color:"var(--pr-red-fg)"}}>{error}</div>}

        {!view && !error && <p style={{color:"var(--pr-text-muted)",marginTop:20}}>Loading consent request…</p>}

        {view && <>
          <div style={{marginTop:22,display:"grid",gap:10}}>
            {(view.requested_scopes || []).map((scope:any) => (
              <div key={scope.scope} style={{padding:14,border:"1px solid var(--pr-border)",borderRadius:12,display:"flex",gap:12,justifyContent:"space-between"}}>
                <div>
                  <div style={{fontWeight:800,color:"var(--pr-text)"}}>{scope.display_name || scope.scope}</div>
                  <div style={{color:"var(--pr-text-muted)",fontSize:13,marginTop:3}}>{scope.description || scope.scope}</div>
                </div>
                {scope.sensitivity !== "STANDARD" && <span style={{height:"fit-content",fontSize:10,fontWeight:800,color:scope.sensitivity === "HIGH" ? "var(--pr-red-fg)" : "var(--pr-orange-fg)",background:scope.sensitivity === "HIGH" ? "var(--pr-red-bg)" : "var(--pr-orange-bg)",padding:"5px 8px",borderRadius:99}}>{scope.sensitivity}</span>}
              </div>
            ))}
          </div>

          {sensitive && <p style={{fontSize:12,lineHeight:1.55,color:"var(--pr-orange-fg)",marginTop:14}}>This request includes sensitive permissions. Approve only if you recognize and trust the application.</p>}

          <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:10,marginTop:22}}>
            <button disabled={busy} onClick={()=>void decide("deny")} style={{height:48,borderRadius:10,border:"1px solid var(--pr-border-strong)",background:"var(--pr-surface)",fontWeight:800,color:"var(--pr-text-secondary)",cursor:"pointer"}}>Deny</button>
            <button disabled={busy} onClick={()=>void decide("approve")} style={{height:48,borderRadius:10,border:0,background:"var(--pr-primary)",fontWeight:800,color:"var(--pr-on-dark)",cursor:"pointer"}}>{busy ? "Processing…" : "Allow"}</button>
          </div>
          <p style={{fontSize:11,color:"var(--pr-text-muted)",marginTop:16,lineHeight:1.5}}>Prac2FA never sends the consent browser token to the relying application. The token is short-lived and is removed from the address bar immediately.</p>
        </>}
      </section>
    </main>
  );
}
