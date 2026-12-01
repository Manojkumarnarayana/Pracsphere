# LLP contribution

This document explains what "contribution" means for an LLP under the LLP Act 2008 and the LLP Rules 2009: the forms it can take (monetary and non-monetary), the difference between the contribution a partner is obliged to bring and the amount actually received, how non-monetary contribution is valued and disclosed, how contribution and profit sharing change and why every such change is an amendment of the LLP agreement reported in Form 3, and where contribution figures feed other obligations (Form 8, Form 11, audit and certification thresholds, the small-LLP test). It then describes how PracROC records contribution in the PR-008 `llp_contribution_profiles` table and related fields, and what is missing. It is written for engineers new to Indian corporate compliance.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. Contribution instead of share capital

An LLP has no share capital, no shares and no shareholders. What a partner puts into the LLP is a **contribution** (section 32). The LLP agreement states each partner's contribution, and the partner's liability to the LLP is limited to that undertaking. Because there are no shares:

- there is no authorised / issued / paid-up split, no allotment, no share certificate and no share transfer;
- ownership and profit entitlement are whatever the agreement says, and need not be proportional to contribution;
- changing the amount means amending the agreement, not passing a resolution and filing a capital form.

The practical consequence for a filing team is that the "total contribution" figure appears on the LLP master data and on every annual form, and it drives several thresholds (section 4), so it must be kept exact and dated.

## 2. Forms of contribution

Section 32(1) allows contribution in the form of tangible, movable or immovable property, intangible property, or other benefit to the LLP, including:

| Form | Examples | Treatment |
|---|---|---|
| **Monetary** | Cash, bank transfer | Recorded at face value when received. |
| **Non-monetary** | Land, equipment, intellectual property, goodwill, promissory notes, other agreements to contribute cash or property | Must be accounted for and disclosed in the accounts (section 32(2)); rule 23 requires the monetary value of a non-monetary contribution to be determined by a practising Chartered Accountant, a practising Cost Accountant or an approved valuer. |
| **Services** | Contracts for services performed or to be performed | Allowed by section 32(1); valued and disclosed like other non-monetary contribution. |

The incorporation form and Form 3 ask for the total monetary and non-monetary contribution; Form 8 and Form 11 repeat the figures for the year.

## 3. Obligation versus received

Two numbers matter for every partner and for the LLP as a whole:

- **Contribution obligation** (section 33): what the partner has undertaken to bring in under the agreement (section 33(1)). It is enforceable by the LLP, and section 33(2) lets a creditor who extended credit in reliance on the obligation enforce the original obligation even after it has been changed; between the partners it is changed only by amending the agreement.
- **Contribution received**: what has actually been paid in. The gap is "contribution obliged but not yet received"; Form 11 asks for both the obligation and the amount received, and auditors and lenders look at the difference.

```text
Per partner:   obligation (agreement)  ->  received to date  ->  outstanding = obligation - received
LLP total:     sum of obligations       ->  sum received        (split monetary / non-monetary)
```

A profit-sharing ratio is a third, independent figure: the agreement may give a partner a share of profit that differs from their share of contribution, and the ratio for losses may differ from the ratio for profits. In the absence of agreement the First Schedule makes both equal among all partners.

## 4. Why contribution thresholds matter

Several obligations switch on the LLP's contribution or turnover. The numbers below are the figures commonly cited for orientation only; each must be held in a versioned compliance rule and verified before use.

| Obligation | Threshold (orientation) | Provision |
|---|---|---|
| Audit of accounts | Required unless turnover does not exceed ₹40 lakh **or** contribution does not exceed ₹25 lakh in the financial year (an LLP under the threshold may still opt for audit) | Rule 24(8) |
| Certification of Form 11 by a Company Secretary in practice | Required when turnover exceeds ₹5 crore or contribution exceeds ₹50 lakh; otherwise a designated partner certifies | Rule 25(2) |
| Small LLP (lower fees and penalties) | Contribution up to ₹25 lakh and turnover up to ₹40 lakh, with power to raise the limits by notification | Section 2(1)(ta), inserted by the LLP (Amendment) Act 2021 |
| Normal filing fees | LLP fee slabs are based on contribution | LLP Rules, Annexure A (fee rules revised in 2022) |

Because contribution is the trigger, a change in contribution during the year can change which rules apply to that year's Form 8 and Form 11.

## 5. Changing contribution and profit sharing

Any increase or reduction of a partner's contribution, admission of a partner with new contribution, return of contribution on cessation, or change in the profit-sharing ratio is a change to the LLP agreement. The LLP must:

1. execute a supplementary agreement (stamped under the applicable state stamp law — stamp duty on LLP agreements is a state matter and often depends on the contribution amount);
2. file **Form 3** (information with regard to the LLP agreement and changes) within 30 days of the change (section 23(2), rule 21), attaching the supplementary agreement;
3. file **Form 4** as well if the same event admits, retires or re-designates a partner (see [partners.md](partners.md));
4. reflect the new figures in the books and in the next Form 8 and Form 11.

A change filed late attracts additional fees under section 69. A reduction of contribution needs no court or tribunal confirmation of the kind section 66 of the Companies Act requires for a reduction of share capital, but creditors keep their section 33(2) rights and the reduced figure flows into the contribution reported in the next Form 8 and Form 11.

## 6. How PracROC models this

### 6.1 Table `llp_contribution_profiles` (PR-008)

Model `backend/app/models/llp_contribution_profile.py` (`LlpContributionProfile`), created by migration `0008_llp_master.py` with unique constraint `uq_llp_contribution_profiles_tenant_entity` (one row per entity) and indexes on `tenant_id` and `entity_id`:

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | UUID | no | Primary key |
| `tenant_id` | UUID FK `tenants.id` (CASCADE) | no | Indexed |
| `entity_id` | UUID FK `entities.id` (CASCADE) | no | Indexed; entity must have `entity_type == "LLP"` |
| `total_obligation` | Numeric(18, 2) | yes | LLP-level obligation under the agreement |
| `total_contribution_received` | Numeric(18, 2) | yes | LLP-level amount received |
| `monetary_contribution` | Numeric(18, 2) | yes | Split of the received amount |
| `non_monetary_contribution` | Numeric(18, 2) | yes | Split of the received amount; no valuer, valuation date or valuation report fields |
| `created_at`, `updated_at` | timestamps | | `TimestampMixin` |

Nothing checks that `monetary_contribution + non_monetary_contribution == total_contribution_received`, that received does not exceed obligation, or that the LLP total agrees with the partner rows.

### 6.2 Related fields

| Location | Field | Meaning as built |
|---|---|---|
| `llp_partners` (PR-008) | `contribution_amount` Numeric(18, 2) | One figure per partner; the schema does not say whether it is obligation or received, and there is no monetary / non-monetary split per partner |
| `llp_partners` | `profit_share_percent` Numeric(8, 4) | Per-partner profit share; `LlpPartnerCreate` enforces 0 ≤ value ≤ 100 per row, not that rows sum to 100 |
| `llp_profiles` (PR-008) | `total_contribution_text` String(60) | A free-text display value, independent of the numeric profile |
| `entities` (PR-006) | `authorised_capital` String(40) | `AddEntityPage.tsx` relabels this input "Total Contribution (₹)" when the entity type is `LLP`, so an LLP's contribution may also sit in a company-named column |
| `llp_agreements` (PR-008) | `agreement_date`, `effective_date`, `last_amended_date`, `form_3_status`, `form_3_srn`, `document_reference`, `summary` | The single agreement row that a contribution change would amend; `form_3_status` and `form_3_srn` are free text for the latest Form 3 only |
| `llp_compliance_workspaces` (PR-029) | `contribution_compliance_status` String(40), default `"PENDING"` | A per-year flag set by hand; the default checklist item `CONTRIBUTION` ("Verify contribution details", category `CONTRIBUTION`) is its companion |

### 6.3 Endpoints (`backend/app/api/v1/llp_master.py`)

| Method | Path | Authorization | Behaviour |
|---|---|---|---|
| GET | `/api/v1/entities/{entity_id}/llp-contribution-profile` | Tenant member | `get_llp_contribution_profile`; 404 "LLP contribution profile not found" until the row exists |
| PUT | `/api/v1/entities/{entity_id}/llp-contribution-profile` | `require_llp_admin` (`owner`, `admin`, `superuser`) | `upsert_llp_contribution_profile`: creates or overwrites the single row with every field of `LlpContributionProfileUpsert` (all four `Decimal | None`); omitted fields become `null` because `model_dump()` is applied without `exclude_unset` |
| GET / PUT | `/api/v1/entities/{entity_id}/llp-agreement` | as above | Same upsert pattern for `LlpAgreementUpsert` |
| GET | `/api/v1/llp-master/overview` | Tenant member | `total_contribution` per LLP is `total_contribution_received` from the profile when present; otherwise the sum of `contribution_amount` over **active** partners (`status == "ACTIVE"` and no `cessation_date`); `null` when neither exists |

The fallback rule in the overview is asserted by `backend/tests/test_meetings_registers_llp.py::test_llp_overview_counts_active_partners_and_contribution` (an LLP without a profile reports the sum of its active partners' amounts; an LLP with a profile reports `total_contribution_received` even when its partner rows carry no amounts). Tests were not executed in this review.

### 6.4 Frontend

`frontend/src/pages/entities/LlpMasterPage.tsx` (`#entities/<uuid>/llp-master`, wired) calls `getLlpContributionProfile` and `getLlpAgreement` from `frontend/src/api/llpMaster.ts` and renders the read-only cards "Contribution Profile" (Total Obligation, Contribution Received, Monetary, Non-Monetary, or `Empty` "Contribution profile not populated yet") and "LLP Agreement" (dates, Form 3 Status, Form 3 SRN, Document Reference). Values are displayed as the raw decimal strings returned by the API, without currency formatting. There is no edit form and no mutation function in `llpMaster.ts`. `frontend/src/pages/entities/LlpMasterIndexPage.tsx` (`#llp-master`, wired to `listLlpOverview`) shows the overview's `total_contribution` per LLP (formatted as INR) and a "Total Contribution" stat card summing it across LLPs. The mock screen `specs/mockscreens/10-llp/10.3 llp-master.png` asks for a "Contribution" summary card and a "total contribution" field.

## 7. Gaps

1. **No contribution history.** `PUT` overwrites the one row; the previous obligation, received amount and split are lost, and no `*_history` table, actor or effective date exists. A change in contribution — the event that triggers Form 3 — cannot be recorded as an event.
2. **Obligation versus received is incomplete at partner level.** `llp_partners.contribution_amount` is one undefined figure; there are no per-partner obligation, received, outstanding, monetary / non-monetary or valuation fields, so Form 11's partner-wise table cannot be generated from the schema.
3. **No valuation record for non-monetary contribution.** Rule 23 valuation (valuer, date, report) has no fields and no document link.
4. **No reconciliation rules.** Sums (partner amounts versus LLP total, monetary plus non-monetary versus received, profit shares versus 100 %) are not validated anywhere; the three places that hold "total contribution" (`llp_contribution_profiles`, `llp_profiles.total_contribution_text`, `entities.authorised_capital`) can disagree.
5. **No link to Form 3 or the agreement document.** `llp_agreements` holds only the latest `form_3_status` / `form_3_srn` as free text; there is no agreement version list, no `documents` (PR-013) foreign key, no `filing_register` (PR-021) link and no `form-definitions/llp/FORM-3` content (`definition.json` is `{}`).
6. **Thresholds are not rules.** Audit applicability, the Form 11 CS-certification test and the small-LLP test depend on contribution and turnover, but `compliance-rules/llp/` holds only `.gitkeep` and no evaluator exists; nothing derives these flags from the recorded figures.

## Related

- Sibling documents: [overview.md](overview.md), [partners.md](partners.md), [annual-filing.md](annual-filing.md), [forms.md](forms.md)
- Company-side counterpart: [../roc/capital-events.md](../roc/capital-events.md) (share capital events that do not apply to LLPs)
- Specs: [PR-006-entity-master](../../specs/PR-006-entity-master/README.md), [PR-008-llp-master](../../specs/PR-008-llp-master/README.md), [PR-013-documents](../../specs/PR-013-documents/README.md), [PR-014-compliance-engine](../../specs/PR-014-compliance-engine/README.md), [PR-021-filing-register](../../specs/PR-021-filing-register/README.md), [PR-029-llp-compliance](../../specs/PR-029-llp-compliance/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
