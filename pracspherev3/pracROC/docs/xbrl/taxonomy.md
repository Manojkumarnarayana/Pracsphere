# XBRL Taxonomy

This document explains what an XBRL taxonomy is, how the taxonomies published by the Ministry of Corporate Affairs (MCA) are organised, which properties of a taxonomy element matter when tagging Indian financial statements, and how PracROC records (or does not yet record) taxonomy information. It is written for engineers who will build the taxonomy store and the mapping workspace of the XBRL module ([PR-030-xbrl](../../specs/PR-030-xbrl/README.md)). For the end-to-end picture start with [architecture.md](architecture.md).

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. What a taxonomy is

A taxonomy is the published dictionary that an XBRL instance document must conform to. It is a set of XML Schema files (`.xsd`) that declare the reportable concepts, plus XLink **linkbases** that describe them:

| Part | Content | Used for |
|---|---|---|
| Schema (`.xsd`) | Element declarations: name, namespace, data type, period type, balance, abstract flag, substitution group | Which facts may exist and what their values look like |
| Label linkbase | Human-readable labels (standard, terse, total, negated), usually in English | Showing concepts to a reviewer in the mapping screen |
| Reference linkbase | Pointers to the authority behind a concept (Schedule III line, Ind AS / AS paragraph) | Helping a reviewer choose the right concept |
| Presentation linkbase | Parent-child tree that mirrors how the statement is laid out | Ordering concepts in the mapping UI; rendering |
| Calculation linkbase | Summation relationships with weights `+1` / `-1` (for example total assets = sum of components) | Arithmetic consistency checks |
| Definition linkbase | Dimensional relationships: hypercubes, dimensions, domains, members | Breakdown by class, segment, related party and similar axes |

A filer chooses one **entry point** (a schema that imports the right subset) and references it from the instance through `link:schemaRef`. See [xml-generation.md](xml-generation.md).

---

## 2. MCA taxonomies (orientation)

The MCA publishes taxonomies aligned to the format of financial statements prescribed by **Schedule III** of the Companies Act 2013. As an orientation only:

| Taxonomy family | Used by | Basis |
|---|---|---|
| Non-Ind AS taxonomy (commonly called the "C&I" or commercial and industrial taxonomy) | Companies preparing financial statements under the Companies (Accounting Standards) Rules (Schedule III Division I) | Accounting Standards (AS) |
| Ind AS taxonomy | Companies required to apply the Companies (Indian Accounting Standards) Rules, 2015 (Schedule III Division II; Division III for non-banking financial companies applying Ind AS) | Ind AS |
| Sector variants | Banking, insurance, power and NBFC presentation formats have had their own taxonomies or treatment; some of these sectors are carved out of XBRL filing altogether | Sector regulators' formats |
| Cost taxonomy | Cost audit reports (CRA-4), a separate filing | Companies (Cost Records and Audit) Rules |

Things an engineer must know:

1. **Taxonomies are versioned.** MCA revises them when Schedule III, Ind AS or AS change, and announces which version applies to which financial years. A financial statement for a given reporting period must be tagged with the taxonomy release prescribed for that period, and an instance filed in an earlier year must remain reproducible with the release it used.
2. **The validation tool is tied to the taxonomy.** MCA publishes its XBRL validation tool and business rules together with the taxonomy release they apply to (see [validation.md](validation.md)). Changing taxonomy version means changing the validation baseline.
3. **Standalone and consolidated** financial statements are tagged separately, each in its own instance document; as published, both are filed through AOC-4 XBRL. Confirm the current form structure before modelling it.
4. **Exact release identifiers, dates and URLs are not recorded in this document.** They belong in the taxonomy store with the MCA notification that announced them.

---

## 3. Element properties that matter

| Property | Values | Why it matters for tagging |
|---|---|---|
| Name and namespace | QName such as `prefix:ConceptName`; the prefix is bound to the taxonomy namespace URI | The identity of the fact. PracROC stores the two parts in `taxonomy_element` and `taxonomy_namespace`. |
| Data type | Monetary (`xbrli:monetaryItemType`), decimal, integer, shares, per-share, percent, string, date, boolean, enumerations, text block (`nonnum:textBlockItemType` or the taxonomy's own text-block type) | Decides whether a unit and `decimals` are required, and how the value is serialised |
| Period type | `instant` (balance sheet items, share counts at a date) or `duration` (profit and loss, cash flow items, most text) | Decides which context a fact can use: a duration fact can never use an instant context |
| Balance | `debit`, `credit` or none (monetary items only) | Drives sign conventions: values are reported in the natural sense of the concept, not with accounting signs (see [tagging.md](tagging.md)) |
| Abstract | `abstract="true"` for headings and structural nodes | Abstract elements organise the presentation tree and can never carry a value. Only concrete elements are mapped. |
| Substitution group | `xbrli:item` for facts; `xbrldt:hypercubeItem` / `xbrldt:dimensionItem` for dimensional structure | Separates reportable concepts from dimensional plumbing |
| Nillable | `true` / `false` | Whether an explicit nil fact is allowed |

### Dimensions

Many disclosures need a breakdown: share capital by class of shares, related-party transactions by party, segment information, property plant and equipment by class of asset. XBRL Dimensions express this without inventing one concept per combination:

- a **hypercube** groups the dimensions that apply to a set of line items;
- an **explicit dimension** (axis) has a domain of predefined **members**;
- a **typed dimension** takes a free value (for example a related party's name);
- a fact is placed on a member through its context's `xbrli:segment` (or `scenario`), so the same concept appears many times with different contexts.

### Extension policy

International filers (for example in US GAAP filings) are allowed to publish company-specific **extension** taxonomies. The MCA regime has, as published, not permitted company extensions: an item without a matching concept is reported through the taxonomy's "other" concepts, dimensional members or text blocks. Treat this as a rule to re-verify against the current MCA XBRL guidance before the mapping workspace enforces it.

---

## 4. How PracROC models this

### 4.1 As built

There is **no taxonomy store**. Taxonomy information exists only as free text on the workspace and on each fact mapping:

| Where | Column | Type | Behaviour as built |
|---|---|---|---|
| `xbrl_workspaces` (`backend/app/models/xbrl_workspace.py`) | `taxonomy_name` | `String(180)`, nullable | Set by the caller on `POST /api/v1/xbrl` or `PATCH /api/v1/xbrl/{workspace_id}` (`XbrlWorkspaceCreate` / `XbrlWorkspaceUpdate` in `backend/app/schemas/xbrl.py`). Not validated. |
| `xbrl_workspaces` | `taxonomy_version` | `String(80)`, nullable | Same. Nothing ties it to a published release or prevents it changing after facts were mapped. |
| `xbrl_fact_mappings` (`backend/app/models/xbrl_fact_mapping.py`) | `taxonomy_element` | `String(240)`, nullable | The concept chosen for a source line. The only check is the `CONCEPT_FORMAT` rule in `backend/app/services/xbrl/validation.py`, which tests the string against a QName regular expression (`_QNAME`); it does not check that the concept exists. |
| `xbrl_fact_mappings` | `taxonomy_namespace` | `String(240)`, nullable | Free text; not used by any check. |

Consequences:

- Period type, data type, balance and abstract flag are unknown to the system, so it cannot detect a duration concept on an instant context, a monetary concept without a unit (other than the generic `UNIT_PRESENT` check on numeric-looking values), or a value on an abstract heading.
- There is no dimension or member column on `xbrl_fact_mappings`; dimensional facts can only be approximated by distinct `context_reference` strings.
- The mapping screen (`#xbrl/mapping` and `#xbrl/<id>/mapping`, `frontend/src/pages/xbrl/XbrlMappingPage.tsx`) is wired to the API, but the concept is a free-text input (hint "Prefixed name, e.g. in-gaap:RevenueFromOperations"); there is no concept picker or label lookup. The "New XBRL Workspace" modal takes `taxonomy_name` and `taxonomy_version` as free text, and `XbrlDashboardPage.tsx` / `XbrlWorkspacePage.tsx` display them as text.
- The dashboard mock screen prompt (`specs/mockscreens/prompts/11-xbrl/xbrl-dashboard.md`) asks for a taxonomy-version column and filter (the dashboard has a Taxonomy column and filter built from the concatenated free-text values); the mapping prompt asks for a taxonomy label column, which needs the label linkbase.

### 4.2 Target taxonomy store (Planned)

The following is a proposal; none of these tables, endpoints or loaders exist.

```text
xbrl_taxonomy_releases      one row per published release: family (IND_AS / NON_IND_AS / ...), version label,
                            entry-point URI, applicable-from / applicable-to reporting periods, MCA notification
                            reference, source archive checksum, status (DRAFT / ACTIVE / RETIRED)
xbrl_taxonomy_concepts      release_id, namespace, name, data_type, period_type, balance, abstract, nillable,
                            substitution_group
xbrl_taxonomy_labels        concept_id, role, language, text
xbrl_taxonomy_relationships release_id, linkbase (presentation / calculation / definition), role URI,
                            from_concept, to_concept, order, weight (calculation), arcrole
```

Rules the store must follow:

1. **Global, not tenant-owned, and immutable once active.** Taxonomy releases are published reference data shared by all tenants; a correction is a new release, never an in-place edit (platform rules 1 and 9).
2. **Loaded from the official archive** with provenance (source file, checksum, load date, loaded by), through a script or admin endpoint guarded by a platform-level permission.
3. **Pinned per workspace.** `xbrl_workspaces` gains a foreign key to the release chosen for the reporting period; the release is proposed from the financial year by a compliance rule (PR-014) and changing it after mapping has started requires an explicit re-mapping step recorded in `xbrl_history`.
4. **Concept references by key.** `xbrl_fact_mappings` references a concept row (and member rows for dimensions) instead of a free-text QName, so validation can use period type, data type and calculation weights.
5. **UI reads concepts from the API.** No component embeds concept names (platform rule 1).

---

## 5. Gaps

| # | Target | As built | Status |
|---|---|---|---|
| 1 | Versioned taxonomy releases with concepts, labels and linkbases | Free-text `taxonomy_name` / `taxonomy_version`; no table, loader or archive | Planned |
| 2 | Release chosen by reporting period through a rule | Caller types the version; no rule in `compliance-rules/` (its sub-folders hold only `.gitkeep` files, plus a README stub) | Planned |
| 3 | Concept existence and property checks (period type, data type, abstract) | Only the QName format check `CONCEPT_FORMAT` | Planned |
| 4 | Dimensions and members on facts | No columns; only free-text `context_reference` | Planned |
| 5 | Extension policy enforced | Not represented | Planned |
| 6 | Taxonomy version locked once mapping starts | `PATCH /api/v1/xbrl/{workspace_id}` can change it at any time without a history row (only `workspace_status` changes are logged) | Planned |

---

## Related

- Sibling docs: [architecture.md](architecture.md), [tagging.md](tagging.md), [validation.md](validation.md), [xml-generation.md](xml-generation.md), [filing-workflow.md](filing-workflow.md)
- Specs: [PR-030-xbrl](../../specs/PR-030-xbrl/README.md), [PR-031-financial-statements](../../specs/PR-031-financial-statements/README.md), [PR-014-compliance-engine](../../specs/PR-014-compliance-engine/README.md), [PR-017-mca-form-engine](../../specs/PR-017-mca-form-engine/README.md)
- Domain docs: [../roc/annual-filing.md](../roc/annual-filing.md), [../mca/forms.md](../mca/forms.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
