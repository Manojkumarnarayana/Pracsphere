# 00 - Project summary

- **What:** PracPDF Studio v1.0.0 - "Professional Offline PDF Workspace". Windows desktop app; advanced edition of PracPDF. Executable `PracPDFStudio.exe`, installer `PracPDFStudio-Setup` (NSIS) + MSI, identifier `com.pracsphere.pracpdfstudio`, package `prac-pdf-studio`.
- **Origin:** a separate copy of PracPDF Lite (`../pracPDFLite`) extended with advanced screens. No shared package; code duplicated.
- **Stack:** Tauri 2, React 19, TS 5.8, Vite 6, Tailwind 4, pdfjs-dist 4, Zustand 5, Lucide; Rust `lopdf 0.34`, `rusqlite 0.32` (bundled SQLite), `base64`, `dirs`, `uuid`, `chrono`; optional Python 3.11+ sidecars (Pillow; pytesseract optional).
- **Ports:** Vite dev 1435 (HMR 1436 only with `TAURI_DEV_HOST`). No server.
- **Data:** `%APPDATA%\PracPDFStudio\` - `settings.json`, `recent-files.json`, `studio.db` (SQLite).
- **Auth:** none.
- **Reality check:** the Lite-derived core (viewer, organise, merge, split, extract, print, search, save) works; Duplex Scan Sequencer, Templates listing and Workspaces save are wired; most other advanced tools (annotate, edit, forms, sign, convert, compress, protect, redact, tables, compare, batch, page prep, bates, OCR, scan cleanup) are UI shells with honest "phased" notes and toasts. Python sidecars are capability-probe stubs.
- **History:** one commit `bfa2fb63f` (2026-08-03) "pracpdfstudio initial commit". Local release exe exists in `src-tauri/target/release/` (gitignored).
- **Tests:** `pnpm test` 24 passing (verified 2026-10-18). Rust tests not run for this doc.
