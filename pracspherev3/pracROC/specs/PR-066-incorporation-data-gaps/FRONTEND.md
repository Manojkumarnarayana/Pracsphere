# PR-066-incorporation-data-gaps — FRONTEND.md

## 1. Purpose

Hash routes and screens changed by PR-066.

---

## 2. Built

### 2.1 Routes (item 8)

| Hash | Result | Where |
| --- | --- | --- |
| `#companies`, `#companies/` | Redirect to `#entities` | `staticRoutes` in `frontend/src/App.tsx` |
| `#company`, `#company/` | Redirect to `#entities` (`resolvePage` trims the trailing slash) | `staticRoutes` |
| `#companies/new` | Redirect to `#entities/new` | `staticRoutes` |
| `#companies/<uuid>` | Redirect to `#company/<uuid>` (lower-cased) | first entry of `patternRoutes` |
| `#company/<uuid>/...` | Company workspace, unchanged (parsed first by `parseWorkspaceHash`) | `resolvePage` |

All use the existing `Redirect` component (`replaceHash`, no Back step).

### 2.2 Company classification (item 2)

| Screen | Change |
| --- | --- |
| Edit Company Master (`pages/entities/CompanyMasterPage.tsx`, `EditMasterForm`) | Fields `category`, `entity_class`, `sub_category`, `listing_status` are part of `ENTITY_FIELDS` and saved with `updateEntity` (PATCH). They open with `companyClassification(entity, profile)`. The profile PUT no longer sends the copies. |
| Overview Registration card (`pages/entities/EntityDetailsPage.tsx`) | "Category / class" uses `categoryAndClass(entity, profile)` |
| MCA company lookup (`pages/mca-intelligence/CompanyMasterLookupPage.tsx`) | Category, class and listing status read the entity first (previously the profile first) |
| `api/companyMaster.ts` | `upsertCompanyProfile` payload makes the four copies optional |

Shared helper: `pages/entities/components/classification.ts`.

---

### 2.3 Registered and corporate office (item 1)

| Screen / module | Change |
| --- | --- |
| `pages/entities/components/OfficeAddressFields.tsx` (new) | Reusable office block for a form: line 1, line 2, city / locality, district, state (`INDIAN_STATES` select), PIN, country, and optionally effective from, related form, SRN. Values nest under the `name` prop. Required columns become required once any column is typed (or always with `required`). `PinCheck` warns when the PIN is from another state. |
| `pages/entities/components/officeAddress.ts` (new) | `formatAddress` (same output as the backend), `currentOffice`, `registeredOffice`, `currentOfficePeriod`, `officeFormValues`, `officePayload`, `officeEntered`, `officeChanged`, `OFFICE_TYPES` |
| `pages/entities/components/OfficeHistoryTable.tsx` (new) | Office periods table (office, address, from, to / Current, form / SRN), shared by Company Master and the MCA company lookup |
| Edit Company Master (`CompanyMasterPage.tsx`) | Registered Office and Corporate Office blocks, opened with the current address; first registered office defaults to the incorporation date; changed offices saved with `setEntityOffice` after the entity PATCH. Office History card on the page. |
| Overview Registration card (`EntityDetailsPage.tsx`) | "Registered office" row |
| MCA company lookup, AI drafting review, Create Meeting | Registered office read with the shared helpers (the lookup previously took any open office row, of any type) |
| `api/entities.ts` | `setEntityOffice`, `updateEntityAddress`, `OfficeAddressFields`, `OfficeChange`; `district` on `EntityAddress` |

### 2.4 Add Entity, CIN decoder and ROC select (item 3)

| Screen / module | Change |
| --- | --- |
| Add Entity (`pages/entities/AddEntityPage.tsx`) | New fields: Udyam number; Classification card (category, class, sub-category, listing status, NIC code, One Person Company, Section 8; hidden for LLPs); Registered Office & Contact card (`OfficeAddressFields name="registered_office" showChange={false}`, email, phone). A valid CIN is decoded (`decodeCin`); its summary shows under the CIN; empty fields are filled (and the office state); differences are offered with "Use CIN values" / "Keep mine"; decoder warnings shown. The office is sent only when entered. |
| `components/company/RocOfficeSelect.tsx` (new) | Searchable select over `GET /company-reference/roc-offices` (labels include the states). Shows a stored value outside the master as "(legacy value, pick an office)" with a warning; offers a suggestion ("ROC Hyderabad from the CIN · Use it") while empty, from a passed office or from a `state` prop. |
| `components/company/rocOffices.ts` (new) | `rocOfficeOptions`, `isLegacyRocValue`, `defaultOfficeForState`, `officeStates` |
| `pages/entities/components/cinPrefill.ts` (new) | `cinPrefill(decoded, values)` → `{fill, differences}`, `cinSummary`, `CIN_FIELDS` |
| Edit Company Master (`CompanyMasterPage.tsx`) | ROC is a `RocOfficeSelect`, suggesting the office from the CIN |
| Incorporation Company details (`pages/incorporation/components/CompanyDetailsPanel.tsx`) | ROC is a `RocOfficeSelect`, suggesting the office from the registered office state |
| MCA / ROC settings (`pages/settings/McaRocSettingsPage.tsx`) | The hard-coded `ROC_OFFICES` list and the `AutoComplete` are replaced by `RocOfficeSelect` |
| `api/companyReference.ts` (new) | `listRocOffices`, `decodeCin`, `CIN_PATTERN`, types |

### 2.5 Upload dialog, SelectWithOther and form catalogue (item 7)

| Screen / module | Change |
| --- | --- |
| `components/ui/SelectWithOther.tsx` (new) | `SearchSelect` plus an "Other…" option that reveals a text box. Typing in the select only searches, so it can no longer append to a picked value. A stored value not in the list opens under "Other…" with its text; a value differing only in case shows as the listed option without being rewritten. `findListedOption`, `OTHER_VALUE` exported. |
| `hooks/useFormCodeOptions.ts` | Now backed by `GET /mca/form-catalogue` (`listFormCatalogue`); `formCodeOptions(rows)`; `{ withModules: true }` adds Board Meeting, General Meeting, Annual Filing, Share Capital. The duplicate `useModuleOptions` (documents) and the hard-coded `FILING_FORMS` (resolutions) are removed. |
| `UploadDocumentModal` (`pages/documents/components/documentShared.tsx`) | Several files; the same details for every file; one `POST /documents/upload` per file, one after another, each with a progress bar and its result; failed files listed with the error and Retry (files over 25 MB refused before sending); closes only when every file is stored and never navigates (Documents dashboard and the company workspace list stay put). `defaults` gains `document_type`; defaults not in a list show as listed choices. Document Name applies to a single file only. `onClose(created: DocumentRow[])`. Title "Upload Documents". |
| `api/documents.ts` | `uploadDocument(file, fields, onProgress?)`, `MAX_DOCUMENT_UPLOAD_BYTES` |
| `api/mcaForms.ts` | `listFormCatalogue`, `FormCatalogueEntry` |
| `SelectWithOther` sweep | Upload dialog (category, document type, related form / module), Request Document (type), Add Compliance (type, form / regulation), Compliance Rules (module, type, linked form), Reminder Rules (type), Engagement (service), director Appointment (designation, category), Director form (designation), Compliance Status (DIN, KYC, DSC), director disclosures (type, financial year), fixed asset category, meeting and resolution "Form to file" (now from the catalogue), professional appointment type, register entry type, regulatory update (authority, type), impact area, scheme type, share class voting / dividend terms, template category (create dialog and editor), XBRL taxonomy name / version |
| Kept as `AutoComplete` | Free text with suggestions, where the picked text is meant to be edited: meeting venue and chairperson, register party, asset custodian, share transferee name, resubmission SRN, XBRL statement row |

### 2.6 Director without DIN, open issues and person link (item 5)

| Screen / module | Change |
| --- | --- |
| `pages/directors/components/directorHelpers.ts` | `isDinMissing`, `needsDinWarning(person, appointments)` (director, not KMP, appointment in force, no DIN), `NO_DIN_LABEL`, `DIN_MISSING_LABEL`. The DIR-3 KYC page's "No DIN recorded" step uses `isDinMissing` |
| `DinMissingTag.tsx` (new) | Orange "DIN not recorded" badge |
| Directors & KMP list | DIN column shows the badge instead of "-" (in a workspace, for that company's appointments) |
| Director details | Badge next to "DIN: Not recorded"; `PersonLinkPanel` under the designation |
| Shareholder details | `PersonLinkPanel` in Member Profile; Edit Member warns when a same-PAN director was not linked |
| `PersonLinkPanel.tsx` (new) | "Also a shareholder / director: <name>" with Unlink, or "Possible same person" with "Same person, link"; `possibleSamePersonMessage()` used after Add Shareholder, Edit Member and the Director form |
| Overview (`EntityDetailsPage.tsx`) | Open Issues card = overdue items + `open_issues`, hint "n overdue · n data gaps", opens `OpenIssuesDrawer`; Key People cards show every role, the DIN badge, and link to director / shareholder details |
| `pages/entities/components/OpenIssuesDrawer.tsx` (new) | `buildOpenIssues(entityId, items, issues)`; drawer list with links (`navigate`, kept inside the workspace) |
| `api/personLink.ts` (new), `api/entities.ts`, `api/shareholders.ts`, `api/directorsKmp.ts` | Types and calls for the above |

### 2.7 Subscribers' allotment and promoter status (item 4)

| Screen / module | Change |
| --- | --- |
| Share Capital Setup, Opening Shareholding | "Subscribers to Memorandum" opens `SubscriberAllotmentModal` (new subscribers: name, PAN, holder type, class, shares, promoter status, default Promoter; reorder; date of incorporation; folio prefix / next number / digits; Preview Numbers then Record Allotment). When saved holdings have no allotment, "Record Subscribers' Allotment" opens it on those holdings (read-only lines, order and promoter status editable), also from the locked banner of an ACTIVE profile. Table gains Distinctive Nos. and Promoter; a "Subscribers' allotment recorded" note. Add Opening Member and the CSV import (column "Promoter Status", template updated) take a promoter status; saving pending members shows the possible-same-person warning |
| `components/SubscriberAllotmentModal.tsx`, `subscriberAllotment.ts` (new) | Dialog and its pure helpers (`linesFromHoldings`, `moveLine`, `subscriberLineErrors`, `subscriberRequest`, `folioExample`, `needsSubscriberAllotment`) |
| `components/capitalTypes.ts` (new) | `ISSUE_TYPES` (with `SUBSCRIBERS_TO_MEMORANDUM`), `transactionTypeLabel`; PAS-3 candidates unchanged |
| Capital Overview | Recent Allotments lists the subscribers' allotment, with Allottee, Folio and Distinctive Nos.; Shareholding Pattern and Promoter Holding from shares held via `shareholdingPattern` (promoter + promoter group; free text grouped as entered) |
| Shareholders / Members | Promoter filter, tag, stats and donut via `isPromoterStatus`; Add Shareholder takes an optional company, promoter status and folio (first membership, same POST) |
| Shareholder details | Memberships show the promoter label and an Edit (promoter status, folio, member since) that calls the membership PATCH; old free text that maps opens as its value |
| MGT-1 register | Member Type options PROMOTER / PROMOTER_GROUP / NON_PROMOTER; Promoter Holding counts both promoter values |
| `pages/shareholders/components/promoter.ts` (new) | `PROMOTER_STATUS_OPTIONS`, `promoterCode`, `isPromoterStatus`, `promoterLabel`, `shareholdingPattern` |
| `api/shareCapital.ts`, `api/shareholders.ts` | `getSubscribersAllotment`, `recordSubscribersAllotment`, `updateMembership`, `membership` on `createShareholder` |

## 3. Built (item 6)

| Screen / module | Change |
| --- | --- |
| Add Entity | Header action "Create from Incorporation Documents" (keeps a `client_id` from the address) |
| Company Master | Header action "Import from Incorporation Documents" (fills this company) |
| `UploadDocumentModal` | Optional `title`, `intro` and `client_id` default; the import opens it with category INCORPORATION and `related_reference_type` INCORPORATION_IMPORT |
| `#incorporation-imports/<id>` (new, `IncorporationImportReviewPage`) | Documents (recognised type, related form, pages, duplicate file), checks, duplicate company offer, counts, then one table per group (Company, Registered Office, Share Capital, Subscriber n, Director n, Filings, Witness): value read, value on record, source (document, page, excerpt; opens the PDF at that page in a drawer), result tag, accept / correct / reject / undo. Apply is disabled while a differing value is undecided; it confirms counts, then opens the company. Inside a workspace it is a Masters record page (`#company/<id>/open/incorporation-imports/<id>`) |
| `pages/incorporation-import/importModel.ts` (new) | Grouping, labels, value formatting, outcome tags, counts |
| `api/incorporationImport.ts` (new) | Client for the endpoints |

## Related

[TESTING.md](TESTING.md)

_Last reviewed: 2026-10-27._
