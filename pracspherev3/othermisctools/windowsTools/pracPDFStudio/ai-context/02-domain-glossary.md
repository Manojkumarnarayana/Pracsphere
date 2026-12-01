# 02 - Domain glossary

Lite terms (PageModel, PageSpec, page plan, page range, split modes, atomic write) apply unchanged - see `../pracPDFLite/ai-context/02-domain-glossary.md`.

| Term | Meaning here |
| --- | --- |
| Maturity | `stable` / `beta` / `experimental` label on each tool (`FeatureBadge`) |
| HonestNote | Inline note on a tool screen stating what is not yet implemented |
| ToolWorkspace | Shared screen layout (title, subtitle, maturity, back route, panels) |
| Sidecar | Optional local Python process per module (`ocr`, `scan_cleanup`, `table_extraction`, `conversion`), started only on demand |
| Duplex scan sequencing | Re-ordering a scan of all fronts then all backs (backs reversed) into reading order; odd counts leave an unmatched final front |
| Bates numbering | Sequential legal page IDs: prefix + zero-padded number + suffix (`formatBatesNumber`); preview/log only |
| Page prep | Page numbers, watermark, headers presets (preview only) |
| Compression preset | `maximum-quality`, `balanced`, `small-size`, ... with DPI/JPEG quality/flags; only size estimates today |
| Template | SQLite row `{id, category, name, description, payload JSON, updatedAt}` |
| Job | SQLite row `{id, kind, status, label, createdAt, finishedAt, error}` (not yet produced by UI) |
| Workspace | SQLite row `{id, name, payload, updatedAt}` - meant to hold open tabs/UI state, not PDF bytes |
| Redaction | Permanent content removal (vs overlay); UI confirms but no engine yet |
