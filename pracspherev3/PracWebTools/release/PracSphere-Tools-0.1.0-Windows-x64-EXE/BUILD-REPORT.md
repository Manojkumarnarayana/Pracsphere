# PracSphere Tools 0.1.0 — Windows x64 NSIS EXE Build Report (startup-hang fix)

**Build date:** 2026-07-23 20:46:21 +05:30

## Root cause fixed

After backend health succeeded, Rust called `runtime_info()` while still holding `parking_lot::Mutex`. That mutex is not reentrant, so the startup thread deadlocked. Frontend `invoke('get_desktop_runtime_info')` then blocked forever and the WebView showed **Not Responding**.

Also: sidecars are now spawned with `std::process::Command` (paths resolved on the setup thread) to avoid AppHandle/shell-plugin use from a background thread.

## Installer

| Field | Value |
|-------|-------|
| Path | c:\Users\Administrator\Downloads\pracspherev3\tools\toolsFrontend\src-tauri\target\release\bundle\nsis\PracSphere Tools_0.1.0_x64-setup.exe |
| Filename | PracSphere Tools_0.1.0_x64-setup.exe |
| Size | 162.27 MB (170149690 bytes) |
| SHA-256 | 8E89AEB5AC086BB5AC9E45B71701CEF9EFF7F2B73706502A9BE9C91DC5892B54 |
| Signed | No |

## Verification

- Installed via silent NSIS `/S`
- App remained **Responding/Running** before and after `Backend ready`
- Sidecar `/health` returned ok (database/tesseract/poppler)
