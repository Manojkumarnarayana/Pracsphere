# 06 - Acceptance criteria and 07 - Open questions

## 06 Acceptance criteria
| ID | Criterion | FR |
| --- | --- | --- |
| AC-01 | All Lite acceptance criteria (AC-01..AC-12 in Lite spec 06) pass in Studio | inherited |
| AC-02 | Every Home tile and nav item opens its screen; beta/experimental tools show their badge | FR-101 |
| AC-03 | Scan Sequencer on a 6-page fixture reorders to 1,6,2,5,3,4 (fronts + reversed backs) and Save As persists it | FR-102 |
| AC-04 | Pinning a recent file keeps it at the top across restarts | FR-103 |
| AC-05 | Saving a workspace adds a row visible after restart; deleting `studio.db` resets cleanly | FR-105 |
| AC-06 | Without Python, OCR shows a clear "not available" message; app never crashes | FR-114 |
| AC-07 | Redaction shows irreversible confirmation before anything else | FR-113 |
| AC-08 | No network requests during any workflow | NFR |
| AC-09 | `pnpm typecheck`, `pnpm lint`, `pnpm test` (24), `cargo test`, `python -m compileall sidecars/python` pass | - |

AC-03 sequence is the expected output of `buildDuplexSequence` per unit tests (verify against `tests/unit/core.test.ts` if changed).

## 07 Open questions
1. Bundle sidecars via `tauri.conf.json` `resources` and resolve with Tauri's resource dir instead of CWD?
2. Should sidecar non-zero exits return stdout JSON so the UI can show the stub's message?
3. Which beta tools are next to get real engines (README roadmap lists annotation embedding, OCR, compression, redaction, batch runner)?
4. Should settings with no consumer (telemetry, temp cleanup, rendering quality, etc.) be hidden until implemented?
5. Should the duplicated Lite core be extracted into a shared package to stop drift (the print/atomic-write bugs exist in both)?
6. Remove or use the `kv` table, `jobs` module and `security` module.
