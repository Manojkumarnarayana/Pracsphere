# 04 - Decisions log

Dated from `git log -- othermisctools/windowsTools/pracPDFStudio` (single commit `bfa2fb63f`, 2026-08-03) unless noted.

| Date | Decision | Evidence |
| --- | --- | --- |
| 2026-08-03 | Studio is a separate app copied from Lite, no shared package; Lite never modified by Studio | README "Shared code strategy", "Lite vs Studio" |
| 2026-08-03 | Same core architecture as Lite: Tauri 2, PDF.js view, Rust lopdf writes, page plans, atomic writes | identical `pdf/mod.rs`, `PrintDialogHost.tsx` |
| 2026-08-03 | Distinct port 1435 so Lite (1425) and Studio can run side by side | `vite.config.ts`, README troubleshooting |
| 2026-08-03 | Local SQLite (`rusqlite` bundled) for templates/jobs/workspaces; no migrations, `CREATE TABLE IF NOT EXISTS` | `database/mod.rs` |
| 2026-08-03 | Optional Python sidecars started lazily, JSON over stdin/stdout, offline only | `sidecar/mod.rs`, `sidecars/python/*` |
| 2026-08-03 | Ship unfinished tools visibly labelled Beta/Experimental with honest notes rather than hide them; no fake certificate signing | README "Feature list (by maturity)", `FeatureBadge`, `HonestNote` |
| 2026-08-03 | Settings tolerant of schema changes (`#[serde(default)]`, parse errors -> defaults) | `settings/mod.rs` diff vs Lite |
| 2026-08-03 | Telemetry setting present but default off; no telemetry implementation | `settings/mod.rs`, README privacy |
| 2026-08-03 | Workspace state (paths/UI) in SQLite, never PDF bytes | README Recovery |
| 2026-08-03 | Advanced screens lazy-loaded; several screens share one file via re-export (Compare/Tables, Redact/Protect, Sign/Forms, Privacy/Help) | `features/*/…Screen.tsx` one-line re-exports |
