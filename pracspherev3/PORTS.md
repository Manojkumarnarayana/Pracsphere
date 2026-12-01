# Port standard

One block of 100 ports per project group. A project uses only its own block; the full table with
current assignments is `D:\running-ports.xlsx` (sheets "Port Ranges" and "Port Plan", copy in `state/`).

| Slot | Project group | Web | API | Infra (db, cache, storage) |
|---|---|---|---|---|
| 1 | PracROC | 5100-5199 | 8100-8199 | 6100-6199 |
| 2 | PracWorkOS | 5200-5299 | 8200-8299 | 6200-6299 |
| 3 | PracCA (retired, in legacy/) x00-x59; pracSI suite (pracAI, pracMDOCR, pracBrowser, pracAgentChromeEX x60-x99; PracCrew x10, PracSIVault x40, pracMCP x30, pracAiSync x20, pracMEM x50 proposed) | 5300-5399 | 8300-8399 | 6300-6399 |
| 4 | PracFinance x00-x49 (retired 2026-11-16, in legacy/); PracBridge x50 (desktop bridge, finance-adjacent; slots 8 and 9 are full), PracFinancials x60 (statements, finance-adjacent), PracCMA x70 (CMA data for bank loans, finance-adjacent), PracExpenses x80 (employee expenses, finance-adjacent) | 5400-5499 | 8400-8499 | 6400-6499 |
| 5 | PracSupport; PracAcademy x50 (knowledge base and training, support-adjacent), PracTalent x60 (talent pool for recruitment; HR-adjacent, slot 8 is full) | 5500-5599 | 8500-8599 | 6500-6599 |
| 0 | PracAuth (credentials; Prac2FA extends it) | 5000-5099 | 8000-8099 (8000 itself is the running pracsphere-api) | 6000-6099 |
| 6 | Prac2FA | 5600-5699 | 8600-8699 | 6600-6699 |
| 7 | Compliance suite (PracGST, PracTax, PracVault, PracAudit, PracIPR, PracTDS, PracFEMA, PracLicenses, PracTrade x90) | 5700-5799 | 8700-8799 | 6700-6799 |
| 8 | Business apps (Praclead, PracSync x10 retired, praclegal, PracHRMS, PracClientPortal, PracDraftDesk; PracIBC x80, PracSEBI x90) | 5800-5899 | 8800-8899 | 6800-6899 |
| 9 | Platform and tools (pracSphere, pracIntern, pracAuto, PracWebTools, PracAutoDex, PracHub); PracFrontDesk x50, PracBills x60, PracChat x70, PracPayroll x80, PracOffice x90 (slot 8 is full) | 5900-5999 | 8900-8999 | 6900-6999 |
| - | Desktop / Tauri tools | 1400-1499 (HMR = port + 1) | | |

Offsets: `x01` main web dev, `x02` preview, `x10` docker/prod web, `x03-x09` extra frontends; API `x01` main,
`x02` worker, `x51` test; infra `x01` database, `x02` cache, `x03` object store.

Every dev server sets its port explicitly with `strictPort`, so a clash fails loudly instead of silently
moving to another port. Host services (5432, 6379, 27017, 9000, 9999, 80, 443, 3389) are never reused.

Tunnel routes must be re-pointed to the Docker web ports above (the old pinned ports 5191, 5175, 5181, 8000, 4000, 5174 are no longer used by Docker).

## Docker stacks (host ports, all bound to 127.0.0.1)

| App | Web | Other published |
|---|---|---|
| PracROC | 5110 | db 6101, redis 6102, minio 6103/6104 |
| PracWorkOS | 5210 | db 6201, redis 6202 |
| PracCA (retired, no longer running; 5310 / 5320 reused by PracCrew / pracAiSync) | 5310 staff, 5320 portal | API 8301, db 6301 |
| PracFinance (retired 2026-11-16, in legacy/; stop its stack) | 5410 | API 8050, db 6401 |
| PracSupport | 5510 | - |
| PracAuth | - | API 8001, db 6001, redis 6002 (external network `pracsphere` shared with Prac2FA) |
| Prac2FA | 5601 | API 8601, db 6601, redis 6602 |
| PracGST / PracTax / PracVault | 5702 / 5712 / 5722 | PracGST and PracTax: Postgres `db` service (internal, not published) |
| PracSync (retired 2026-11-15, in legacy/; stop its stack) | 5810 | db 6801 |
| Praclead | 5820 | db 6811 |
| praclegal | 5830 | db 6821 |
| pracSphere site / pracIntern | 5900 / 5901 | - |
| PracWebTools | 5920 | API 8100 (internal), db 6921 (2026-11-12, Postgres) |
| PracHub | 5930 (dev 5931) | API 8930, db 6931 |
| PracDevOps | 5940 (dev 5941) | API 8940 (runs on the host, not in Docker), db 6941 |
| PracAudit | 5732 (dev 5731) | API 8730, db 6731 |
| PracIPR | 5742 (dev 5741) | API 8740, db 6741 |
| PracTDS | 5752 (dev 5751) | API 8750, db 6751 |
| PracFEMA | 5762 (dev 5761) | API 8760, db 6761 |
| PracLicenses | 5772 (dev 5771) | API 8770, db 6771 |
| PracNGO | 5782 (dev 5781) | API 8780, db 6781 (dev fake PracAuth/PracHub 8784; gap1 P3-01, host ngo.db2.in pending Cloudflare route) |
| PracTrade | 5792 (dev 5791) | API 8790, db 6791 (gap1 P3-03; host trade.db2.in, route pending: Sai) |
| PracHRMS | 5840 (dev 5841) | API 8840, db 6831 |
| PracClientPortal | 5850 (dev 5851) | API 8850, db 6841 |
| PracDraftDesk | 5860 (dev 5861) | API 8860, db 6851 |
| PracLabour | 5870 (dev 5871) | API 8870, db 6861 (gap1 P3-02; host labour.db2.in, route pending: Sai) |
| PracIBC | 5880 (dev 5881) | API 8880, db 6871 (dev fake PracAuth/PracHub/PracDraftDesk 8884; gap1 P3-04; host ibc.db2.in, route pending: Sai) |
| PracSEBI | 5890 (dev 5891) | API 8890, db 6881 (gap1 P3-05; host sebi.db2.in, route pending: Sai) |
| PracFrontDesk | 5952 (dev 5951) | API 8950, db 6951 (2026-11-06; host frontdesk.db2.in, route pending: Sai) |
| PracBills | 5962 (dev 5961) | API 8960, db 6961 (2026-11-10; dev fake PracAuth/PracHub 8964; host bills.db2.in, routed 2026-11-10) |
| PracChat | 5972 (dev 5971) | API 8970, db 6971 (2026-11-11; dev fake PracAuth/PracHub 8974; host chat.db2.in, routed 2026-11-11) |
| PracPayroll | 5982 (dev 5981) | API 8980, db 6981 (2026-11-11; dev fake PracAuth/PracHub 8984; host payroll.db2.in, routed 2026-11-11) |
| PracOffice | 5992 (dev 5991) | API 8990, db 6991 (2026-11-13; dev fake PracAuth/PracHub 8994; file bodies in volume `files`; host office.db2.in, route pending: Sai) |
| PracBridge | 5452 (dev 5451) | API 8450, db 6451 (2026-11-15; host bridge.db2.in, route pending: Sai; desktop agents call it from client PCs) |
| PracFinancials | 5462 (dev 5461) | API 8460, db 6461 (2026-11-16; dev fake PracAuth/PracHub 8464; host financials.db2.in, route pending: Sai) |
| PracCMA | 5472 (dev 5471) | API 8470, db 6471 (2026-11-16; dev fake PracAuth/PracHub 8474; host cma.db2.in, route pending: Sai) |
| PracExpenses | 5482 (dev 5481) | API 8480, db 6481 (2026-11-16; dev fake PracAuth/PracHub 8484; host expenses.db2.in, route pending: Sai) |
| PracAcademy | 5552 (dev 5551) | API 8550, db 6551 (2026-11-16; dev fake PracAuth/PracHub 8554; host academy.db2.in, route pending: Sai) |
| PracTalent | 5562 (dev 5561) | API 8560, db 6561 (2026-11-20; dev fake PracAuth/PracHub 8564; host talent.db2.in, route pending: Sai) |
| PracSIVault | 5340 (dev 5341) | API 8340, db 6341 |
| pracAiSync | 5320 (dev 5321) | API 8320, worker (relay), db 6321 |
| pracMCP | 5330 (dev 5331) | API 8330, db 6331 (proposed, pracMCP Q-01) |
| pracAI | 5360 (dev 5361) | API 8360, worker 8362, db 6361 |
| pracMDOCR | 5370 (dev 5371) | API 8370, worker 8372, db 6371 |
| pracBrowser | 5380 (dev 5381) | API 8380, worker 8382, db 6381 |
| pracAgentChromeEX | 5390 (dev 5391) | API 8390, db 6391 |
| PracCrew | 5310 (dev 5311) | API 8310, worker (no port), db 6311 (2026-11-20; dev fake PracAuth/PracHub/pracMCP 8314; host crew.db2.in, route pending: Sai) |
| PracBridge desktop | Vite dev 1460 (HMR 1461, desktop block); installed app is the Tauri tray window, no web port | spawns the PracBridge agent; its loopback API is 127.0.0.1:1462 while the app runs (random key per launch); no database on the PC |
| pracAgentLite desktop | Vite dev 1490 (HMR 1491, desktop block); installed app is the Tauri window, no web port | spawns the agent's local API on 127.0.0.1:8642 only while the window is open (random key per launch); no database |
| pracAgentLite | - (no web port) | Docker `network_mode: host`, loopback only, no database: dashboard 127.0.0.1:9119 (upstream default); optional OpenAI-compatible API server 8642 (off unless `API_SERVER_KEY` is set). Outside the 100-block standard because they are upstream defaults; never publish them and give them no Cloudflare route |

Each stack has its own `docker-compose.yml` (Prac2FA: `docker-compose.stack.yml`); secrets live in the git-ignored
`.env.docker` next to it (template: `docker.env.example`). Cloudflare routes must point at the web port above.

## Folders with no port of their own

- `pracCaptha`: a Python training/utility folder (dataset, `train_captcha.py`, `captcha_utils.py`); no server, no compose file.
- `pracSI/pracskills`: a library of skill folders (Markdown and scripts) published by pracAiSync; no server.
- `pracSI/pracMEM`: spec only, no backend yet. Proposed ports (web 5350, dev 5351, API 8350, worker 8352, db 6351) are in
  `pracSI/SUITE-CONTRACTS.md` and are not in use until pracMEM is built.
