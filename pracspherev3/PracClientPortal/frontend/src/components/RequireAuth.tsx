import { Spin } from "antd";
import { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth";

export default function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading, loginPath } = useAuth();
  const loc = useLocation();
  if (loading) return <div style={{ padding: 48, textAlign: "center" }}><Spin /></div>;
  if (!user) return <Navigate to={`${loginPath}?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  return <>{children}</>;
}
