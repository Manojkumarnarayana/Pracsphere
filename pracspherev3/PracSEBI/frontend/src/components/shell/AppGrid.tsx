import { AppstoreOutlined, LeftOutlined, RightOutlined, SearchOutlined } from "@ant-design/icons";
import { Button, Input, Popover, Spin } from "antd";
import { useMemo, useState } from "react";

import { toneColors } from "../../app/theme";
import { appIcon, appTone } from "./appIcons";
import type { AppTile } from "./types";

export interface AppGridProps {
    tiles?: AppTile[];
    loading?: boolean;
    /** True when the catalogue could not be loaded (PracHub down or unreachable). */
    error?: boolean;
    onRetry?: () => void;
    /** The app this grid is shown in; its tile is highlighted. */
    currentAppKey?: string;
    /** PracHub's web address, for the "All apps" link. */
    hubUrl?: string;
    /** "popover": the top-bar launcher (3 columns). "page": a full-page hub (cards with descriptions). */
    variant?: "popover" | "page";
    /** Called after a tile or section link is chosen (the launcher closes itself). */
    onNavigate?: () => void;
}

const STATUS_DOWN = new Set(["down", "error", "unreachable", "failed"]);
const STATUS_DEGRADED = new Set(["degraded", "slow", "warning"]);

function sectionUrl(app: AppTile, s: { url?: string; path?: string }): string {
    if (s.url) return s.url;
    return app.web_url.replace(/\/+$/, "") + "/" + (s.path ?? "").replace(/^\/+/, "");
}

function statusDot(status?: string | null) {
    const v = (status ?? "").toLowerCase();
    if (STATUS_DOWN.has(v)) return <span className="pr-apps__status" title="Not responding" />;
    if (STATUS_DEGRADED.has(v)) return <span className="pr-apps__status pr-apps__status--degraded" title="Degraded" />;
    return null;
}

function IconTile({ app, label }: { app: AppTile; label?: string }) {
    const tone = toneColors[appTone(app.app_key)];
    return (
        <span className="pr-apps__icon" style={{ background: tone.bg, color: tone.fg }} aria-hidden>
            {label ? label.slice(0, 1).toUpperCase() : appIcon(app.icon)}
            {!label && statusDot(app.status)}
        </span>
    );
}

/**
 * App hub grid. Shows the apps the person can open (PracHub catalogue), grouped by category when there is more
 * than one; an app with sections (manifest `nav`) gets a "sections" button that opens its sub-app grid.
 */
export default function AppGrid({ tiles = [], loading, error, onRetry, currentAppKey, hubUrl, variant = "popover", onNavigate }: AppGridProps) {
    const [query, setQuery] = useState("");
    const [openApp, setOpenApp] = useState<AppTile | null>(null);
    const page = variant === "page";

    const groups = useMemo(() => {
        const q = query.trim().toLowerCase();
        const list = q
            ? tiles.filter((t) => `${t.name} ${t.description ?? ""} ${t.category ?? ""}`.toLowerCase().includes(q))
            : tiles;
        const cats = new Set(list.map((t) => t.category || ""));
        if (cats.size < 2) return [{ name: "", items: list }];
        const by = new Map<string, AppTile[]>();
        for (const t of list) {
            const c = t.category ? t.category[0].toUpperCase() + t.category.slice(1) : "Other";
            by.set(c, [...(by.get(c) ?? []), t]);
        }
        return [...by.entries()]
            .sort(([a], [b]) => (a === "Other" ? 1 : b === "Other" ? -1 : a.localeCompare(b)))
            .map(([name, items]) => ({ name, items }));
    }, [tiles, query]);

    const sections = openApp?.nav?.filter((s) => s.label && (s.url || s.path)) ?? [];

    let body;
    if (loading) {
        body = <div className="pr-apps__note"><Spin size="small" /> Loading apps</div>;
    } else if (error) {
        body = (
            <div className="pr-apps__note">
                The app list could not be loaded.
                {onRetry && <div style={{ marginTop: 8 }}><Button size="small" onClick={onRetry}>Retry</Button></div>}
            </div>
        );
    } else if (openApp) {
        body = (
            <>
                <ul className="pr-apps__grid pr-apps__grid--sub">
                    {sections.map((s) => (
                        <li key={s.label} className="pr-apps__cell">
                            <a className="pr-apps__tile" href={sectionUrl(openApp, s)} onClick={onNavigate}>
                                <IconTile app={openApp} label={s.label} />
                                <span className="pr-apps__name" title={s.label}>{s.label}</span>
                            </a>
                        </li>
                    ))}
                </ul>
                <a className="pr-apps__open-app" href={openApp.web_url} onClick={onNavigate}>
                    Open {openApp.name}
                </a>
            </>
        );
    } else if (!tiles.length) {
        body = <div className="pr-apps__note">No apps yet. Your administrator gives access per app in PracHub.</div>;
    } else if (!groups.some((g) => g.items.length)) {
        body = <div className="pr-apps__note">No app matches "{query.trim()}".</div>;
    } else {
        body = groups.map((g) => (
            <div key={g.name || "all"}>
                {g.name && <div className="pr-apps__group">{g.name}</div>}
                <ul className="pr-apps__grid">
                    {g.items.map((t) => {
                        const current = t.app_key === currentAppKey;
                        const hasSections = (t.nav ?? []).some((s) => s.label && (s.url || s.path));
                        return (
                            <li key={t.app_key} className="pr-apps__cell">
                                <a
                                    className={`pr-apps__tile${current ? " pr-apps__tile--current" : ""}`}
                                    href={t.web_url}
                                    title={t.description || t.name}
                                    aria-current={current ? "page" : undefined}
                                    onClick={onNavigate}
                                >
                                    <IconTile app={t} />
                                    {page ? (
                                        <span className="pr-apps__text">
                                            <span className="pr-apps__name">{t.name}</span>
                                            {t.description && <span className="pr-apps__desc">{t.description}</span>}
                                        </span>
                                    ) : (
                                        <span className="pr-apps__name">{t.name}</span>
                                    )}
                                </a>
                                {hasSections && (
                                    <button
                                        type="button"
                                        className="pr-apps__more"
                                        aria-label={`${t.name} sections`}
                                        title="Sections"
                                        onClick={() => setOpenApp(t)}
                                    >
                                        <RightOutlined />
                                    </button>
                                )}
                            </li>
                        );
                    })}
                </ul>
            </div>
        ));
    }

    return (
        <div className={`pr-apps${page ? " pr-apps--page" : ""}`}>
            <div className="pr-apps__head">
                <div className="pr-apps__title">
                    {openApp && (
                        <button type="button" className="pr-apps__back" aria-label="Back to all apps" onClick={() => setOpenApp(null)}>
                            <LeftOutlined />
                        </button>
                    )}
                    <span>{openApp ? openApp.name : "PracSphere apps"}</span>
                </div>
                {!openApp && hubUrl && (
                    <a className="pr-apps__hub-link" href={hubUrl} onClick={onNavigate}>
                        Open PracHub
                    </a>
                )}
            </div>
            {!openApp && !loading && !error && tiles.length > 9 && (
                <Input
                    className="pr-apps__search"
                    size="small"
                    allowClear
                    prefix={<SearchOutlined aria-hidden />}
                    placeholder="Find an app"
                    aria-label="Find an app"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                />
            )}
            <div className="pr-apps__body">{body}</div>
        </div>
    );
}

/** Top-bar launcher: the app-grid button and its popover. */
export function AppLauncher(props: Omit<AppGridProps, "variant" | "onNavigate">) {
    const [open, setOpen] = useState(false);
    return (
        <Popover
            open={open}
            onOpenChange={setOpen}
            trigger="click"
            placement="bottomRight"
            arrow={false}
            destroyOnHidden
            content={<AppGrid {...props} variant="popover" onNavigate={() => setOpen(false)} />}
        >
            <button type="button" className="pr-icon-button" aria-label="PracSphere apps" title="Apps" aria-expanded={open} aria-haspopup="dialog">
                <AppstoreOutlined style={{ fontSize: 18 }} />
            </button>
        </Popover>
    );
}
