# 05 - Non-functional

## Privacy and security
- No network requests, analytics, accounts or remote code; all data in `chrome.storage.local`.
- Minimal permissions; host access only optional. Content script injected only on user action.
- Page-derived values rendered with `textContent`/`createElement`; palette names stripped of `<>&"'\``; import validated.
- No authentication (local tool; not part of PracAuth central sign-in).

## Performance
- Analysis capped at 2500 elements and 48 result colors; ancestor walk capped at 12.
- Content script idempotent (safe re-injection).

## Compatibility
- Recent Chromium (Chrome / Edge) with EyeDropper API. Restricted pages unsupported by design.
- Enterprise policy may block clipboard/scripting (README).

## Distribution / deployment
- Dev: Load unpacked. Release: ZIP folder contents (`Compress-Archive`) for Chrome Web Store upload. No CI or signing pipeline in repo.
