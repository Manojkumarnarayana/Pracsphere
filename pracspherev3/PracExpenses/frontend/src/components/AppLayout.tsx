import { BookOutlined, HomeOutlined, PlusOutlined, TableOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { atLeast, LEVELS, useAuth } from "../auth";
import { APP_KEY, APP_NAME } from "../config";
import { useExpenses } from "../expenses/api";
import ExpenseForm from "../expenses/ExpenseForm";
import type { Expense } from "../expenses/types";
import { OpenExpense } from "../pages/opener";
import { AppShell, personName, type AppTile, type Command, type LinkRenderer, type NavItem as ShellNavItem } from "./shell";

export interface NavItem {
  path: string;
  label: string;
  icon?: ReactNode;
  minLevel?: (typeof LEVELS)[number];
  /** Second-level pages; the group opens in the sidebar. */
  children?: { path: string; label: string; minLevel?: (typeof LEVELS)[number] }[];
  /** Section heading drawn above the first item of a section ("My Expenses", "Petty Cash", "Configuration"). */
  section?: string;
}

interface Launcher { available: boolean; tiles: AppTile[]; hub_url: string | null }

const renderLink: LinkRenderer = ({ href, children, ...rest }) => (
  <Link to={href} {...rest}>
    {children}
  </Link>
);

const matches = (pathname: string, path: string) => pathname === path || (path !== "/" && pathname.startsWith(path + "/"));

/** Authenticated shell: the PracSphere AppShell (pracappsdesign) with this app's nav, the app grid, Ctrl + K and the expense form. */
export default function AppLayout({ nav }: { nav: NavItem[] }) {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const launcher = useQuery({ queryKey: ["launcher"], queryFn: () => api<Launcher>("/launcher"), staleTime: 5 * 60_000, enabled: !!user });
  const manager = atLeast(user, "manager");
  const all = useExpenses("all", manager).data ?? [];
  const mine = useExpenses("mine").data ?? [];
  const toApprove = useExpenses("to_approve", !!user && user.level !== "viewer").data ?? []; // assigned approvers below manager see these too
  const [opened, setOpened] = useState<{ id: string | null; receipt?: File } | null>(null);
  const open = (e: Expense | "new", receipt?: File) => setOpened({ id: e === "new" ? null : e.id, receipt });
  const current = opened?.id ? [...all, ...mine, ...toApprove].find((x) => x.id === opened.id) ?? null : null;
  const waiting = toApprove.length;

  const items: ShellNavItem[] = nav
    .filter((n) => atLeast(user, n.minLevel || "viewer") || (n.path === "/process" && toApprove.length > 0))
    .map((n) => {
      const kids = n.children?.filter((c) => atLeast(user, c.minLevel || "viewer"));
      return { key: n.path, label: n.path === "/process" && waiting ? `${n.label} (${waiting})` : n.label, icon: n.icon ?? <HomeOutlined />,
        href: kids?.[0]?.path ?? n.path, children: kids?.map((c) => ({ key: c.path, label: c.label, href: c.path })), section: n.section };
    });
  const byDepth = (a: string, b: string) => b.length - a.length;
  const active = nav.filter((n) => matches(pathname, n.path) || n.children?.some((c) => matches(pathname, c.path))).sort((a, b) => byDepth(a.path, b.path))[0];
  const activeChild = active?.children?.filter((c) => matches(pathname, c.path)).sort((a, b) => byDepth(a.path, b.path))[0];

  // Ctrl + K: New expense, then every expense the person can open (by number, description or employee).
  const commands: Command[] = [
    ...(atLeast(user, "member") ? [{ key: "new", group: "Expenses", title: "New expense", description: "Record an expense", icon: <PlusOutlined />, run: () => open("new") },
      { key: "sheet", group: "Expenses", title: "Add multiple expenses", description: "Expense Sheet: enter many like Excel", icon: <TableOutlined />, run: () => navigate("/sheet") }] : []),
    { key: "petty-cash", group: "Petty Cash", title: "Petty cash books", description: "Cash in, cash out and balance of each cash box", icon: <BookOutlined />, run: () => navigate("/petty-cash") },
    { key: "petty-cash-reports", group: "Petty Cash", title: "Petty cash reports", description: "Opening, in, out, closing; by head, party and mode", icon: <BookOutlined />, run: () => navigate("/petty-cash/reports") },
    ...(manager ? all : mine).slice(0, 300).map((x) => ({ key: x.id, group: "Expenses", title: `${x.number} · ${x.title}`, description: `${x.employee_name} · ${x.status}`,
      keywords: `${x.number} ${x.title} ${x.employee_name} ${x.category_name}`, run: () => open(x) })),
  ];

  return (
    <OpenExpense.Provider value={open}>
      <AppShell
        appKey={APP_KEY}
        appName={APP_NAME}
        homeHref="/"
        nav={items}
        activeKey={active?.path}
        activeChildKey={activeChild?.path}
        renderLink={renderLink}
        onNavigate={(href) => navigate(href)}
        searchPlaceholder="Search expenses, pages and apps..."
        commands={commands}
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
        <div className="pr-page">
          <Outlet />
        </div>
      </AppShell>
      {opened && <ExpenseForm key={(opened.id ?? "new") + (current?.status ?? "")} expense={current} receipt={opened.receipt} onClose={() => setOpened(null)} />}
    </OpenExpense.Provider>
  );
}
