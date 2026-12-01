# PracAutoMate Part 10: Automation Studio and Review Center (PAM-029 → PAM-032)

Read `prompts/pracautomate/00-CONTEXT.md`, PAM-000-DECISIONS (D7), APP-18, `spec/05-IDENTITY-ACCESS-APPROVALS.md`
and the tracker.
**Precondition:** Parts 06, 08 and 09 are done (Part 07 is optional; Tally actions are disabled if it isn't done).
Requirements: pracautomatic.md §6 Modules J and K.

## Batches
- **PAM-029 Automation rule engine:** trigger → conditions → actions rules, stored as versioned
  data. Triggers are document uploaded, statement imported, schedule, and voucher state change. Actions
  call **only existing services** (classify, extract, validate, dedupe, suggest ledger, draft voucher,
  route for approval, post *if the policy allows*, sync to Tally *if configured*). No action bypasses
  validation or approval.
- **PAM-030 Automation Studio UI:** list, create, edit, pause, disable and version rules, with a
  step-by-step builder (a form-based builder is fine; no canvas is needed unless D1 chose one), a
  dry-run against a sample document, and the purchase-invoice example from the vision as a seeded
  *template* (disabled by default).
- **PAM-031 Workflow execution and scheduling:** durable executions on the D7 job runner, per-step
  status, retries with backoff, resume after a crash, an exceptions handoff to the Part 06 queue, and
  execution history.
- **PAM-032 Review and approval center:** a unified queue in `platform/approvals` (documents, field
  corrections, vouchers, reconciliation decisions), reviewer assignment, bulk approve, rejection with a
  reason, escalation by age (a simple timer only; no governance layers), permission-based approval, and
  timestamps and audit. Policy: low-confidence and high-value items always need a human.

## Test scripts
**Unit**
- UT-PAM-029-01 the condition evaluator: every operator (eq, ne, gt, contains, in, is_empty), null
  handling, and AND/OR nesting.
- UT-PAM-029-02 the action whitelist: an unknown action is rejected; "post" without an approval
  step is rejected at rule-save time.
- UT-PAM-029-03 rule versioning: editing creates version n+1, and running executions keep their version.
- UT-PAM-031-01 retry backoff and max attempts. Schedule (cron-like) next-run calculation with an
  injected clock.
- UT-PAM-032-01 escalation due-time calculation. Approval policy routing (amount, confidence, document type).

**Technical**
- TT-PAM-031-01 **crash/resume:** kill the runner after step 4 of the purchase-invoice template →
  restart → it continues from step 5, and there is exactly one draft voucher.
- TT-PAM-031-02 two triggers for the same document at the same time → one execution.
- TT-PAM-029-01 a disabled or paused rule doesn't fire, and re-enabling it doesn't replay old events.
- TT-PAM-032-01 bulk approve 100 items, where the user lacks permission on 5 → 95 approved, 5
  denied with a reason, all audited.
- TT-PAM-032-02 nothing in an automation can post a voucher without an approval record (an attempt
  through the API returns 403/409).
- TT-PAM-031-L1 (`tally_live`) the template with the Tally step enabled → a `PAMTEST-<runid>-`
  voucher reaches Tally company `Test` once, then teardown.

**Functional**
- FT-PAM-030-01 enable the purchase-invoice template → upload an invoice → the execution history
  shows each step → the item lands in the Review Center → approve → posted (→ synced to Tally `Test`
  if configured).
- FT-PAM-030-02 pause the rule → upload → no execution. Resume → new uploads run.
- FT-PAM-030-03 dry-run a rule against a sample document → the steps are previewed and nothing is persisted.
- FT-PAM-032-01 bulk reject 3 items with a reason → all show Rejected with that reason. Assign a
  reviewer → it appears in that reviewer's queue.

Run all tiers and the full regression.

Update the tracker, spec/11 and the narratives. Commit per batch. Finish with the standard report.
