export const meta = {
  name: 'pracautomate-phase2',
  description: 'PracAutoMate phase 2: live AI, ClamAV scanner, real token authentication, deferred features, release refresh (PAM-041..050)',
  whenToUse: 'After PAM-000..040 are Done. args: {from:"041", to:"050"} to run a range.',
  phases: [
    { title: 'Execute', detail: 'one agent per batch, strictly sequential' },
    { title: 'Verify', detail: 'independent check of each batch, one repair attempt' },
  ],
}

const STEPS = [
  { id: '041', title: 'Live AI verification (OpenAI)', brief: `The owner supplied an OpenAI key. It is ALREADY in backend/.env (gitignored) as PRACFINANCE_AI_PROVIDER=openai, PRACFINANCE_AI_MODEL=gpt-4o, PRACFINANCE_AI_API_KEY. Never print, log, echo, commit, copy or write the key anywhere else (not into tracker, specs, narratives, test output or fixtures; mask it). Run the ai_live cases with PAM_AI_LIVE=1: TT-PAM-009-L1 (real extraction of generated invoices, key fields must match) and TT-PAM-033-L1 (a real Mate conversation over seeded data). Check the model name works with the adapter (structured JSON output, vision for scanned images); fix adapter incompatibilities with the real API, confirm the injection-defence cases still hold against the real model, record cost per call in the price book (add real prices only if you can state their source and date; otherwise leave empty), and keep total live spend small (a few dollars at most). Add further live cases: scanned-image extraction, a wrong-total invoice, a prompt-injection invoice, Mate refusing cross-company data. Update GAP-PAM-23 from Blocked to Verified (or record exactly what failed), the Live runs table, and the Settings AI panel evidence.` },
  { id: '042', title: 'Malware scanner (ClamAV) installed and enforced', brief: `Install ClamAV on this Windows machine (try winget, then the official installer from clamav.net; verify what you installed). Configure clamd to listen on 127.0.0.1 only, download signatures with freshclam, and start clamd MANUALLY. IMPORTANT: this owner forbids boot/logon-triggered scheduled tasks and autostart on this machine, so create a start script (scripts/start_clamd.ps1) and a stop script, and document them; do not register services or tasks. Wire the existing clamd adapter to the real daemon (INSTREAM over TCP), set scan_policy to enforce for local runs in backend/.env, and make sure documents scan clean/infected/unavailable correctly. Test with the standard EICAR test string (generate it in the test at runtime; never store it as a file in git; a scanner may quarantine it). Live cases: clean file, EICAR rejected and recorded, clamd stopped -> upload refused under enforce (fail closed) with a clear message, large file, scan timeout. Re-test the production startup refusal against a real scanner. Update GAP-PAM-27 and the UI wording ("Scanned by ClamAV <version>, signatures <date>").` },
  { id: '043', title: 'Real authentication', brief: `Replace header-only identity (GAP-SEC-01 / GAP-PAM-28) with real authentication, WITHOUT breaking the other 16 PracFinance apps that still send X-User-Subject. First write an ADR in docs/architecture/PAM-000-DECISIONS.md: password login (argon2id or bcrypt via a vetted library), short-lived signed access tokens plus rotating refresh tokens, token revocation and logout, lockout/rate limit on failed logins, optional TOTP is out of scope. Build in core/auth.py a single resolver that accepts Authorization: Bearer <token> and, only when PRACFINANCE_AUTH_MODE=header (the current default, development only), the legacy X-User-Subject header. Add PRACFINANCE_AUTH_MODE=token which rejects the header entirely; production startup must refuse auth mode header. Add login/refresh/logout/me endpoints, password hashing storage migration, and a set-password admin script (scripts/set_password.py) that takes the password from a prompt or env var, never from a committed file; set the seeded 'admin' user's password locally via that script and report the method, not the password. Switch apps/automate to the login screen + token flow (kept in memory plus refresh handling; no token in localStorage if you can avoid it, otherwise justify). Do not convert the other apps; document how they migrate. Tests: password hashing, token expiry/tamper/replay, refresh rotation reuse detection, lockout, header rejected in token mode, tenant/company checks still enforced on top of identity, route-guard sweep in both modes, Playwright login/logout/expired-session flows. Keep the full regression green in header mode, and run the PAM suites in token mode too. Update GAP-SEC-01 and GAP-PAM-28 honestly (what is closed for PAM, what remains for the other apps).` },
  { id: '044', title: 'Encryption at rest and governed disposal', brief: `Close GAP-PAM-34 and GAP-PAM-35. Application-level encryption at rest for the document store (envelope encryption with a key from environment/secret store, key id stored per blob, rotation procedure, migration of existing blobs, backup/restore compatibility with the PAM-039 tool, performance check). Governed disposal under retention policy: eligibility rules (retention class, legal hold, linked posted vouchers), a disposal request that needs approval through the existing approvals, an irreversible deletion step that leaves an audit record without document content, dry-run mode, and a scheduled job on the existing job runner. Tests include a hold blocking disposal, approval required, and restore-after-key-rotation.` },
  { id: '045', title: 'File formats and foreign currency', brief: `Close GAP-PAM-33 as far as the platform allows. Add legacy .xls reading for statements and documents (a vetted library; validate magic bytes; zip-bomb/size guards equivalent to the xlsx path), and an archive policy decision (accept .zip containing supported files with strict limits and per-member scanning, or keep rejecting with a clear reason; decide and record). Foreign-currency vouchers: check GAP-ACC-03 in spec/11 and the Ledger code. If Ledger can post in a base currency with an exchange rate on the journal, implement FX capture (currency, rate with source and date, base-amount rounding, forex difference line policy) end to end; if Ledger cannot, implement the capture and Tally export of currency/rate and keep posting gated to Review Required, recording precisely why. Tests for rounding, rate-date boundaries, and Tally export of FX vouchers against the live Test company (PAMTEST prefix, cleanup).` },
  { id: '046', title: 'GST completeness', brief: `Close GAP-PAM-45 and GAP-PAM-46 as far as is correct. GSTR-2B: import the remaining sections (ISD, imports of goods, amendments b2ba/cdnra, reverse-charge flags) and match or report them correctly; read all Excel sheets not only B2B. ITC decisions: accepting/reversing credit must create posting proposals that go through the PAM-016 approval-controlled posting (never auto-posted, never filing, never claiming credit on the portal); add the ITC reversal proposals (Rule 37 style 180-day non-payment as a configurable, effective-dated rule; blocked credit categories as data). All rules are versioned data with effective dates and flagged "unreviewed" until a human with tax.approve marks them reviewed (do NOT mark them reviewed yourself). Build the review UI/action for that sign-off. Synthetic fixtures only (no real file exists). Tests across rule versions and effective-date boundaries.` },
  { id: '047', title: 'Ingestion channels: email and cloud storage', brief: `Close GAP-PAM-30. Build the ingestion adapters that were deferred, using the existing adapter/connector registry and credential store (secrets never returned, redacted in logs): (1) email ingestion over IMAP (poll a mailbox folder, attachments go through the normal upload path with scanning, dedup by message-id + hash, mark processed, sender allow-list per company); (2) cloud-storage folder ingestion through an S3-compatible adapter and a local-folder adapter (watch/poll). Each adapter reports "unavailable" honestly when not configured. No real credentials exist: test against in-process fakes (an IMAP test server and a local S3-compatible fake such as moto if installable, otherwise a protocol-level fake) and do NOT use credentials or buckets belonging to other projects (e.g. pracroc-minio). Label them unverified against real providers in the tracker. Settings and Integrations screens get the configuration forms with connection tests.` },
  { id: '048', title: 'Dimensions, allocations and mixing with Payables/Billing', brief: `Address GAP-PAM-31, GAP-PAM-32 and GAP-PAM-42 with the smallest compatible changes to shared modules. First read spec/11 GAP-ACC-04 and the accounting dimensions code and decide in an ADR what is feasible. Target: post cost-centre/branch dimensions on journal lines when the Ledger supports it (a minimal backward-compatible extension to journal lines, with all 15 existing post_journal call sites unchanged by default); make the control-account guard allow safe mixing with Payables/Billing documents for the same party by recording invoice-to-payment allocations through those modules' own services instead of PAM-only decisions, or, if that is unsafe, keep the guard and document exactly why. Any change outside PAM code must be tiny, documented as an integration contract in APP docs, and covered by the existing test suites plus new tests; run the whole legacy suite and show it still matches the 403/57 baseline.` },
  { id: '049', title: 'Scale and operations', brief: `Close GAP-PAM-47 and GAP-PAM-49. Replace the in-process rate limiter with a shared store (Postgres-backed token bucket is acceptable; Redis only if already used by this platform), keeping the limits configurable and measured; run workers as separate processes (scripts/run_pam_worker.py with concurrency limits per job type and graceful shutdown, started manually, no autostart tasks), load test scanned bulk (use generated scanned images/PDFs through Tesseract and, in a small sample, the live LLM), multi-worker contention for the same job (no double execution), the write cost of the migration 122 indexes, and recovery after killing a worker mid-job. Record real numbers and the machine in the tracker.` },
  { id: '050', title: 'Release readiness refresh', brief: `Re-do the release readiness with the new evidence. Update APP-18 section 16 criterion by criterion (what changed since PAM-040), refresh every Blockers row in IMPLEMENTATION_STATUS.md and spec/11 (closed / still open and why), rerun the full integrated regression with --final-build --tally-live and the live AI cases, both in header mode and token mode, plus the coverage gate and dependency audit. Update the README/CLAUDE.md/.env.example/install/troubleshooting guides for ClamAV, auth, encryption, workers and ingestion. Rewrite apps/automate/tests/functional/RELEASE-CHECKLIST.md for the owner (steps requiring a human: Tally Day Book, reviewing GST rule pack, signing). List what genuinely cannot be done by an agent (a real GSTR-2B file, a named GST reviewer, the connector agent over a real WAN, the human checklist) and do not mark those closed. Do not claim production-ready unless every criterion has evidence.` },
]

const a = args || {}
const from = a.from || '041'
const to = a.to || '050'
const selected = STEPS.filter(s => s.id >= from && s.id <= to)
if (!selected.length) return { error: `No batches between ${from} and ${to}` }

const EXEC_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['complete', 'partial', 'blocked'] },
    batches_done: { type: 'array', items: { type: 'string' } },
    tests: { type: 'string' },
    live_runs: { type: 'string' },
    blockers: { type: 'array', items: { type: 'string' } },
    commits: { type: 'array', items: { type: 'string' } },
    summary: { type: 'string' },
  },
  required: ['status', 'batches_done', 'tests', 'blockers', 'summary'],
}
const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    verified: { type: 'boolean' },
    discrepancies: { type: 'array', items: { type: 'string' } },
    tests_rerun: { type: 'string' },
  },
  required: ['verified', 'discrepancies', 'tests_rerun'],
}

const COMMON = `OWNER DECISION 2026-10-12: live Tally testing is parked in the backlog. TallyPrime on this machine is hung at an error window and must NOT be restarted, killed or probed by you (a person will restart it later). Do not run --tally-live or any tally_live case; write the mocked/unit/technical tests as usual, mark every live-Tally case Blocked (backlog: needs TallyPrime restart) in the tracker with the exact command to run later, and do not count it as a failure of your batch. Treat a batch as complete when everything else passes.
Repo: D:/pracspherev3/pracfinance. PracAutoMate phase 2 (batches PAM-041..050), after PAM-000..040 were completed and committed. Read prompts/pracautomate/00-CONTEXT.md (it overrides prompts/pracautomatic.md), apps/automate/IMPLEMENTATION_STATUS.md, spec/APP-18*.md and docs/architecture/PAM-000-DECISIONS.md first.
Rules: unit + technical + functional tests for the batch, written and run, plus the full regression (python scripts/test_pam.py --tier all --regression; start servers one run at a time, the test DB is shared). Add a tracker row for the batch (PAM-0NN), traceability rows, spec/11 updates, and a docs/architecture/PAM-0NN-*.md narrative. Commit only your own files as "PAM-0NN: <objective>" (check git status first; unrelated pracROC files and .claude/ are not yours; never force-push, never push).
Unattended run: where you would ask the owner, take the recommended default and record it in PAM-000-DECISIONS.md under "Phase 2 autonomous decisions". Never fake an external capability; say what is unverified. Live Tally rules from 00-CONTEXT apply (write only to company Test, PAMTEST-<runid>- prefix, clean up, do not delete the five older PAMTEST-probe1 ledgers). Never create boot/logon-triggered scheduled tasks or services on this machine; start things manually via scripts. Secrets (the OpenAI key in backend/.env) must never be printed, logged or committed. Report only what you actually ran.`

const results = []
for (const s of selected) {
  phase('Execute')
  log(`PAM-${s.id}: ${s.title}`)
  const exec = await agent(
    `${COMMON}

Your batch: PAM-${s.id} - ${s.title}.
${s.brief}`,
    { label: `pam-${s.id}`, phase: 'Execute', schema: EXEC_SCHEMA, effort: 'high' },
  )
  if (!exec) { results.push({ batch: s.id, status: 'agent-failed' }); log(`PAM-${s.id}: agent failed. Stopping.`); break }

  phase('Verify')
  const verifyPrompt = (claims) => `Independently verify PracAutoMate batch PAM-${s.id} (${s.title}) in D:/pracspherev3/pracfinance. Do not modify code. Claims: ${JSON.stringify(claims, null, 2)}
Check the tracker row and counts, the named test files exist, git log has the commit(s) and git status shows no stray files of this batch, re-run the batch's tests and the relevant tiers, and scan the diff for secrets (in particular the OpenAI key, which must not appear anywhere in tracked files, docs, logs or test output) and for Tally writes outside company Test. A test that fails in a full run but passes on isolated re-run (3 repeats) is a flake: note it, do not set verified=false for it alone. Set verified=false for a deterministic failure, wrong counts beyond flakes, a leaked secret, or an unsupported claim.`
  const check = await agent(verifyPrompt(exec), { label: `verify-${s.id}`, phase: 'Verify', schema: VERIFY_SCHEMA })
  results.push({ batch: s.id, title: s.title, exec, verify: check })

  let ok = exec.status === 'complete' && check && check.verified
  if (!ok) {
    log(`PAM-${s.id} not clean. One repair attempt.`)
    const fix = await agent(
      `${COMMON}

PAM-${s.id} (${s.title}) did not pass. Executor: ${JSON.stringify(exec, null, 2)}
Verifier: ${JSON.stringify(check, null, 2)}
Finish the batch and fix every failing test or unsupported claim, update tracker/spec/narrative, commit only your own files.`,
      { label: `repair-${s.id}`, phase: 'Execute', schema: EXEC_SCHEMA, effort: 'high' },
    )
    const recheck = fix ? await agent(verifyPrompt(fix), { label: `reverify-${s.id}`, phase: 'Verify', schema: VERIFY_SCHEMA }) : null
    results[results.length - 1].repair = { fix, recheck }
    ok = fix && fix.status === 'complete' && recheck && recheck.verified
  }
  if (!ok) { log(`PAM-${s.id} still not clean after repair. Stopping.`); break }
}
return { range: `${from}..${to}`, results }
