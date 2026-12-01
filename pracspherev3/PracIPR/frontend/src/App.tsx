import { CalendarOutlined, CopyrightOutlined, DashboardOutlined, EyeOutlined, HistoryOutlined, SafetyCertificateOutlined, SnippetsOutlined } from "@ant-design/icons";
import { Result } from "antd";
import { Link, Route, Routes } from "react-router-dom";
import AppLayout, { NavItem } from "./components/AppLayout";
import { AccountSettingsPage, ProfilePage } from "./pages/Account";
import RequireAuth from "./components/RequireAuth";
import { WorkDetail, WorkPage } from "./components/Work";
import AuditLogPage from "./pages/AuditLog";
import Home from "./pages/Home";
import { MatterDetail, Matters, Renewals, TrademarkDetail, Trademarks, Watch } from "./pages/Ip";
import Login from "./pages/Login";
import PartyView from "./pages/PartyView";

const NAV: NavItem[] = [
  { path: "/", label: "Overview", icon: <DashboardOutlined /> },
  { path: "/trademarks", label: "Trademarks", icon: <SafetyCertificateOutlined /> },
  { path: "/matters", label: "Patents, designs, ©", icon: <CopyrightOutlined /> },
  { path: "/work", label: "Work", icon: <SnippetsOutlined /> },
  { path: "/deadlines", label: "Deadlines", icon: <CalendarOutlined /> },
  { path: "/watch", label: "Journal watch", icon: <EyeOutlined /> },
  { path: "/admin/audit-log", label: "Audit log", icon: <HistoryOutlined />, minLevel: "admin" },
];

const subjectLink = (w: { subject_type: string; subject_id: string | null }) =>
  !w.subject_id ? null : w.subject_type === "trademark" ? `/trademarks/${w.subject_id}` : w.subject_type === "ip_matter" ? `/matters/${w.subject_id}` : null;

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth><AppLayout nav={NAV} /></RequireAuth>}>
        <Route path="account" element={<ProfilePage />} />
        <Route path="account/settings" element={<AccountSettingsPage />} />
        <Route index element={<Home />} />
        <Route path="trademarks" element={<Trademarks />} />
        <Route path="trademarks/:id" element={<TrademarkDetail />} />
        <Route path="matters" element={<Matters />} />
        <Route path="matters/:id" element={<MatterDetail />} />
        <Route path="work" element={<WorkPage title="Work" sub="Searches, filings, replies, hearings and renewals: each one a checklist, steps in any order" />} />
        <Route path="work/:id" element={<WorkDetail subjectLink={subjectLink} />} />
        <Route path="deadlines" element={<Renewals />} />
        <Route path="watch" element={<Watch />} />
        <Route path="parties/:partyId" element={<PartyView />} />
        <Route path="admin/audit-log" element={<AuditLogPage />} />
        <Route path="*" element={<Result status="404" title="Not found" extra={<Link to="/">Back to the overview</Link>} />} />
      </Route>
    </Routes>
  );
}
