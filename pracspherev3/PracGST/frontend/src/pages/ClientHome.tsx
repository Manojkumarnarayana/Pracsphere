import { Link } from "react-router-dom";
import { useWork } from "../ctx";
import { workspaceGroups } from "../nav";
import { Badge, Card, inr } from "../ui";
import Dashboard from "./Dashboard";
import { REG_LABEL } from "./shared";

/** /workspace: the open client at a glance (2026-11-13): registration details, the client's dashboard, then every
 * client screen as a tile, grouped as in the workspace sidebar. */
export default function ClientHome() {
  const { taxpayer: t } = useWork();
  if (!t) return null;
  return (
    <>
      <Card title={t.trade_name || t.legal_name}>
        <div className="row wrap gap">
          <span className="mono">{t.gstin}</span>
          <Badge tone={t.registration_type === "regular" ? "blue" : "amber"}>{REG_LABEL[t.registration_type] ?? t.registration_type}</Badge>
          <Badge>{t.filing_frequency}</Badge>
          {!t.is_active && <Badge tone="red">Disabled</Badge>}
          {t.is_ecom_operator && <Badge>E-commerce operator</Badge>}
          {t.is_tds_deductor && <Badge>GST TDS deductor</Badge>}
          {t.is_isd && <Badge>ISD</Badge>}
          {t.party_id ? <Badge tone="green">Linked to PracHub</Badge> : <Badge>Not linked to PracHub</Badge>}
        </div>
        <div className="muted small" style={{ marginTop: 8 }}>
          {t.legal_name} · PAN {t.pan} · {t.state_code} {t.state_name || ""} · Turnover (previous FY) Rs {inr(t.aggregate_turnover)}
          {t.email ? ` · ${t.email}` : ""}{t.phone ? ` · ${t.phone}` : ""}
        </div>
      </Card>
      <Dashboard />
      {workspaceGroups().map((g) => (
        <section key={g.key} className="tile-group" data-group={g.key}>
          <h2 className="tile-group-head"><b>{g.label}</b> <span className="muted">{g.blurb}</span> <span className="tile-count">{g.items.length}</span></h2>
          <div className="tiles">
            {g.items.map((i) => <Link key={i.to} to={i.to} className="tile"><span className="tile-title">{i.label}</span><span className="tile-desc">{i.desc}</span></Link>)}
          </div>
        </section>
      ))}
    </>
  );
}
