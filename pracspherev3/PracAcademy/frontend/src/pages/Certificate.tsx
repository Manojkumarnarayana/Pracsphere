/** Certificate of completion, printable (browser Print / Save as PDF). */
import { PrinterOutlined, TrophyOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Button } from "antd";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import { fmtDate, fmtMinutes } from "../common";
import PageContainer from "../components/layout/PageContainer";
import { ErrorState, LoadingState, PageHeader, SectionCard, errorStatus } from "../components/ui";
import "../knowledge/knowledge.css";
import "../learning/learning.css";

interface Cert { course_title: string; user_name: string; completed_at: string; number: string; responsible_name: string; duration_min: number }

export default function Certificate() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const who = params.get("user");
  const navigate = useNavigate();
  const q = useQuery({ queryKey: ["lr", "cert", id, who], queryFn: () => api<Cert>(`/learning/courses/${id}/certificate${who ? `?user_id=${encodeURIComponent(who)}` : ""}`) });
  if (q.isLoading) return <PageContainer width="article"><LoadingState rows={6} /></PageContainer>;
  if (q.isError || !q.data) return <PageContainer width="article"><SectionCard><ErrorState resource="certificate" title={(q.error as Error)?.message} status={errorStatus(q.error)} actions={<Button onClick={() => navigate(`/courses/${id}`)}>Back to the course</Button>} /></SectionCard></PageContainer>;
  const c = q.data;
  return (
    <PageContainer width="article">
      <div className="lr-print-hide">
        <PageHeader breadcrumbs={[{ label: "Courses", to: "/courses" }, { label: c.course_title, to: `/courses/${id}` }, { label: "Certificate" }]}
          title="Certificate" actions={<Button type="primary" icon={<PrinterOutlined />} onClick={() => window.print()}>Print or save as PDF</Button>} />
      </div>
      <div className="lr-cert">
        <TrophyOutlined className="lr-cert__icon" />
        <div className="lr-cert__kicker">Certificate of completion</div>
        <div className="lr-cert__intro">This is to certify that</div>
        <div className="lr-cert__name">{c.user_name}</div>
        <div className="lr-cert__intro">has completed the course</div>
        <div className="lr-cert__course">{c.course_title}</div>
        <div className="lr-cert__meta">
          <span>Completed on {fmtDate(c.completed_at)}</span>
          {c.duration_min > 0 && <span>{fmtMinutes(c.duration_min)} of learning</span>}
        </div>
        <div className="lr-cert__foot">
          <div><div className="lr-cert__line" />{c.responsible_name || "Course responsible"}</div>
          <div className="lr-cert__no">Certificate no. {c.number}</div>
        </div>
      </div>
    </PageContainer>
  );
}
