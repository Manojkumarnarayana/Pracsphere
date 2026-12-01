# PracGroup acceptance

Sub-app: `apps/group` · API: `backend/app/api/group.py` (`/api/v1/group`) · Spec: `spec/APP-15-GROUP.md` · Known gaps: `spec/11` rows `GAP-GRP-*`
Tests: `backend/tests/acceptance/test_acc_group.py` · UAT: `docs/gap-implementation-1/P2-09/uat/p2-09.uat.spec.ts` (step `group`)

**Proposed status (gap1 P2-09, 2026-11-04): `accepted with known gaps`** · Sai sign-off: _pending_

Why: for companies in one currency, the consolidated trial balance and P&L add the members correctly, posted eliminations remove intercompany balances
and proportionate members are scaled. FX translation, intercompany matching, NCI and run snapshots are not built (R4, logged); the screen already says
"suitable for same-currency/basic consolidation only".

## Business outcomes and checks

Run on the synthetic company `UAT-GAP1-P2-09 Books` plus a second synthetic company of the same organisation (the parent bills the subsidiary 10,000 and
sells 5,000 outside).

| ID | Outcome | Measurable check | Test | Result 2026-11-04 |
|---|---|---|---|---|
| ACC-GRP-01 | The group trial balance adds the members | Total debit = total credit = 25,000; revenue -15,000; expense 10,000 | `test_acc_group_01_consolidated_trial_balance_adds_companies_and_balances` | pass |
| ACC-GRP-02 | Intercompany is eliminated | A draft elimination changes nothing; after posting both, P&L goes from income 15,000 / expenses 10,000 to 5,000 / 0, net profit 5,000 both times; intercompany payable and expense 0; TB still balances | `test_acc_group_02_posted_elimination_removes_intercompany` | pass |
| ACC-GRP-03 | Proportionate members are scaled | A 60 % proportionate subsidiary contributes 6,000 of its 10,000 expense and payable | `test_acc_group_03_proportionate_member_is_scaled` | pass |
| ACC-GRP-04 | Consolidation runs are numbered | Two runs of the same period are versions 1 and 2 | `test_acc_group_04_consolidation_runs_are_versioned` | pass |
| ACC-GRP-05 | A group stays inside its organisation (negative) | A company of another organisation cannot join (403/409); no grant: 403; another organisation cannot read the group's trial balance (403/404) | `test_acc_group_05_other_organisation_refused` | pass |

## Known gaps (do not block the outcomes claimed)

- `GAP-GRP-01`: no FX translation or CTA: members must share the reporting currency.
- `GAP-GRP-02`: no intercompany matching; eliminations are entered by hand.
- `GAP-GRP-03`: no NCI; equity / proportionate methods only scale balances.
- `GAP-GRP-04`: a consolidation run stores no snapshot (a later posting changes a past run's figures).
- `GAP-GRP-05` (new, P2-09): an elimination is posted by whoever drafted it; group eliminations have no maker-checker.

## Not covered

- Multi-currency groups; equity-method accounting.
