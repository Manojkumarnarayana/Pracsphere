import { CheckCircleFilled, EditOutlined, FileTextOutlined, HomeOutlined, PlusOutlined, SearchOutlined } from "@ant-design/icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Select } from "antd";
import { useEffect, type ReactNode } from "react";
import { Link, Outlet, useLocation, useMatch, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { atLeast, LEVELS, useAuth } from "../auth";
import { APP_KEY, APP_NAME } from "../config";
import { createArticle, useTree } from "../knowledge/api";
import { SECTION_LABEL } from "../knowledge/types";
import { kindIcon, lKeys, useCourse, useCourses, useNotices, useReviews } from "../learning/api";
import { canonicalCoursePath, courseHref, lessonHref } from "../learning/links";
import { CourseStatusTag } from "../learning/status";
import { OPEN_KB_SEARCH } from "../pages/KnowledgePage";
import { StatusTag } from "./ui";
import { AppShell, personName, type AppTile, type Command, type LinkRenderer, type NavItem as ShellNavItem, type WorkspaceConfig } from "./shell";

export interface NavItem {
  path: string;
  label: string;
  icon?: ReactNode;
  minLevel?: (typeof LEVELS)[number];
  /** Other paths that belong to this item (Knowledge: /articles, /trash). */
  also?: string[];
  /** Second-level pages; the group opens in the sidebar. */
  children?: { path: string; label: string }[];
  /** Small heading above the item (e.g. "Manage"). */
  section?: string;
}

interface Launcher { available: boolean; tiles: AppTile[]; hub_url: string | null }

const renderLink: LinkRenderer = ({ href, children, ...rest }) => (
  <Link to={href} {...rest}>
    {children}
  </Link>
);

const matches = (pathname: string, path: string) => pathname === path || (path !== "/" && pathname.startsWith(path + "/"));

/**
 * Course workspace (as the record workspace of PracROC and PracCMA): opening a course goes to /courses/<link name>/...; the
 * sidebar becomes the course's contents (open in any order, done ones ticked), the header shows the course with
 * Switch, Focus and Exit.
 */
function useCourseWorkspace(pathname: string, navigate: (to: string, opts?: { replace?: boolean }) => void): WorkspaceConfig | undefined {
  const match = useMatch("/courses/:id/*");
  const { search } = useLocation();
  const id = match?.params.id;
  const rest = match?.params["*"] ?? "";
  const detail = useCourse(id);
  const all = useCourses();
  const qc = useQueryClient();
  const c = detail.data;
  // Readable links: a course opened by its id (an old link, a link from another screen) shows its link name in the
  // address bar. Content pages swap their whole address themselves (LessonPage).
  const canonical = c && ["", "edit", "certificate"].includes(rest) ? canonicalCoursePath(pathname, search, c) : null;
  useEffect(() => {
    if (!canonical || !c) return;
    qc.setQueryData(lKeys.course(c.slug), c); // the page under the new address shows at once, no second load
    navigate(canonical, { replace: true });
  }, [canonical, c, qc, navigate]);
  if (!id) return undefined;
  const cref = c ? c.slug || c.id : id;
  const base = courseHref(cref);
  const nav: ShellNavItem[] = [{ key: base, label: "Overview", icon: <HomeOutlined />, href: base }];
  for (const s of c?.outline ?? []) {
    s.lessons.filter((l) => l.published || c?.can_edit).forEach((l, i) => nav.push({
      key: lessonHref(cref, l), label: l.title, href: lessonHref(cref, l),
      icon: l.done ? <CheckCircleFilled style={{ color: "var(--pr-green)" }} /> : kindIcon(l.kind),
      section: i === 0 && s.section_id ? s.title : undefined,
    }));
  }
  if (c?.can_edit) nav.push({ key: `${base}/edit`, label: "Edit course", icon: <EditOutlined />, href: `${base}/edit`, section: "Manage" });
  const active = nav.filter((n) => pathname === n.key || pathname.startsWith(n.key + "/")).sort((a, b) => b.key.length - a.key.length)[0];
  const courses = (all.data?.courses ?? []).filter((x) => x.enrolled || all.data?.can_edit);
  return {
    title: c?.title ?? "Loading...",
    meta: c ? (c.enrolled ? `${c.done} / ${c.lessons} done` : `${c.lessons} contents`) : undefined,
    status: c ? (!c.published ? <StatusTag status="draft">Draft</StatusTag> : c.enrolled ? <CourseStatusTag status={c.status} /> : undefined) : undefined,
    homeHref: base,
    nav,
    activeKey: active?.key,
    switcher: courses.length > 1 ? (
      <Select size="small" style={{ width: 240 }} value={c?.id ?? id} showSearch optionFilterProp="label" aria-label="Switch course"
        options={courses.map((x) => ({ value: x.id, label: x.title }))}
        onChange={(v) => navigate(courseHref(courses.find((x) => x.id === v) ?? v))} />
    ) : undefined,
    exitLabel: "All courses",
    onExit: () => navigate("/courses"),
  };
}

/** Authenticated shell: the PracSphere AppShell (pracappsdesign) with this app's nav, the app grid and the account menu. */
export default function AppLayout({ nav }: { nav: NavItem[] }) {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const launcher = useQuery({ queryKey: ["launcher"], queryFn: () => api<Launcher>("/launcher"), staleTime: 5 * 60_000, enabled: !!user });
  const tree = useTree();
  // Counts beside "My learning" (unread notices) and "Reviews" (awaiting my review)
  const reviews = useReviews("pending");
  const notices = useNotices();
  const counts: Record<string, number> = { "/reviews": reviews.data?.pending ?? 0, "/learning": notices.data?.unread ?? 0 };

  const items: ShellNavItem[] = nav
    .filter((n) => atLeast(user, n.minLevel || "viewer"))
    .map((n) => ({
      key: n.path,
      label: counts[n.path] ? `${n.label} (${counts[n.path]})` : n.label,
      section: n.section,
      icon: n.icon ?? <HomeOutlined />,
      href: n.children?.[0]?.path ?? n.path,
      children: n.children?.map((c) => ({ key: c.path, label: c.label, href: c.path })),
    }));
  // Longest matching path wins, so "/" never shadows a deeper page.
  const byDepth = (a: string, b: string) => b.length - a.length;
  const active = nav
    .filter((n) => matches(pathname, n.path) || n.also?.some((p) => matches(pathname, p)) || n.children?.some((c) => matches(pathname, c.path)))
    .sort((a, b) => byDepth(a.path, b.path))[0];
  const activeChild = active?.children?.filter((c) => matches(pathname, c.path)).sort((a, b) => byDepth(a.path, b.path))[0];

  const workspace = useCourseWorkspace(pathname, navigate);
  const inKnowledge = pathname === "/" || pathname.startsWith("/articles/");

  // Ctrl + K: actions, then every article the person can open (as Odoo's "?" article search).
  const commands: Command[] = [
    { key: "kb-search", group: "Knowledge", title: "Search articles", description: "Search titles and text", icon: <SearchOutlined />,
      run: () => (inKnowledge ? window.dispatchEvent(new Event(OPEN_KB_SEARCH)) : (navigate("/"), setTimeout(() => window.dispatchEvent(new Event(OPEN_KB_SEARCH)), 300))) },
    ...(atLeast(user, "member") ? [{ key: "kb-new", group: "Knowledge", title: "New article", description: "A private article", icon: <PlusOutlined />,
      run: () => void createArticle({ section: "private" }).then((a) => { void tree.refetch(); navigate(`/articles/${a.id}`); }) }] : []),
    ...(tree.data?.nodes ?? []).map((n) => ({
      key: `kb-${n.id}`, group: "Articles", title: `${n.icon || "📄"} ${n.title || "Untitled"}`, description: SECTION_LABEL[n.section], icon: <FileTextOutlined />,
      href: `/articles/${n.id}`, keywords: n.title,
    })),
  ];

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
      searchPlaceholder="Search articles, pages and apps..."
      commands={commands}
      onSearch={() => (inKnowledge ? window.dispatchEvent(new Event(OPEN_KB_SEARCH)) : navigate("/"))}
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
      workspace={workspace}
    >
      <div className="pr-page">
        <Outlet />
      </div>
    </AppShell>
  );
}
