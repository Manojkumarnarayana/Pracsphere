import { ArrowLeftOutlined, BankOutlined, DownOutlined, MenuOutlined, RightOutlined } from "@ant-design/icons";
import { Dropdown } from "antd";
import { useEffect, useState, type ReactNode } from "react";

import { initials } from "./Avatar";
import type { LinkRenderer, NavItem, Organisation } from "./types";

export interface SidebarProps {
    appName: string;
    /** Image URL or element; defaults to the app's initials on a primary tile. */
    logo?: ReactNode;
    homeHref: string;
    nav: NavItem[];
    activeKey?: string;
    activeChildKey?: string;
    collapsed: boolean;
    onToggle?: () => void;
    renderLink: LinkRenderer;
    onNavigate: (href: string) => void;
    navLabel?: string;
    /** Bottom of the sidebar: organisation switcher, or the workspace exit button. */
    organisation?: { current?: Organisation; options: Organisation[]; onSelect: (id: string) => void; onAll?: () => void; label?: string };
    exit?: { label: string; onExit: () => void };
}

function Logo({ logo, appName }: { logo?: ReactNode; appName: string }) {
    if (typeof logo === "string") return <img src={logo} alt="" />;
    if (logo) return <>{logo}</>;
    // Not a <span>: the collapsed sidebar hides spans in the logo (the app name).
    return <b className="pr-sidebar__mark" aria-hidden>{initials(appName)}</b>;
}

/** Navy sidebar (pracROC): brand + collapse toggle, two-level nav, organisation switcher or exit at the bottom. */
export default function Sidebar(p: SidebarProps) {
    const [openKey, setOpenKey] = useState<string | undefined>(p.activeKey);
    // Navigating elsewhere (palette, in-page links) opens that group.
    useEffect(() => setOpenKey(p.activeKey), [p.activeKey]);

    return (
        <aside className="pr-sidebar">
            <div className="pr-sidebar__brand">
                {p.renderLink({
                    href: p.homeHref,
                    className: "pr-sidebar__logo",
                    title: p.appName,
                    children: (
                        <>
                            <Logo logo={p.logo} appName={p.appName} />
                            <span aria-hidden="true">{p.appName}</span>
                        </>
                    ),
                })}
                {p.onToggle && (
                    <button type="button" className="pr-sidebar__toggle" aria-label={p.collapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={p.onToggle}>
                        <MenuOutlined style={{ fontSize: 16 }} />
                    </button>
                )}
            </div>

            <nav className="pr-sidebar__nav" aria-label={p.navLabel ?? "Main"}>
                <ul>
                    {p.nav.map((item, i) => {
                        const heading = item.section && item.section !== p.nav[i - 1]?.section
                            ? <li key={`section:${item.key}`} className="pr-nav__section" aria-hidden="true">{item.section}</li>
                            : null;
                        const active = item.key === p.activeKey;
                        const cls = `pr-nav__item${active ? " pr-nav__item--active" : ""}`;
                        if (!item.children?.length) {
                            return [heading,
                                <li key={item.key}>
                                    {p.renderLink({
                                        href: item.href,
                                        className: cls,
                                        title: item.label,
                                        "aria-current": active ? "page" : undefined,
                                        children: (
                                            <>
                                                {item.icon}
                                                <span className="pr-nav__label">{item.label}</span>
                                            </>
                                        ),
                                    })}
                                </li>];
                        }
                        const open = item.key === openKey;
                        return [heading,
                            <li key={item.key}>
                                <button
                                    type="button"
                                    className={cls}
                                    title={item.label}
                                    aria-expanded={open}
                                    onClick={() => {
                                        if (p.collapsed) return p.onNavigate(item.href);
                                        setOpenKey(open ? undefined : item.key);
                                        if (!open && !active) p.onNavigate(item.href);
                                    }}
                                >
                                    {item.icon}
                                    <span className="pr-nav__label">{item.label}</span>
                                    <RightOutlined className={`pr-nav__chevron${open ? " pr-nav__chevron--open" : ""}`} style={{ fontSize: 11 }} aria-hidden />
                                </button>
                                {open && (
                                    <ul className="pr-nav__children">
                                        {item.children.map((c) => {
                                            const childActive = active && c.key === p.activeChildKey;
                                            return (
                                                <li key={c.key}>
                                                    {p.renderLink({
                                                        href: c.href,
                                                        className: `pr-nav__child${childActive ? " pr-nav__child--active" : ""}`,
                                                        "aria-current": childActive ? "page" : undefined,
                                                        children: c.label,
                                                    })}
                                                </li>
                                            );
                                        })}
                                    </ul>
                                )}
                            </li>];
                    })}
                </ul>
            </nav>

            {p.exit && (
                <div className="pr-sidebar__org">
                    <button type="button" className="pr-nav__item" title={p.exit.label} onClick={p.exit.onExit}>
                        <ArrowLeftOutlined />
                        <span className="pr-nav__label">{p.exit.label}</span>
                    </button>
                </div>
            )}
            {!p.exit && p.organisation && (
                <div className="pr-sidebar__org">
                    <Dropdown
                        trigger={["click"]}
                        placement="topLeft"
                        menu={{
                            selectedKeys: p.organisation.current ? [p.organisation.current.id] : [],
                            items: [
                                ...p.organisation.options.map((o) => ({ key: o.id, label: o.name })),
                                ...(p.organisation.onAll ? [{ type: "divider" as const }, { key: "__all", label: "All organisations" }] : []),
                            ],
                            onClick: ({ key }) => (key === "__all" ? p.organisation?.onAll?.() : p.organisation?.onSelect(key)),
                        }}
                    >
                        <button type="button" className="pr-org-switch" title={p.organisation.label ?? "Switch organisation"}>
                            <span className="pr-org-switch__icon" aria-hidden>
                                <BankOutlined />
                            </span>
                            <span className="pr-org-switch__text">
                                <div className="pr-org-switch__name">{p.organisation.current?.name ?? "No organisation"}</div>
                                <div className="pr-org-switch__hint">{p.organisation.label ?? "Switch organisation"}</div>
                            </span>
                            <DownOutlined className="pr-org-switch__chevron" style={{ fontSize: 11 }} aria-hidden />
                        </button>
                    </Dropdown>
                </div>
            )}
        </aside>
    );
}
