import { theme as antdTheme, type ThemeConfig } from "antd";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

/**
 * Light / dark / system theme (DESIGN.md section 3.6). Opt-in: an app wraps its ConfigProvider in
 * <ThemeModeProvider light={theme} dark={darkTheme}>, and the Account menu then shows Theme. The choice is kept per
 * browser and per app (localStorage is per origin). Apps without the provider stay light and show no Theme item.
 */
export type ThemeMode = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

const KEY = "pr_theme";

export function readThemeMode(): ThemeMode {
    try {
        const v = localStorage.getItem(KEY);
        return v === "dark" || v === "light" || v === "system" ? v : "light";
    } catch {
        return "light";
    }
}

const darkQuery = () => (typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null);

export function resolveTheme(mode: ThemeMode): ResolvedTheme {
    return mode === "system" ? (darkQuery()?.matches ? "dark" : "light") : mode;
}

/** Sets <html data-theme>. Call once before the first render (main.tsx) to avoid a light flash. */
export function applyTheme(resolved: ResolvedTheme = resolveTheme(readThemeMode())) {
    if (typeof document === "undefined") return;
    document.documentElement.dataset.theme = resolved;
}

interface ThemeModeValue {
    mode: ThemeMode;
    resolved: ResolvedTheme;
    setMode: (m: ThemeMode) => void;
}

const Ctx = createContext<ThemeModeValue | null>(null);

/** The current theme, or null outside a ThemeModeProvider (then the Account menu has no Theme item). */
export function useThemeMode(): ThemeModeValue | null {
    return useContext(Ctx);
}

export function ThemeModeProvider({
    light,
    dark,
    children,
}: {
    light: ThemeConfig;
    dark: ThemeConfig;
    /** Gets the antd theme to hand to ConfigProvider. */
    children: (antd: ThemeConfig, resolved: ResolvedTheme) => ReactNode;
}) {
    const [mode, setModeState] = useState<ThemeMode>(readThemeMode);
    const [resolved, setResolved] = useState<ResolvedTheme>(() => resolveTheme(mode));

    useEffect(() => {
        const update = () => {
            const r = resolveTheme(mode);
            setResolved(r);
            applyTheme(r);
        };
        update();
        if (mode !== "system") return;
        const q = darkQuery();
        q?.addEventListener?.("change", update);
        return () => q?.removeEventListener?.("change", update);
    }, [mode]);

    const setMode = useCallback((m: ThemeMode) => {
        try {
            localStorage.setItem(KEY, m);
        } catch {
            /* per-viewer convenience only */
        }
        setModeState(m);
    }, []);

    const antd = useMemo<ThemeConfig>(
        () => (resolved === "dark" ? { ...dark, algorithm: antdTheme.darkAlgorithm } : light),
        [resolved, light, dark],
    );
    const value = useMemo(() => ({ mode, resolved, setMode }), [mode, resolved, setMode]);
    return <Ctx.Provider value={value}>{children(antd, resolved)}</Ctx.Provider>;
}
