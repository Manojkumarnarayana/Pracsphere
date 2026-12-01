# pracBrowser desktop

A lightweight Windows browser for Indian government portals (MCA V3, GST, Income Tax, TRACES, EPFO, ESIC ...) that
stays connected to PracSphere. Tauri 2 on the system WebView2 (accepted exception, repo-root `CLAUDE.md`), browser UI
in Vite + React 19 + TypeScript. Status: **first slice built 2026-10-31** (spec `../spec/10-DESKTOP-BROWSER.md`).

What it does today
- Tabs as separate child WebView2 webviews on one shared environment; address bar, back/forward/reload, home page with
  grouped government quick links.
- Memory: background tabs sleep (`TrySuspend`) after N minutes, low memory target for hidden tabs, lazy restored
  tabs, a short logged browser-argument list, renderer limit, a built-in tracker block list. Settings shows live RAM.
- "Work as client X": downloads go to `<root>\<client>\`; a downloads panel; finished client downloads are filed to
  the backend.
- PracSphere side panel: device pairing sign-in, client picker, activity log (host only) sent to the backend.
- Privacy: no password manager, autofill off, no scripts injected into portal pages; tabs have no IPC.
- Never automates captcha, OTP, DSC, submit or payment.
- Toolbar tools (2026-11-05): key = fill sign-in from PracSIVault for the selected client (types user ID and password,
  you do captcha and Sign in); shield = ads and trackers blocked on this page, with "allow on this site"; image = list and
  save the page's images into the client folder; palette = colour picker (eyedropper, HEX/RGB/HSL).

Backend endpoints it needs are not built yet: see `BACKEND-NEEDS.md`; it runs against `tools/stub_backend.py` meanwhile.

## Run
```powershell
cd D:\pracspherev3\pracSI\pracBrowser\desktop
npm install; cd ui; npm install; cd ..
npm run dev          # Vite 1480 (HMR 1481) + the app
npm run build        # src-tauri\target\release\pracBrowser.exe + bundle\nsis\pracBrowser_0.1.0_x64-setup.exe
```

## Test
```powershell
cd src-tauri; cargo test            # 34 Rust tests
cd ui; npm test                     # 13 vitest tests
py -3.13 tools\drive_cdp.py         # e2e on the debug build over CDP, local synthetic pages (16 checks)
py -3.13 tools\measure_ram.py       # RAM: release build vs Chrome on the same pages
```

Ports (desktop block, `PORTS.md`): 1480 Vite dev, 1481 HMR, 1482 test pages, 1483 stub backend, 1484 CDP (debug only).

Docs: `CLAUDE.md` (for agents), `../docs/desktop.md` (architecture, memory design, browser args, injected scripts,
measurements), `../mockscreens/desktop-*.html`.
