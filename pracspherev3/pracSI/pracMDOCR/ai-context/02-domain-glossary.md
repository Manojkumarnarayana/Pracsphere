# Domain Glossary

| Term | Meaning |
|---|---|
| Job | One submitted file and everything derived from it; number `OCR/<FY>/<seq>` |
| Batch | Several jobs uploaded together with shared defaults |
| Step / checklist | The 9 parts of a job (`stored` ... `deliver`), shown as "n / 9 done"; any order for people, retry alone, mark done by hand |
| Text layer | Machine-readable text already inside a PDF (digitally generated or scanner-OCR'd); used first if it passes the quality test |
| OCR | Optical character recognition of a rendered page image (Tesseract 5) |
| OSD | Tesseract orientation and script detection, used to rotate pages |
| Engine | An OCR or layout library behind the `OcrEngine` / `LayoutEngine` interface |
| Output version | A Markdown version of a job: from the engine or edited by a reviewer |
| Doc type / template | A kind of document (COI, MOA, DIR-3 KYC, ...) with classifier signals and expected fields; per tenant, versioned |
| Field / field type | A typed value extracted from a document (`pan`, `cin`, `date`, `amount`, ...) with confidence, page and box |
| Field rule | Data that finds a field: regex, label anchor, table column, validator or look-alike substitution |
| Correction / suggestion | A reviewer's change to a field; grouped corrections that an admin may promote into a rule |
| Confidence | 0-1 score from source, rule and validator (spec 05 section 7) |
| `waiting_for_human` | Job status when a person must act: review fields, pick a doc type, replace an unreadable file |
| data_class | `public`, `internal`, `client_confidential`, `personal_sensitive` (default); decides where text may go |
| purpose | Why the document is processed (`roc_filing`, `kyc`, ...); DPDP Act purpose limitation |
| Vault token | `pii:<uuid>` reference to a value stored in the pracAI PII vault |
| Masked display | Value with all but the last 4 characters replaced by `•` |
| Reveal | Audited, reasoned fetch of a vault value by a manager |
| Retention / purge / legal hold | Days kept after close (default 90); deletion of files and text; a hold stops deletion |
| Data principal | The person the personal data is about (DPDP Act); found through `party_ids` |
| PAN / TAN | Permanent Account Number `AAAAA9999A` / Tax Deduction Account Number `AAAA99999A` (Income Tax) |
| GSTIN | 15-character GST identification number: state code + PAN + entity number + `Z` + check digit |
| CIN / LLPIN | Company Identification Number (21 characters) / LLP Identification Number `AAA-9999` (MCA) |
| DIN / DPIN | Director / Designated Partner Identification Number, 8 digits |
| DIR-3 KYC | Annual KYC filing for DIN holders with MCA; its attachments carry PAN, Aadhaar, passport, phone, email |
| COI, MOA, AOA | Certificate of Incorporation, Memorandum of Association, Articles of Association |
| REG-06 | GST registration certificate form |
| Webhook | `POST <caller>/api/events/pracsi` telling the calling app a job's result or that it needs a person |
