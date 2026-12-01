import { AppstoreOutlined, ArrowLeftOutlined } from "@ant-design/icons";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import type { AppGridProps } from "./AppGrid";
import CommandPalette from "./CommandPalette";
import Sidebar, { type SidebarProps } from "./Sidebar";
import Topbar, { WorkspaceHeader, type TopbarProps } from "./Topbar";
import { appIcon } from "./appIcons";
import type { Command, LinkRenderer, NavItem, WorkspaceConfig } from "./types";

export interface AppShellProps {
    appKey: string;
    appName: string;
    logo?: ReactNode;
    homeHref?: string;
    nav: NavItem[];
    activeKey?: string;
    activeChildKey?: string;
    /** Your router's link (e.g. react-router `Link`); defaults to <a href>. */
    renderLink?: LinkRenderer;
    /** Programmatic navigation (palette, collapsed groups); defaults to `location.assign`. */
    onNavigate?: (href: string) => void;

    /** Top bar. */
    searchPlaceholder?: string;
    /** App commands for the palette, e.g. "New client"; pages and apps are added automatically. */
    commands?: Command[];
    /** Free text with no command match (e.g. go to the app's search page). */
    onSearch?: (query: string) => void;
    topbarExtra?: ReactNode;
    apps?: Omit<AppGridProps, "variant" | "onNavigate">;
    notifications?: TopbarProps["notifications"];
    help?: TopbarProps["help"];
    user?: TopbarProps["user"];
    /** Account menu: "My profile" and "Account settings" (standard items; DESIGN.md section 4.3). */
    onProfile?: () => void;
    onAccountSettings?: () => void;
    userMenu?: TopbarProps["userMenu"];
    onSignOut?: () => void;

    /** Sidebar bottom: organisation (tenant) switcher. */
    organisation?: SidebarProps["organisation"];
    /** A record opened full-screen; replaces the sidebar nav and the top bar while set. */
    workspace?: WorkspaceConfig;

    children?: ReactNode;
}

const defaultLink: LinkRenderer = ({ href, children, ...rest }) => (
    <a href={href} {...rest}>
        {children}
    </a>
);

const COLLAPSE_KEY = "pr_sidebar_collapsed";
const readCollapsed = () => {
    try {
        return localStorage.getItem(COLLAPSE_KEY) === "1";
    } catch {
        return false;
    }
};

/**
 * The PracSphere app shell (DESIGN.md section 4): navy sidebar, top bar with Ctrl + K palette and app grid,
 * scrolling content, and an optional record workspace with focus mode. Router-agnostic.
 */
export default function AppShell(p: AppShellProps) {
    const renderLink = p.renderLink ?? defaultLink;
    const navigate = useMemo(() => p.onNavigate ?? ((href: string) => window.location.assign(href)), [p.onNavigate]);
    const [collapsed, setCollapsed] = useState(readCollapsed);
    const [paletteOpen, setPaletteOpen] = useState(false);
    const [focus, setFocus] = useState(false);
    const ws = p.workspace;

    useEffect(() => {
        if (!ws) setFocus(false);
    }, [ws]);

    const toggle = useCallback(() => {
        setCollapsed((c) => {
            try {
                localStorage.setItem(COLLAPSE_KEY, c ? "0" : "1");
            } catch {
                /* per-viewer convenience only */
            }
            return !c;
        });
    }, []);

    useEffect(() => {
        function onKey(e: KeyboardEvent) {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
                e.preventDefault();
                setPaletteOpen((o) => !o);
            } else if (e.key === "Escape" && focus && !paletteOpen) {
                setFocus(false);
            }
        }
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [focus, paletteOpen]);

    const commands = useMemo<Command[]>(() => {
        const navSource = ws ? ws.nav : p.nav;
        const group = ws ? ws.title : "Go to";
        const pages = navSource.flatMap((n) =>
            n.children?.length
                ? n.children.map((c) => ({ key: `nav:${n.key}:${c.key}`, group, title: c.label, description: n.label, icon: n.icon, href: c.href }))
                : [{ key: `nav:${n.key}`, group, title: n.label, icon: n.icon, href: n.href }],
        );
        const exit: Command[] = ws
            ? [{ key: "ws:exit", group, title: ws.exitLabel ?? "Exit", description: "Leave this workspace", icon: <ArrowLeftOutlined />, run: ws.onExit, keywords: "exit back close" }]
            : [];
        const apps: Command[] = (p.apps?.tiles ?? [])
            .filter((t) => t.app_key !== p.appKey)
            .map((t) => ({
                key: `app:${t.app_key}`,
                group: "Apps",
                title: t.name,
                description: t.description,
                icon: appIcon(t.icon),
                run: () => window.location.assign(t.web_url),
                keywords: `${t.category ?? ""} app`,
            }));
        if (p.apps?.hubUrl) {
            const hub = p.apps.hubUrl;
            apps.push({ key: "app:__hub", group: "Apps", title: "All apps (PracHub)", icon: <AppstoreOutlined />, run: () => window.location.assign(hub) });
        }
        return [...(p.commands ?? []), ...pages, ...exit, ...apps];
    }, [p.nav, p.commands, p.apps?.tiles, p.apps?.hubUrl, p.appKey, ws]);

    const runCommand = useCallback((c: Command) => (c.run ? c.run() : c.href ? navigate(c.href) : undefined), [navigate]);
    const isCollapsed = collapsed || focus;

    return (
        <div className={`pr-shell${isCollapsed ? " pr-shell--collapsed" : ""}${ws ? " pr-workspace" : ""}${focus ? " pr-workspace--focus" : ""}`}>
            <button
                type="button"
                className="pr-skip-link"
                onClick={() => {
                    const t = document.getElementById("app-content");
                    t?.focus();
                    t?.scrollIntoView?.({ block: "start" });
                }}
            >
                Skip to main content
            </button>

            {ws ? (
                <Sidebar
                    appName={p.appName}
                    logo={p.logo}
                    homeHref={ws.homeHref}
                    nav={ws.nav}
                    activeKey={ws.activeKey}
                    collapsed={isCollapsed}
                    onToggle={focus ? undefined : toggle}
                    renderLink={renderLink}
                    onNavigate={navigate}
                    navLabel={`${ws.title} sections`}
                    exit={{ label: ws.exitLabel ?? "Exit", onExit: ws.onExit }}
                />
            ) : (
                <Sidebar
                    appName={p.appName}
                    logo={p.logo}
                    homeHref={p.homeHref ?? "/"}
                    nav={p.nav}
                    activeKey={p.activeKey}
                    activeChildKey={p.activeChildKey}
                    collapsed={isCollapsed}
                    onToggle={toggle}
                    renderLink={renderLink}
                    onNavigate={navigate}
                    organisation={p.organisation}
                />
            )}

            <div className="pr-shell__main">
                {ws ? (
                    <WorkspaceHeader ws={ws} focus={focus} onFocusChange={setFocus} onOpenPalette={() => setPaletteOpen(true)} notifications={p.notifications} />
                ) : (
                    <Topbar
                        onOpenPalette={() => setPaletteOpen(true)}
                        searchPlaceholder={p.searchPlaceholder}
                        extra={p.topbarExtra}
                        apps={p.apps ? { ...p.apps, currentAppKey: p.apps.currentAppKey ?? p.appKey } : undefined}
                        notifications={p.notifications}
                        help={p.help}
                        user={p.user}
                        onProfile={p.onProfile}
                        onAccountSettings={p.onAccountSettings}
                        userMenu={p.userMenu}
                        onSignOut={p.onSignOut}
                    />
                )}
                <main className="pr-shell__content" id="app-content" tabIndex={-1}>
                    {p.children}
                </main>
            </div>

            <CommandPalette
                open={paletteOpen}
                onClose={() => setPaletteOpen(false)}
                commands={commands}
                onRun={runCommand}
                placeholder={ws ? `Jump to a section of ${ws.title}` : undefined}
                onSearch={ws ? undefined : p.onSearch}
            />
        </div>
    );
}
