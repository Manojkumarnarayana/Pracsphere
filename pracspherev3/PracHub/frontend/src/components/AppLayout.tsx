import { Button, Layout, Menu } from "antd";
import { MenuFoldOutlined, MenuUnfoldOutlined } from "@ant-design/icons";
import { ReactNode, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AccountMenu, personName } from "./shell";
import { atLeast, LEVELS, useAuth } from "../auth";
import { APP_NAME } from "../config";
import NotificationBell from "./NotificationBell";
import GlobalSearch from "./GlobalSearch";

export interface NavItem { path: string; label: string; icon?: ReactNode; minLevel?: (typeof LEVELS)[number] }

export default function AppLayout({ nav }: { nav: NavItem[] }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const loc = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const items = nav.filter((n) => !n.minLevel || atLeast(user, n.minLevel));
  const selected = items.filter((n) => loc.pathname === n.path || (n.path !== "/" && loc.pathname.startsWith(n.path)))
    .sort((a, b) => b.path.length - a.path.length)[0]?.path;
  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Layout.Sider collapsible collapsed={collapsed} trigger={null} breakpoint="lg" onBreakpoint={setCollapsed} width={220}
        theme="dark" className="pr-sider" style={{ borderRight: "1px solid var(--pr-navy-border)" }}>
        <div style={{ height: 56, display: "flex", alignItems: "center", padding: "0 20px", fontWeight: 700, fontSize: 16, whiteSpace: "nowrap", overflow: "hidden", color: "var(--pr-on-dark)", borderBottom: "1px solid var(--pr-navy-border)" }}>
          {collapsed ? APP_NAME.slice(0, 2) : APP_NAME}
        </div>
        <Menu theme="dark" mode="inline" selectedKeys={selected ? [selected] : []} style={{ borderInlineEnd: 0 }}
          items={items.map((n) => ({ key: n.path, icon: n.icon, label: <Link to={n.path}>{n.label}</Link> }))} />
      </Layout.Sider>
      <Layout>
        <Layout.Header style={{ background: "var(--pr-surface)", padding: "0 24px", display: "flex", alignItems: "center", gap: 10, height: 56,
          borderBottom: "1px solid var(--pr-border)" }}>
          <Button type="text" aria-label="Toggle menu" icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />} onClick={() => setCollapsed(!collapsed)} />
          <GlobalSearch />
          <div style={{ flex: 1 }} />
          <NotificationBell />{/* gap1 P1-04 */}
          <AccountMenu
            user={user ? { name: personName(user), email: user.email, role: user.level ? user.level[0].toUpperCase() + user.level.slice(1) : undefined } : { name: "Signed in" }}
            onProfile={() => navigate("/account")}
            onAccountSettings={() => navigate("/account/settings")}
            onSignOut={() => void logout()}
          />
        </Layout.Header>
        <Layout.Content style={{ padding: 20, minWidth: 0 }}>
          <Outlet />
        </Layout.Content>
      </Layout>
    </Layout>
  );
}
