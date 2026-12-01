# pracAI mockscreens

Static mocks of the pracAI admin UI (spec v0.1, 2026-10-30). Each screen is one self-contained HTML file (inline CSS,
no scripts, no external assets) styled like Ant Design 6: 220px left navigation, 56px header, cards and tables.
Sample data is fictitious Indian practice data (Sai & Associates; Fitvera Wellness Private Limited; Nivah Foods LLP;
masked PAN/DIN/Aadhaar). Open `index.html` in a browser. PNGs next to each HTML were rendered at 1440x900 with
Python Playwright (Chromium). All nine screens are built (Knowledge and Settings & consent on 2026-10-31); the mocks remain the visual reference.

| Screen | File | Route / min level | Requirement IDs | States shown |
|---|---|---|---|---|
| Playground | `playground.html` | `/playground` member | UI-01, TSK-04, TSK-06, TSK-08, RTE-07, RED-01..07 | input valid against schema; routing table (local chosen, external blocked `blocked_tenant_flag_off`); run steps checklist 5 / 5 done; restored draft resolution with model assumptions; tokens, CPU latency, INR 0 cost |
| Tasks | `tasks.html` | `/tasks` viewer | UI-02, TSK-01..03, TSK-05..07, TSK-09 | six seed tasks with versions, allowed classes, preferred model, example pass counts (one draft task at 4 / 6); version detail with system prompt and output schema |
| Models & providers | `models.html` | `/models` viewer | UI-03, GW-01..05, GW-09, SEC-01 | local chat and embedding servers healthy with measured speed; Anthropic with DPA/no-training evidence and masked vault key; OpenAI not configured; models with licences (Apache 2.0, MIT) and prices |
| Routing policy | `routing.html` | `/routing` viewer (edit admin) | UI-04, RTE-01..09 | data-class x provider matrix with reason codes; tenant flag off; personal_sensitive fixed local-only; preference order; explain dry run for a request with no class (defaulted) |
| Vault | `vault.html` | `/vault` manager | UI-05, VLT-01..11 | masked token list (PAN, DIN, Aadhaar last 4, bank, GSTIN, passport, API key gateway-only); reveal dialog with purpose, job ref and reason; key rotation checklist 3 / 4 done with rewrap progress; recent reveals |
| Knowledge | `knowledge.html` | `/knowledge` viewer | UI-06, KNW-01..08 | collections by class; cited answer with verified quotes; per-document ingestion checklist (3 / 3, 1 / 3 with failed embed and retry, queued) |
| Runs | `runs.html` | `/runs` viewer (own) / manager (all) | UI-07, RUN-01..04, RUN-06, RTE-08, RTE-09 | filters; succeeded local and external runs; defaulted class; blocked_by_policy; failed after fallback; detail with routing reason, redaction counts, attempts (schema_invalid then ok), redacted stored prompt/output |
| Usage & cost | `usage.html` | `/usage` manager | UI-08, GW-07, GW-08, RUN-05 | KPI tiles (lakh grouping, INR); runs per day local vs external; token and cost budget bars; local model busy time; by app and by model |
| Settings & consent | `settings.html` | `/settings` admin | UI-09, CNS-01..06, GW-08, RTE-06 | tenant setup checklist 4 / 6 done (any order); flags and budgets; purpose register with basis and retention; consent records (active, withdrawn, missing) |

Checklists follow root hard rule 3: green ticked items, "n / total done", no item locked by another. The Playground
"Run steps" list shows the automatic steps of one run for transparency (decision D-18).
