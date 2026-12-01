// PracSphere app shell. Canonical: pracappsdesign/src/shell (copied into an app as src/components/shell).
// Needs styles/tokens.css and styles/shell.css imported, antd, @ant-design/icons. See pracappsdesign/DESIGN.md section 4.
export { default as AppShell } from "./AppShell";
export type { AppShellProps } from "./AppShell";
export { default as AppGrid, AppLauncher } from "./AppGrid";
export type { AppGridProps } from "./AppGrid";
export { default as CommandPalette } from "./CommandPalette";
export { AccountMenu } from "./Topbar";
export type { AccountMenuProps } from "./Topbar";
export { default as Avatar, initials, personName } from "./Avatar";
export { ThemeModeProvider, applyTheme, readThemeMode, resolveTheme, useThemeMode } from "./themeMode";
export type { ResolvedTheme, ThemeMode } from "./themeMode";
export { AccountProfile, AccountSettings, deviceName, formatWhen } from "./AccountPages";
export type { AccountApi, AccountInfo, AccountPaths } from "./AccountPages";
export { appIcon, appTone } from "./appIcons";
export type { AppTile, Command, LinkRenderer, MenuEntry, NavChild, NavItem, Organisation, ShellUser, WorkspaceConfig } from "./types";
