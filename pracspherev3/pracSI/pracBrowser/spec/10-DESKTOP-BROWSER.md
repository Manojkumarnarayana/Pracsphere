# 10 - Desktop Browser (pracBrowser desktop)

Status: **v0.1, first slice built 2026-10-31; backend endpoints built 2026-10-31** - Scope: `pracSI/pracBrowser/desktop/` only.

The desktop browser is the interactive half of pracBrowser: a lightweight Windows browser for Indian government
portals (MCA V3, GST, Income Tax, TRACES, EPFO, ESIC and similar) that stays connected to PracSphere. The person does
the portal work; the browser keeps memory low, files downloads per client and logs activity. The headless job service
(specs 01-09) is a separate part on the same backend.

Stack exception (repo-root `CLAUDE.md`, accepted 2026-10-30): **Tauri 2 (Rust) on the system WebView2**, only in
`desktop/src-tauri`, with no business logic, database or PracSphere API logic in Rust. The browser UI is Vite + React
+ TypeScript (`desktop/ui`). Design and measurements: `docs/desktop.md`. Screens: `mockscreens/desktop-*.html`.

Status key: **B** Built (implemented and tested), **P** Partial (implemented with a stated gap), **PL** Planned.

## 1. Shell and tabs (DSK-00x)
| ID | Requirement | Status |
|---|---|---|
| DSK-001 | One window; the browser chrome is a UI webview (label `ui`) and every tab is a separate child webview (Tauri 2 multi-webview), never an iframe. | B |
| DSK-002 | All webviews share one WebView2 environment: the same user-data folder and the identical browser-argument string, so there is one browser, GPU and network process for the whole app. | B |
| DSK-003 | Tab strip (open, close, middle-click close, switch), address bar (URL or search), back, forward, reload/stop, home. Back/forward use the WebView2 COM API, not script. | B |
| DSK-004 | Address input is normalised in Rust: bare hosts get `https://` (local and private hosts `http://`), text becomes a search (`search_url`), `javascript:`, `file:`, `data:`, `edge:`/`chrome:` and other schemes are refused. | B |
| DSK-005 | Tabs may only navigate (top level) to http, https, about and blob URLs, and never to the UI's own origins (which Tauri treats as local and would give IPC). | B |
| DSK-006 | `target=_blank` links open as a new tab; `window.open` with a size or position (payment and e-sign pop-ups) keeps a native WebView2 pop-up so `window.opener` works. | P (pop-up path not exercised against a real portal) |
| DSK-007 | Command-line URLs open as tabs (`pracBrowser.exe https://www.mca.gov.in/`). | B |
| DSK-008 | Keyboard shortcuts (Ctrl+T/W/L, Ctrl+Tab) while focus is inside a portal page. | PL (needs WebView2 `AcceleratorKeyPressed`) |

## 2. Memory (DSK-01x)
| ID | Requirement | Status |
|---|---|---|
| DSK-010 | Background tabs sleep after N minutes (setting, default 10, 0 = never) via ICoreWebView2_3 `TrySuspend` reached through `with_webview`; the active tab, tabs with a running download and "keep awake" tabs never sleep. A sleeping tab resumes when shown. | B |
| DSK-011 | Hidden tabs get ICoreWebView2_19 `MemoryUsageTargetLevel = Low`; the shown tab `Normal`. | B |
| DSK-012 | Browser arguments are a short, logged list with a reason per flag (startup log, `browser-args.log` in the profile, Settings page). `--remote-debugging-port` only in debug builds and only when `PRACBROWSER_CDP_PORT` (1400-1499) is set. | B |
| DSK-013 | Renderer process limit (`--renderer-process-limit`, setting, default 4, applies on restart). | P (flag passed; measured effect in WebView2 is small: each webview keeps its own renderer, see docs/desktop.md) |
| DSK-014 | Built-in tracker and ad block list (30 domains, local), applied per tab with WebView2 resource filters; `*.gov.in`, `*.nic.in` and localhost are never blocked. Count of blocked requests in Settings; per page and per site in the shield panel (DSK-068). | B |
| DSK-015 | Lazy restore: restored tabs get a webview only when first opened. | B |
| DSK-016 | Settings shows the working set and process count of the app's process tree, and the per-tab state (active, awake, sleeping, not loaded) with "keep awake" and "sleep now". | B |
| DSK-017 | Cookie isolation per client (separate WebView2 profile per client). | PL (one shared profile in v1; each extra profile is a second browser process tree, estimated 150-180 MB private) |

## 3. Government sites, downloads and signing (DSK-02x, DSK-03x)
| ID | Requirement | Status |
|---|---|---|
| DSK-020 | Home page with grouped quick links (MCA, GST, Income Tax and TDS, EPFO and ESIC, other registrations); links open the site normally in a tab. | B |
| DSK-021 | Nothing on a portal is automated. Captcha, OTP, DSC signing, final submit and payment are the person's (SUITE-CONTRACTS section 5). No captcha solving, no stealth or fingerprint changes, honest default WebView2 user agent. | B |
| DSK-022 | DSC signing keeps working: localhost and 127.0.0.1 (emSigner and other local signers) are never blocked; "keep awake" stops a signing tab from sleeping. | P (no DSC signer on this host; not exercised) |
| DSK-023 | No scripts are injected into portal pages by pracBrowser (downloads and navigation use native WebView2 events), with one exception: the single fill script of DSK-066, run once when the person presses "Fill sign-in". The image downloader (DSK-067) reads the page cache through the in-process DevTools protocol, not a script. Tauri's own IPC bootstrap is present in every webview; tabs are denied every command and event (DSK-061). | B |
| DSK-030 | Downloads go to `<downloads_root>/<client folder>/<file name>`; no client = `_no-client`; names are sanitised for Windows (reserved names, separators, `..`) and numbered ` (n)` on collision. | B |
| DSK-031 | Downloads panel: file, client, size, time, state (downloading, saved, failed, filed), "show in folder", "open folder", "file to PracSphere". | B |
| DSK-032 | File uploads (portal forms) use the normal WebView2 file picker. | P (not exercised in tests) |
| DSK-033 | A tab with a running download does not sleep. | B |
| DSK-034 | PDFs and other files the portal opens inline use WebView2's built-in viewer. | P (not exercised) |
| DSK-035 | The UI reads a finished download's bytes only from inside the downloads root (canonical path check) and only up to 100 MB. | B |
| DSK-036 | "Work as client X" sets the downloads folder and the PracSphere context; recent clients are kept in settings. | B |

## 4. PracSphere integration (DSK-04x)
| ID | Requirement | Status |
|---|---|---|
| DSK-040 | Sign in by device pairing against the pracBrowser backend: the desktop shows a code, the person approves it on the PracSphere web page after PracAuth sign-in, the desktop receives a device token. The desktop never sees a PracAuth password. | B (backend DBK-01..03, spec 02 s11; e2e `tools/drive_backend_e2e.py`). The console page rendered blank inside a pracBrowser tab (Tauri `freezePrototype`); fixed by D-Q5 (2026-11-05), to verify on the next build |
| DSK-041 | Pick a client (party) from the backend (`GET /api/desktop/parties`). The selected client is restored after a restart. | B |
| DSK-042 | File a finished client download to the backend (`POST /api/desktop/files`: file, party, portal, purpose, sha256, `data_class=personal_sensitive`), automatically (setting) or by hand. | B (listed in the console Downloads with source `desktop`; PracVault filing open, D-Q3) |
| DSK-043 | Activity log: tab opened, page loaded, download started/finished/failed, client set, tab slept, pop-up, blocked navigation; host only, never full URLs or query strings; batched to `POST /api/desktop/activity` every 15 s while signed in, kept (max 500) while offline. The same 15 s tick checks `me`: a revoked device shows signed out. | B |
| DSK-044 | Backend URL is a setting; plain http only for this machine, https otherwise. | B |
| DSK-045 | Device token stored encrypted (DPAPI) and revocable from the backend. | B (`devicetoken.rs`: `CryptProtectData`, current user, `<profile>/device-token.bin`, commands `load_device_token` / `save_device_token`; an old localStorage token is moved once and deleted) |
| DSK-046 | PracSphere panel shows connection state, signed-in user, current client, this tab's host and download count, and the activity list. | B |
| DSK-047 | The offline stub backend (`tools/stub_backend.py`, 1483) is used only when Settings > PracSphere > "Use the offline stub backend" is on (UI development); the default is the real backend URL. | B |

## 5. Security and privacy (DSK-06x)
| ID | Requirement | Status |
|---|---|---|
| DSK-060 | Strict CSP for the UI (`script-src 'self'`, no frames, no objects, `form-action 'none'`, connect only to local/IPC and PracSphere hosts). | B |
| DSK-061 | App ACL manifest: every custom command needs an `allow-*` permission; only the `ui` capability (webview `ui`, local origin) grants them. Tab webviews have no capability: verified that `invoke` and `event.listen` are refused from a tab. | B |
| DSK-062 | IPC input is validated: tab ids must exist, URLs pass DSK-004, bounds finite 0..20000, settings and client profiles validated (ids `[A-Za-z0-9-_:]`, sizes). | B |
| DSK-063 | Password autosave and general autofill are off in every tab (ICoreWebView2Settings4). pracBrowser has no password manager, stores no password and never reads portal password fields. Amended by Sai 2026-11-05: on the person's button press it may **type** (never read) one PracSIVault sign-in into a login page (DSK-066). | B |
| DSK-064 | Session restore stores tab URLs and titles only (http/https), max 50 tabs; no cookies or form data in pracBrowser files (WebView2 keeps its own cookie store). | B |
| DSK-065 | DevTools (F12, or right-click > Inspect) in every build, release included, for the UI webview and the tabs, so staff can read console errors on a portal page (amended by Sai 2026-11-05; was "debug builds only"). DevTools is local to the window only: the remote debugging port stays debug-only (DSK-012). | B (needs a rebuild of the exe) |
| DSK-066 | **Fill sign-in from PracSIVault** (Sai 2026-11-05). Toolbar key button > panel: for the selected client and the tab's https host, the UI lists the PracSIVault sign-ins this person may use (`GET /api/desktop/vault/items`, metadata and masks only) and, on "Fill sign-in", gets the user ID and password once (`POST /api/desktop/vault/fill`, `Cache-Control: no-store`; PracSIVault checks the person's access and audits the use). The shell (`fill_sign_in`) checks the tab is https and on exactly that host, then runs one script (`fill.rs`) that types the two values into the single visible password box and the visible text box before it (boxes named like captcha/OTP/PIN are skipped), fires input/change events, re-checks `location.hostname`, never clicks or submits, and returns only a status code. Values are dropped right after; never stored, logged or sent to the activity log (activity `vault_fill`, host only). Refused when signed out, without a client, on http, on another host, with no or several password boxes. | B (UI tests, fill script tested on synthetic pages; not yet tried on a real portal) |
| DSK-067 | **Image downloader** (Sai 2026-11-05). Toolbar image button > panel lists the images the page already loaded (all frames, http(s), max 500) with type, size, on-demand preview (data: URL, max 1.5 MB) and Save / Save selected / Save all into `<downloads_root>/<client folder>/` (DSK-030 naming); saved images appear in Downloads and can be filed to PracSphere. Read from the page cache with WebView2's in-process DevTools protocol (`Page.getResourceTree`, `Page.getResourceContent` via `CallDevToolsProtocolMethod`; no debugging port, no script, nothing fetched again). Max 50 MB per image. Sleeping or unloaded tabs are refused. | B (UI and parser tests; COM path not yet run) |
| DSK-068 | **Ad blocker per site** (Sai 2026-11-05). The toolbar shield shows the requests blocked on the current page (reset on navigation); its panel has "Block ads and trackers on this site" (off = the site goes on `ads_allowed_sites`, max 200 host names, and the tab reloads) and the list of allowed sites with "Block again". The tab's top-level host decides (a site's sub-domains included). `.gov.in`, `.nic.in` and localhost are never blocked (DSK-014). | B (UI and allow-list tests; COM path not yet run) |
| DSK-069 | **Colour picker** (Sai 2026-11-05). Toolbar palette button > panel: "Pick from screen" (the browser EyeDropper API in the UI webview, any pixel on screen including portal pages), a colour box, HEX / RGB / HSL with Copy, 12 recent colours kept per viewer (localStorage). UI only; nothing touches the page. | B (UI tests) |

## 6. Non-functional (DSK-07x)
| ID | Requirement | Status |
|---|---|---|
| DSK-070 | Release exe about 3.5 MB, NSIS per-user installer about 1.3 MB (uses the installed WebView2 runtime). | B |
| DSK-071 | RAM measured and reported against Chrome on the same local pages (docs/desktop.md section 5). | B |
| DSK-072 | Tests: `cargo test` (URL normalisation, per-client download paths, sleep scheduler, settings, session, block list, browser args, process tree) and vitest (UI, backend client, activity outbox). | B |
| DSK-073 | End-to-end check over CDP on the debug build against local synthetic pages only (`desktop/tools/drive_cdp.py`). | B |
| DSK-074 | Signed installer and auto-update. | PL |

## 7. Open questions
- D-Q1: Per-client cookie isolation (DSK-017): worth ~150-180 MB private per extra profile?
- D-Q2: Device token storage (DSK-045): decided 2026-10-31, DPAPI in Rust (thin: store, load, clear).
- D-Q5 (**decided by Sai, 2026-11-05**): Tauri's `freezePrototype` was injected into every webview, tabs included, and broke
  page scripts that assign prototype properties (the console SPA: "Cannot assign to read only property 'valueOf'"; the
  MCA V3 and GST login pages). Decision: global `freezePrototype` off; the UI webview freezes prototypes itself
  (`initialization_script`); tabs get nothing injected. See docs/desktop.md section 4.
- D-Q3: Where do filed downloads live long term: pracBrowser backend storage until PracVault exists (SUITE-CONTRACTS section 6)?
- D-Q4: Activity log retention and who can read it (staff activity is personal data under DPDP).
