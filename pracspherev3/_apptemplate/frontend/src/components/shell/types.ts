import type { ReactNode } from "react";

/** One sidebar entry. `children` makes it an expandable group (two levels at most). */
export interface NavChild {
    key: string;
    label: string;
    href: string;
}

export interface NavItem {
    key: string;
    label: string;
    icon: ReactNode;
    /** Where the item (or, for a group, its first page) lives. */
    href: string;
    children?: NavChild[];
    /** Small heading drawn above this item when it starts a new section (e.g. "Financials"); hidden when collapsed. */
    section?: string;
}

/** Renders an in-app link. Pass your router's Link; the default is a plain <a href>. */
export type LinkRenderer = (props: {
    href: string;
    className?: string;
    title?: string;
    "aria-current"?: "page";
    onClick?: () => void;
    children: ReactNode;
}) => ReactNode;

/** One app in the hub grid. Shape of PracHub's `GET /api/catalogue` tiles (PLATFORM-CONTRACTS.md, contract 3). */
export interface AppTile {
    app_key: string;
    name: string;
    description?: string;
    /** Manifest icon name ("audit", "file-text", ...) or an image URL. */
    icon?: string;
    web_url: string;
    /** Last health status from PracHub: "up" / "ok", "degraded", "down" / "error". */
    status?: string | null;
    category?: string;
    /** Sections of the app; shown as the sub-app grid. `url` is absolute, or `path` is joined to `web_url`. */
    nav?: { label: string; url?: string; path?: string }[];
}

/** One command in the Ctrl + K palette. Give `href` to navigate or `run` to act. */
export interface Command {
    key: string;
    group: string;
    title: string;
    description?: string;
    icon?: ReactNode;
    href?: string;
    run?: () => void;
    /** Extra words the search matches (codes, synonyms). */
    keywords?: string;
}

export interface MenuEntry {
    key: string;
    label: ReactNode;
    /** Outline icon shown before the label (Account and Help menus). */
    icon?: ReactNode;
    danger?: boolean;
    onClick: () => void;
}

/** The signed-in person in the top bar. `name` should come from `personName()` (DESIGN.md section 4.3). */
export interface ShellUser {
    name: string;
    email?: string;
    /** Access level or role, e.g. "Admin"; shown as a tag in the Account menu. */
    role?: string;
}

export interface Organisation {
    id: string;
    name: string;
}

/** A record opened full-screen (pracROC's company workspace): its own sidebar and header replace the app's. */
export interface WorkspaceConfig {
    title: string;
    /** Identifier and type, e.g. "U12345TG2020PTC123456 · Private company". */
    meta?: string;
    /** Usually a <StatusTag />. */
    status?: ReactNode;
    /** Initials source for the record avatar; defaults to `title`. */
    avatarName?: string;
    homeHref: string;
    nav: NavItem[];
    activeKey?: string;
    /** A record picker (e.g. a searchable Select) shown in the header. */
    switcher?: ReactNode;
    /** Label of the exit button, e.g. "All companies". */
    exitLabel?: string;
    onExit: () => void;
    /** Extra header buttons before Focus / Exit. */
    actions?: ReactNode;
}
