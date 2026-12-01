import type { ThemeConfig } from "antd";

/*
 * PracSphere antd theme (suite-wide), v1. Light mode only.
 *
 * Mirrors tokens.css value for value: antd's CSS-in-JS needs literal
 * colours (it derives hover/active shades from them), so the values are
 * repeated here instead of read from the CSS variables.
 * Canonical copy: pracappsdesign/src/theme.ts. Apps carry a verbatim copy at
 * frontend/src/app/theme.ts; do not edit it there. Change tokens.css and this
 * file together, then run: python pracappsdesign/scripts/sync.py sync --all
 */

export const tokens = {
    primary: "#1463ff",
    primaryStrong: "#0f52d9",
    primarySoft: "#e8f0ff",
    rowHover: "#f5f8ff",

    navy: "#0b1b3b",
    navyRaised: "#132a55",
    navyText: "#dbe4f5",
    navyMuted: "#8fa3c8",

    bg: "#f5f7fb",
    surface: "#ffffff",
    surfaceMuted: "#f8fafc",
    border: "#e6ebf3",
    borderStrong: "#d9e0ec",

    text: "#0f172a",
    textSecondary: "#475569",
    textMuted: "#5f6f85",

    font:
        "'Inter Variable', Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
} as const;


export type Tone =
    | "blue"
    | "green"
    | "orange"
    | "red"
    | "purple"
    | "teal"
    | "slate";


/** Strong / tint / text-on-tint for each semantic tone (tokens.css `--pr-<tone>*`). */
export const toneColors: Record<
    Tone,
    { strong: string; bg: string; fg: string }
> = {
    blue: { strong: "#1463ff", bg: "#eaf2ff", fg: "#1454d6" },
    green: { strong: "#16a34a", bg: "#e9f9ef", fg: "#15803d" },
    orange: { strong: "#ea8a0c", bg: "#fff4e1", fg: "#b45309" },
    red: { strong: "#e02d3c", bg: "#ffecec", fg: "#c81e2b" },
    purple: { strong: "#7c3aed", bg: "#f2ecff", fg: "#6d28d9" },
    teal: { strong: "#0d9488", bg: "#e3f7f4", fg: "#0f766e" },
    slate: { strong: "#64748b", bg: "#f1f5f9", fg: "#475569" },
};


/**
 * Chart series, lighter than the strong tones so large fills stay soft.
 * Use in this order for unordered categories; use the status tone when
 * a series IS a status.
 */
export const chartColors = {
    blue: "#1463ff",
    green: "#22c08a",
    orange: "#f6b73c",
    red: "#f25c5c",
    purple: "#8b5cf6",
    teal: "#14b8a6",
    slate: "#94a3b8",
} as const;

export const chartSeries: readonly string[] =
    Object.values(chartColors);


export const theme: ThemeConfig = {
    token: {
        colorPrimary: tokens.primary,
        colorInfo: tokens.primary,
        colorSuccess: toneColors.green.strong,
        colorWarning: toneColors.orange.strong,
        colorError: toneColors.red.strong,
        colorLink: tokens.primary,
        colorLinkHover: tokens.primaryStrong,
        colorText: tokens.text,
        colorTextSecondary: tokens.textSecondary,
        colorTextTertiary: tokens.textMuted,
        colorBorder: tokens.borderStrong,
        colorBorderSecondary: tokens.border,
        colorBgLayout: tokens.bg,
        colorBgContainer: tokens.surface,
        borderRadius: 8,
        borderRadiusSM: 5,
        borderRadiusLG: 10,
        fontSize: 14,
        fontFamily: tokens.font,
    },
    components: {
        Layout: {
            bodyBg: tokens.bg,
            headerBg: tokens.surface,
            siderBg: tokens.navy,
            lightSiderBg: tokens.surface,
            headerPadding: "0 24px",
        },
        Menu: {
            itemBorderRadius: 8,
            itemHeight: 36,
            itemMarginInline: 4,
            itemColor: tokens.textSecondary,
            itemHoverBg: tokens.surfaceMuted,
            itemHoverColor: tokens.text,
            itemSelectedBg: tokens.primarySoft,
            itemSelectedColor: tokens.primaryStrong,
            groupTitleColor: tokens.textMuted,
            groupTitleFontSize: 11,
            activeBarBorderWidth: 0,
        },
        Button: {
            fontWeight: 500,
            controlHeight: 36,
        },
        Card: {
            borderRadiusLG: 10,
            paddingLG: 16,
            headerFontSize: 15,
            headerHeight: 48,
        },
        Table: {
            headerBg: tokens.surfaceMuted,
            headerColor: "#334155",
            // Spreadsheet-style grid at every size (DESIGN.md section 6, Sai 2026-11-10): tight cells, ruled lines.
            headerSplitColor: tokens.borderStrong,
            cellPaddingBlock: 5,
            cellPaddingInline: 8,
            cellPaddingBlockMD: 4,
            cellPaddingInlineMD: 8,
            cellFontSize: 13,
            cellFontSizeMD: 13,
            cellFontSizeSM: 12,
            cellPaddingBlockSM: 3,
            cellPaddingInlineSM: 6,
            rowHoverBg: tokens.rowHover,
            rowSelectedBg: tokens.primarySoft,
            borderColor: tokens.borderStrong,
        },
        Tabs: {
            horizontalItemPadding: "10px 4px",
            horizontalItemGutter: 28,
            titleFontSize: 14,
        },
        Tag: {
            defaultBg: toneColors.slate.bg,
            defaultColor: toneColors.slate.fg,
        },
        Modal: {
            borderRadiusLG: 12,
        },
        Drawer: {
            borderRadiusLG: 12,
        },
        Breadcrumb: {
            fontSize: 13,
            itemColor: tokens.textMuted,
            lastItemColor: tokens.text,
            linkColor: tokens.textMuted,
            separatorColor: "#94a3b8",
        },
        Select: { controlHeight: 36 },
        Input: { controlHeight: 36 },
        InputNumber: { controlHeight: 36 },
        DatePicker: { controlHeight: 36 },
    },
};


/*
 * Dark mode (v1.16). Mirrors the [data-theme="dark"] block of tokens.css. Used only through the shell's
 * ThemeModeProvider, which adds antd's darkAlgorithm (kept out of this file so the constants-only copy needs no antd).
 */
export const darkTokens = {
    primary: "#4d8dff",
    primaryStrong: "#6ea2ff",
    primarySoft: "#172a4f",
    rowHover: "#17233d",
    navy: "#070f22",
    bg: "#0b1220",
    surface: "#111a2e",
    surfaceMuted: "#16213a",
    border: "#24314d",
    borderStrong: "#2e3d5c",
    text: "#e6ebf5",
    textSecondary: "#b4c0d6",
    textMuted: "#8a99b5",
} as const;

export const darkTheme: ThemeConfig = {
    token: {
        ...theme.token,
        colorPrimary: darkTokens.primary,
        colorInfo: darkTokens.primary,
        colorSuccess: "#34c26b",
        colorWarning: "#f0a43a",
        colorError: "#f2555f",
        colorLink: darkTokens.primary,
        colorLinkHover: darkTokens.primaryStrong,
        colorText: darkTokens.text,
        colorTextSecondary: darkTokens.textSecondary,
        colorTextTertiary: darkTokens.textMuted,
        colorBorder: darkTokens.borderStrong,
        colorBorderSecondary: darkTokens.border,
        colorBgLayout: darkTokens.bg,
        colorBgContainer: darkTokens.surface,
        colorBgElevated: darkTokens.surfaceMuted,
    },
    components: {
        ...theme.components,
        Layout: { ...theme.components?.Layout, bodyBg: darkTokens.bg, headerBg: darkTokens.surface, siderBg: darkTokens.navy, lightSiderBg: darkTokens.surface },
        Menu: {
            ...theme.components?.Menu,
            itemColor: darkTokens.textSecondary,
            itemHoverBg: darkTokens.surfaceMuted,
            itemHoverColor: darkTokens.text,
            itemSelectedBg: darkTokens.primarySoft,
            itemSelectedColor: darkTokens.primaryStrong,
            groupTitleColor: darkTokens.textMuted,
        },
        Table: {
            ...theme.components?.Table,
            headerBg: darkTokens.surfaceMuted,
            headerColor: darkTokens.textSecondary,
            headerSplitColor: darkTokens.borderStrong,
            rowHoverBg: darkTokens.rowHover,
            rowSelectedBg: darkTokens.primarySoft,
            borderColor: darkTokens.borderStrong,
        },
        Tag: { defaultBg: "#1e283b", defaultColor: "#c3cddc" },
        Breadcrumb: { ...theme.components?.Breadcrumb, itemColor: darkTokens.textMuted, lastItemColor: darkTokens.text, linkColor: darkTokens.textMuted, separatorColor: darkTokens.textMuted },
    },
};
