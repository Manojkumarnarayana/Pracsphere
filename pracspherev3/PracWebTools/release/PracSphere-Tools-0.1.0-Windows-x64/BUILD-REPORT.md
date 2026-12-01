# PracSphere Tools 0.1.0 — Windows x64 Build Report

**Build date:** 2026-07-23 12:43:21 +05:30

## Build environment

| Tool | Version |
|------|---------|
| Windows | Microsoft Windows NT 10.0.26100.0 |
| Node.js | v22.22.0 |
| pnpm | 10.28.1 |
| Python | Python 3.13.12 |
| Rust | rustc 1.95.0 (59807616e 2026-04-14) |
| Cargo | cargo 1.95.0 (f2d3ce0bd 2026-03-21) |
| Tauri CLI | tauri-cli 2.11.4 |
| WiX | Toolset v3.14 (candle/light present) |
| Target | x86_64-pc-windows-msvc |

## Tests

| Check | Result |
|-------|--------|
| Backend desktop + core pytest | 26 passed, 5 failed (missing testdata/phoeonix fixtures), 1 skipped |
| Frontend vitest | **235 passed**, 2 skipped |
| Frontend lint | **0 errors**, 9 pre-existing warnings |
| Frontend production build | **passed** |
| Cargo check | **passed** |
| Cargo test | **3 passed** |

## Packaging

| Item | Result |
|------|--------|
| PyInstaller sidecar | **passed** |
| Sidecar path | PracWebTools/toolsFrontend/src-tauri/binaries/pracsphere-tools-backend-x86_64-pc-windows-msvc.exe |
| Sidecar size | 124.1 MB (130156535 bytes) |
| Tesseract validation | **passed** |
| Poppler validation | **passed** (pdftoppm 25.07.0) |
| Tauri MSI build | **passed** |

## Installer

| Field | Value |
|-------|-------|
| Exact path | c:\Users\Administrator\Downloads\pracspherev3\tools\toolsFrontend\src-tauri\target\release\bundle\msi\PracSphere Tools_0.1.0_x64_en-US.msi |
| Filename | PracSphere Tools_0.1.0_x64_en-US.msi |
| Size | 181.2 MB (189977460 bytes) |
| Version | 0.1.0 |
| Architecture | x64 |
| Technology | WiX MSI |
| SHA-256 | 06A9264F3FB2D8746CAE399B1EFBFD5A199D94B13F6120A98E595D7489257EB3 |
| Signed | **No** (unsigned; SmartScreen may warn) |
| Build timestamp | 2026-07-23 12:43:21 +05:30 |

## Runtime checks

| Check | Result |
|-------|--------|
| Backend startup (packaged sidecar) | **verified** |
| Dynamic port (127.0.0.1) | **verified** |
| Token protection | **verified** (401 without / 200 with) |
| SQLite DB create | **verified** |
| Tesseract / Poppler health | **ok** |
| Sidecar shutdown | **verified** |
| Invoice / Phoenix / SBI / OCR GUI | **not tested** this run |
| pnpm desktop:dev GUI | **not tested** this run |
| MSI install on clean VM | **not tested** |
| Browser mode | preserved (frontend tests pass) |

## Unverified items

- Full MSI install and Start Menu launch on a clean machine without Python/Node/Tesseract/Poppler
- End-to-end GUI exercise of Invoice, Phoenix, SBI, and OCR tools
- Code signing / SmartScreen reputation
- Interactive desktop:dev session during this release build
