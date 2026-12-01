import { HomeOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { keys, useLiveUpdates, type Me } from "../api/chat";
import { atLeast, LEVELS, useAuth } from "../auth";
import { APP_KEY, APP_NAME } from "../config";
import { AppShell, personName, type AppTile, type LinkRenderer, type NavItem as ShellNavItem } from "./shell";

export interface NavItem {
  path: string;
  label: string;
  icon?: ReactNode;
  minLevel?: (typeof LEVELS)[number];
  /** Second-level pages; the group opens in the sidebar. */
  children?: { path: string; label: string }[];
  /** Other path prefixes that make this item active (e.g. /c for Chats). */
  also?: string[];
}

interface Launcher { available: boolean; tiles: AppTile[]; hub_url: string | null }

const renderLink: LinkRenderer = ({ href, children, ...rest }) => (
  <Link to={href} {...rest}>
    {children}
  </Link>
);

const matches = (pathname: string, path: string) => pathname === path || (path !== "/" && pathname.startsWith(path + "/"));

/** Authenticated shell: the PracSphere AppShell (pracappsdesign) with this app's nav, the app grid and the account menu. */
export default function AppLayout({ nav }: { nav: NavItem[] }) {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const launcher = useQuery({ queryKey: ["launcher"], queryFn: () => api<Launcher>("/launcher"), staleTime: 5 * 60_000, enabled: !!user });
  const me = useQuery({ queryKey: keys.me, queryFn: () => api<Me>("/me"), enabled: !!user });
  useLiveUpdates(!!user);
  const full = pathname === "/" || pathname.startsWith("/c/");
  const unread = me.data?.badges.unread_conversations ?? 0;
  useEffect(() => { document.title = unread ? `(${unread}) ${APP_NAME}` : APP_NAME; }, [unread]);

  const items: ShellNavItem[] = nav
    .filter((n) => atLeast(user, n.minLevel || "viewer"))
    .map((n) => ({
      key: n.path,
      label: n.path === "/" && unread ? `${n.label} (${unread})` : n.label,
      icon: n.icon ?? <HomeOutlined />,
      href: n.children?.[0]?.path ?? n.path,
      children: n.children?.map((c) => ({ key: c.path, label: c.label, href: c.path })),
    }));
  // Longest matching path wins, so "/" never shadows a deeper page.
  const byDepth = (a: string, b: string) => b.length - a.length;
  const active = nav
    .filter((n) => matches(pathname, n.path) || n.also?.some((a) => matches(pathname, a)) || n.children?.some((c) => matches(pathname, c.path)))
    .sort((a, b) => byDepth(a.path, b.path))[0];
  const activeChild = active?.children?.filter((c) => matches(pathname, c.path)).sort((a, b) => byDepth(a.path, b.path))[0];

  return (
    <AppShell
      appKey={APP_KEY}
      appName={APP_NAME}
      homeHref="/"
      nav={items}
      activeKey={active?.path}
      activeChildKey={activeChild?.path}
      renderLink={renderLink}
      onNavigate={(href) => navigate(href)}
      searchPlaceholder={`Search ${APP_NAME}...`}
      onSearch={(q) => navigate(`/search?q=${encodeURIComponent(q)}`)}
      commands={[
        { key: "new-channel", group: "PracChat", title: "Browse or create channels", href: "/channels" },
        { key: "mentions", group: "PracChat", title: "Mentions and replies", href: "/mentions" },
        { key: "starred", group: "PracChat", title: "Starred messages", href: "/starred" },
        { key: "search", group: "PracChat", title: "Search messages", href: "/search" },
        { key: "meet", group: "PracChat", title: "Schedule a meeting", href: "/calendar" },
        { key: "reminders", group: "PracChat", title: "Reminders and scheduled messages", href: "/reminders" },
      ]}
      notifications={{ count: me.data?.badges.mentions ?? 0, onClick: () => navigate("/mentions") }}
      apps={{
        tiles: launcher.data?.tiles,
        loading: launcher.isLoading,
        error: launcher.isError || launcher.data?.available === false,
        onRetry: () => void launcher.refetch(),
        hubUrl: launcher.data?.hub_url ?? undefined,
      }}
      user={user ? { name: personName(user), email: user.email, role: user.level[0].toUpperCase() + user.level.slice(1) } : undefined}
      onProfile={() => navigate("/account")}
      onAccountSettings={() => navigate("/account/settings")}
      onSignOut={() => void logout()}
    >
      {full ? <div className="pc-full"><Outlet /></div> : <div className="pr-page"><Outlet /></div>}
    </AppShell>
  );
}
