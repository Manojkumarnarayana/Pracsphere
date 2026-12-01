
/*
 * PracSphere theme constants (suite-wide), v1. Light mode only. This app has no antd, so only the colour constants are kept.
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
