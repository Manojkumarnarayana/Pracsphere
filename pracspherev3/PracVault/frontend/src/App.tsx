import { AccountSettingsPage, ProfilePage } from "./account/AccountPages";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { Spinner } from "./components/ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Clients from "./pages/Clients";
import Explorer from "./pages/Explorer";
import Search from "./pages/Search";
import Requests from "./pages/Requests";
import Shares from "./pages/Shares";
import Trash from "./pages/Trash";
import Retention from "./pages/Retention";
import Audit from "./pages/Audit";
import PortalJobs from "./pages/PortalJobs";
import PublicShare from "./pages/PublicShare";
import Dms from "./pages/Dms";
import DmsTasks from "./pages/DmsTasks";
import DmsReports from "./pages/DmsReports";
import DmsMetaFields from "./pages/DmsMetaFields";

function Protected({ admin }: { admin?: boolean }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <Spinner />;
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname + loc.search }} replace />;
  if (admin && user.role !== "admin") return <Navigate to="/" replace />;
  return <Layout />;
}

export default function App() {
  const { logout } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/s/:token" element={<PublicShare />} />
      <Route element={<Protected />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/account" element={<ProfilePage appName="PracVault" />} />
        <Route path="/account/settings" element={<AccountSettingsPage onSignOut={() => void logout()} />} />
        <Route path="/dms" element={<Dms />} />
        <Route path="/dms/tasks" element={<DmsTasks />} />
        <Route path="/dms/reports" element={<DmsReports />} />
        <Route path="/dms/metadata" element={<DmsMetaFields />} />
        <Route path="/clients" element={<Clients />} />
        <Route path="/clients/:clientId" element={<Explorer />} />
        <Route path="/search" element={<Search />} />
        <Route path="/requests" element={<Requests />} />
        <Route path="/portal-jobs" element={<PortalJobs />} />
        <Route path="/shares" element={<Shares />} />
        <Route path="/trash" element={<Trash />} />
        <Route path="/retention" element={<Retention />} />
      </Route>
      <Route element={<Protected admin />}>
        <Route path="/audit" element={<Audit />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
