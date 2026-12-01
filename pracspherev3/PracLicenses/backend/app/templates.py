"""PracLicenses playbooks (work types). A job is raised from a playbook, which carries three things:

* the **checklist** (`steps`): done in any order (HARD RULE 3); the only locks are evidence (`document` / `reference`) and
  maker-checker (`after_review` steps open after a reviewer other than the preparer approves);
* the **workflow** (`guide.flow`): the usual order as columns of step keys, drawn as a flow chart; steps in one column
  usually run in parallel. Guidance only, never enforced;
* the **guidance note** (`guide`: summary, key points, SIPOC) and a `guidance` paragraph on steps.

Guidance never states fees or statutory time limits (they differ by state and change); the job's due date and the
licence catalogue (`services/licrules.py`) carry dates. A step may carry a `link` to PracDraftDesk (deep link with the
job's client pre-filled). `VERSION` is recorded on each job raised."""
from __future__ import annotations

from .services.licrules import CATALOGUE

VERSION = 1
FIRM_VERSION = 2  # 2026-11-11: Form 32A step added (Telangana deed registration)
R = {"key": "review", "title": "Review by a second person", "evidence": "review", "hint": "Maker-checker: not the preparer",
     "guidance": "Someone other than the preparer checks the papers against the inputs: names, addresses and dates exactly as in the "
                 "proofs, every signature and witness in place, category and fee right. Filing opens only after this review. If "
                 "something is wrong, note it and leave the review open until it is fixed."}
FEES = ("Fees, late fees and time limits differ by state and change; check them with the authority's current notification "
        "and record the due date on the job.")
TYPES = list(CATALOGUE)
GRANT_FIELDS = [{"key": "license_no", "label": "Licence / registration no. (when granted)"},
                {"key": "valid_from", "label": "Valid from", "type": "date"}, {"key": "valid_until", "label": "Valid until", "type": "date"}]

TEMPLATES: dict[str, dict] = {
    "licence_new": {
        "label": "New licence / registration", "group": "applications", "subject_type": "license",
        "fields": [{"key": "license_type", "label": "Licence", "type": "select", "options": TYPES, "required": True},
                   {"key": "authority", "label": "Authority"}, {"key": "premises", "label": "Premises", "type": "textarea"}, *GRANT_FIELDS],
        "steps": [
            {"key": "eligibility", "title": "Eligibility, category and document list confirmed"},
            {"key": "documents", "title": "Documents collected (constitution, address proof, NOCs, plans, photographs)", "evidence": "document"},
            {"key": "premises", "title": "Premises ready for inspection (display, fire safety, layout)", "hint": "Where the authority inspects"},
            {"key": "prepare", "title": "Application prepared on the portal"},
            R,
            {"key": "submit", "title": "Application submitted", "evidence": "reference", "after_review": True,
             "hint": "Reference = application / acknowledgement number"},
            {"key": "fee", "title": "Fee paid", "evidence": "reference", "after_review": True, "hint": "Reference = challan / UTR"},
            {"key": "inspection", "title": "Inspection / clarification answered", "hint": "Only when the authority asks"},
            {"key": "granted", "title": "Licence received and saved", "evidence": "document",
             "hint": "Fill the licence no. and validity in the details; the licence is added to the register"},
        ],
    },
    "licence_renewal": {
        "label": "Licence renewal", "group": "applications", "subject_type": "license",
        "fields": [{"key": "new_valid_until", "label": "New expiry (blank = one more term)", "type": "date"},
                   {"key": "late_fee", "label": "Late fee paid (Rs)", "type": "number"}],
        "steps": [
            {"key": "confirm", "title": "Client confirms the renewal and the term"},
            {"key": "documents", "title": "Updated documents collected (NOCs, compliance certificates)", "evidence": "document"},
            {"key": "prepare", "title": "Renewal application prepared"},
            R,
            {"key": "submit", "title": "Renewal application submitted", "evidence": "reference", "after_review": True},
            {"key": "fee", "title": "Renewal fee paid", "evidence": "reference", "after_review": True},
            {"key": "renewed", "title": "Renewed licence received and saved", "evidence": "document",
             "hint": "The licence's expiry moves to the new date"},
        ],
    },
    "licence_amendment": {
        "label": "Licence amendment (name, address, partners, capacity, products)", "group": "applications", "subject_type": "license",
        "fields": [{"key": "change", "label": "What changes", "type": "textarea", "required": True}],
        "steps": [
            {"key": "documents", "title": "Documents for the change collected", "evidence": "document"},
            {"key": "prepare", "title": "Amendment application prepared"},
            R,
            {"key": "submit", "title": "Amendment submitted and fee paid", "evidence": "reference", "after_review": True},
            {"key": "amended", "title": "Amended licence received and saved", "evidence": "document"},
            {"key": "register", "title": "Register updated (premises, conditions, other licences that quote it)"},
        ],
    },
    "licence_surrender": {
        "label": "Licence surrender / cancellation", "group": "applications", "subject_type": "license",
        "fields": [{"key": "reason", "label": "Reason", "type": "textarea"}],
        "steps": [
            {"key": "dues", "title": "Dues, returns and pending obligations cleared"},
            {"key": "prepare", "title": "Surrender application prepared"},
            R,
            {"key": "submit", "title": "Surrender submitted", "evidence": "reference", "after_review": True},
            {"key": "accepted", "title": "Surrender / cancellation order received", "evidence": "document",
             "hint": "The licence is marked surrendered"},
        ],
    },
    "inspection_notice": {
        "label": "Inspection / notice from an authority", "group": "regulatory", "subject_type": "license",
        "fields": [{"key": "authority", "label": "Authority"}, {"key": "notice_date", "label": "Notice / inspection date", "type": "date"},
                   {"key": "observations", "label": "Observations / demands", "type": "textarea"}],
        "steps": [
            {"key": "notice", "title": "Notice / inspection report saved", "evidence": "document"},
            {"key": "rectify", "title": "Observations rectified at the premises"},
            {"key": "draft", "title": "Reply / compliance report drafted", "evidence": "document"},
            R,
            {"key": "submit", "title": "Reply submitted", "evidence": "reference", "after_review": True},
            {"key": "closed", "title": "Closure / order received", "evidence": "document"},
        ],
    },
    "periodic_return": {
        "label": "Periodic return under a licence", "group": "regulatory", "subject_type": "license",
        "fields": [{"key": "return_name", "label": "Return"}, {"key": "period", "label": "Period"}],
        "steps": [
            {"key": "data", "title": "Data for the period collected"},
            {"key": "prepare", "title": "Return prepared"},
            R,
            {"key": "file", "title": "Return filed", "evidence": "reference", "after_review": True},
        ],
    },
    "firm_registration": {
        "label": "Registration of a partnership firm (Form No. 1, s.58)", "group": "applications", "subject_type": "license",
        "version": FIRM_VERSION, "party_types": ["partnership_firm"],
        "fields": [
            {"key": "firm_name", "label": "Firm name"},
            {"key": "registrar_office", "label": "Registrar of Firms (office)", "placeholder": "District Registrar, Hyderabad"},
            {"key": "filing_mode", "label": "How it is filed", "type": "select", "options": ["Online portal", "In person / by post"]},
            {"key": "duration", "label": "Duration of the firm", "placeholder": "At will"},
            {"key": "partners_count", "label": "Number of partners", "type": "number"},
        ],
        "guide": {
            "summary": "Registers an existing partnership firm with the state Registrar of Firms under section 58 of the Indian "
                       "Partnership Act, 1932, by filing the statement in Form No. 1 signed by every partner, with the partnership deed.",
            "highlights": [
                "Registration is optional but matters: an unregistered firm and its partners cannot sue third parties or each other "
                "to enforce a contract (section 69). Most banks and GST officers ask for the certificate.",
                "Form No. 1 and the deed must say the same thing: firm name, principal place of business, partners' names and "
                "addresses, date of joining and duration. Generate both in PracDraftDesk from the same PracHub records.",
                "Every partner (or a specially authorised agent) signs Form No. 1, and each declaration is verified before a "
                "witness who is a Gazetted Officer, Advocate, Vakil, Magistrate or Registered Accountant.",
                "In Telangana the deed goes with Form 32A (Registration Act, 1908, s.32A): each partner's photograph, left thumb "
                "impression and signature. The office prepares it with the deed and Form No. 1.",
                "The deed is stamped under the state Stamp Act before it is signed.",
                "The registration number from the certificate goes into PracHub (identifier FIRM_REG) and the firm's sub-type "
                "becomes 'registered'; the certificate is filed to PracVault.",
                "Filing opens only after a reviewer, other than the preparer, approves the job.",
                "Later changes (place of business, name, partners joining or leaving, dissolution) are notified to the Registrar "
                "under sections 60 to 63: raise a 'Changes in a registered firm' job.",
                FEES,
            ],
            "sipoc": {
                "suppliers": ["Partners", "Client's office (address proof)", "Practice team", "Stamp vendor / e-stamp", "Witness (Gazetted Officer, Advocate, Registered Accountant)"],
                "inputs": ["Firm name and business", "Principal and other places of business", "Partners' names, addresses, PAN and ID",
                           "Dates of joining, duration, capital and profit shares", "Proof of the place of business"],
                "process": ["Collect inputs", "Draft and stamp the deed", "Partners sign the deed", "Form No. 1 and declarations",
                            "Witness verification", "Review", "File and pay the fee", "Answer queries", "Certificate"],
                "outputs": ["Stamped and signed partnership deed", "Form No. 1 with verified declarations", "Acknowledgement of filing",
                            "Certificate of registration and registration number"],
                "customers": ["Registrar of Firms", "The firm and its partners", "Banks", "GST and income-tax departments", "PracHub party record"],
            },
            "flow": [["inputs"], ["deed", "documents"], ["stamp"], ["deed_signed", "form1"], ["declarations", "form32a"], ["review"],
                     ["file"], ["queries"], ["certificate"], ["hub", "vault"], ["followups"]],
        },
        "steps": [
            {"key": "inputs", "title": "Collect job inputs", "hint": "Firm, places of business, partners, joining dates, duration",
             "guidance": "Confirm the firm name, the principal place of business and any other places, each partner's full name, "
                         "permanent address and date of joining, the duration of the firm (usually 'at will'), and whether any partner is "
                         "a minor admitted to the benefits of the partnership. The firm and its partners should exist in PracHub "
                         "(partners linked to the firm as 'partner in') so the documents fill in by themselves."},
            {"key": "deed", "title": "Partnership deed drafted", "evidence": "reference", "hint": "Reference = PracDraftDesk draft number",
             "link": {"app": "pracdraftdesk", "template": "partnership_deed", "slot": "firm", "label": "Draft the deed in PracDraftDesk"},
             "guidance": "Generate the deed in PracDraftDesk. Firm name, address and partners come from PracHub; type only the deal "
                         "terms (business, capital, profit and loss shares, commencement date, accounts closing date). Record the "
                         "PracDraftDesk draft number here."},
            {"key": "documents", "title": "Supporting documents collected", "evidence": "document", "hint": "PracVault document id",
             "guidance": "Collect each partner's PAN and identity and address proof, and proof of the principal place of business "
                         "(rent or lease deed or owner's consent, with a recent utility bill). Some Registrars also ask for passport "
                         "photographs. File them to the client's folder in PracVault and record the document id."},
            {"key": "stamp", "title": "Stamp duty paid on the deed", "evidence": "reference", "hint": "Reference = e-stamp certificate number",
             "guidance": "Buy the e-stamp or stamp paper for the deed in the firm's or a partner's name, for the duty set by the state "
                         "Stamp Act. Record the e-stamp certificate number. The deed is printed on, or attached to, the stamp before signing."},
            {"key": "deed_signed", "title": "Deed signed by all partners", "evidence": "document", "hint": "PracVault id of the signed deed",
             "guidance": "All partners sign every page of the deed in the presence of two witnesses. Notarisation is not required by "
                         "the Act but some Registrars and banks ask for it. Upload the signed scan to PracVault."},
            {"key": "form1", "title": "Form No. 1 and declarations prepared", "evidence": "reference", "hint": "Reference = PracDraftDesk draft number",
             "link": {"app": "pracdraftdesk", "template": "firm_registration_form_1", "slot": "firm", "label": "Prepare Form No. 1 in PracDraftDesk"},
             "guidance": "Generate Form No. 1 in PracDraftDesk. It lists the firm, places of business, partners with dates of joining "
                         "and addresses, and the duration, followed by one declaration per partner. The declaration asks for religion: it "
                         "is typed on the form only and is not stored in PracHub. Check it matches the deed word for word."},
            {"key": "declarations", "title": "Form No. 1 signed and declarations verified", "evidence": "document", "hint": "PracVault id of the signed form",
             "guidance": "Every partner (or an agent specially authorised in writing) signs Form No. 1, and each partner's declaration is "
                         "signed in the presence of a witness who is a Gazetted Officer, Advocate, Vakil, Magistrate or Registered "
                         "Accountant. The witness writes their name and designation. Upload the signed form."},
            {"key": "form32a", "title": "Form 32A signed (photographs and left thumb impressions)", "evidence": "document",
             "hint": "PracVault id of the signed Form 32A; N/A where it is not asked",
             "guidance": "Prepare Form 32A (Registration Act, 1908, section 32A) with each partner's name, parentage, age and "
                         "permanent address exactly as in the deed. Each partner pastes a recent passport-size photograph, puts the "
                         "left thumb impression in black ink and signs, before two witnesses. Upload the signed form. Mark the step "
                         "not applicable where the Registrar or Sub-Registrar does not ask for it."},
            R,
            {"key": "file", "title": "Filed with the Registrar of Firms and fee paid", "evidence": "reference", "after_review": True,
             "hint": "Reference = acknowledgement / application number",
             "guidance": "File Form No. 1 with the deed and documents with the Registrar of Firms for the state (online where the "
                         "state has a portal, otherwise in person or by post), and pay the filing fee. Record the acknowledgement or "
                         "application number; it is copied to the licence record."},
            {"key": "queries", "title": "Registrar's queries answered", "hint": "Mark N/A if there were none",
             "guidance": "If the Registrar raises a query or returns the papers, note the query and the reply here and re-submit. "
                         "Mark the step not applicable when there was no query."},
            {"key": "certificate", "title": "Certificate of registration received", "evidence": "reference", "after_review": True,
             "hint": "Reference = registration number",
             "guidance": "When the Registrar enters the firm in the Register of Firms, collect the certificate (acknowledgement of "
                         "registration). Record the registration number; the licence record becomes active with this number and today's date."},
            {"key": "hub", "title": "Registration number recorded in PracHub", "hint": "Identifier FIRM_REG; sub-type 'registered'",
             "guidance": "Open the firm in PracHub, add the identifier FIRM_REG with the registration number and the Registrar's state, "
                         "and change the firm's sub-type to 'registered'. Every other app then shows the firm as registered."},
            {"key": "vault", "title": "Certificate filed to PracVault", "evidence": "document", "hint": "PracVault document id",
             "guidance": "Upload the certificate and the filed set (Form No. 1, deed, acknowledgement) to the client's folder in "
                         "PracVault, shared with the client if they should see it on the portal."},
            {"key": "followups", "title": "Follow-on registrations raised", "hint": "PAN, bank account, GST, Udyam, Shops & Establishments",
             "guidance": "A new firm usually needs its own PAN, a bank account in the firm's name, GST registration if it crosses the "
                         "threshold or trades inter-state, Udyam, Shops and Establishments and a trade licence. Raise each as its own "
                         "job: the PAN as a 'PAN for the entity' job here (it can be applied for on the signed deed, before the "
                         "certificate), GST registration in PracGST. Note here what was raised."},
        ],
    },
    "pan_application": {
        "label": "PAN for the entity (Form 49A)", "group": "applications", "subject_type": "license", "version": VERSION,
        "fields": [
            {"key": "entity_name", "label": "Name exactly as on the deed / certificate"},
            {"key": "date_of_formation", "label": "Date of formation", "type": "date"},
            {"key": "applied_through", "label": "Applied through", "type": "select", "options": ["Protean (NSDL)", "UTIITSL", "Other"]},
            {"key": "ao_code", "label": "AO code", "placeholder": "Area / type / range / number"},
            {"key": "signatory", "label": "Signs for the entity", "placeholder": "Managing partner"},
        ],
        "guide": {
            "summary": "Applies for the Permanent Account Number of a firm, LLP, trust, society or other non-individual entity in "
                       "Form 49A, and records the PAN in PracHub and on the register. A new firm needs its own PAN before it opens a "
                       "bank account, registers for GST or files its return.",
            "highlights": [
                "A partnership firm can apply once the deed is signed: a copy of the deed (or the Registrar's certificate) is the "
                "proof of the firm's identity and address. Registration of the firm is not a precondition.",
                "The name goes exactly as in the deed, and the date of formation is the date the deed gives.",
                "A partner (usually the managing partner) signs for the firm; keep his or her PAN and proofs ready.",
                "Pick the AO code for the place of business with the portal's AO code search.",
                "If the entity will deduct tax at source it also needs a TAN (Form 49B): raise it as its own job.",
                "When the PAN is allotted it goes into PracHub (identifier PAN) and on the register with no expiry.",
                "Submission opens only after a reviewer, other than the preparer, approves the job.",
                FEES,
            ],
            "sipoc": {
                "suppliers": ["Partners / signatory", "Practice team", "Protean or UTIITSL"],
                "inputs": ["Signed deed or registration certificate", "Name, date of formation and address", "Signatory's PAN and ID", "AO code"],
                "process": ["Confirm details", "Collect proofs", "Form 49A", "Review", "Submit and pay", "Send papers or e-sign", "PAN allotted"],
                "outputs": ["Acknowledgement", "PAN and e-PAN card", "PracHub identifier PAN"],
                "customers": ["Income Tax Department", "The entity", "Banks", "GST department", "PracHub party record"],
            },
            "flow": [["inputs"], ["documents"], ["prepare"], ["review"], ["submit"], ["papers"], ["allotted"], ["hub", "vault"]],
        },
        "steps": [
            {"key": "inputs", "title": "Entity details confirmed", "hint": "Name as on the deed, date of formation, address, AO code, signatory",
             "guidance": "Confirm the entity's name exactly as on the deed or certificate, the date of formation, the address for "
                         "communication, the AO code and who signs for it. Check the entity has no PAN already."},
            {"key": "documents", "title": "Proof of the entity collected", "evidence": "document", "hint": "PracVault id of the deed or certificate",
             "guidance": "For a firm: the signed partnership deed or the Registrar's certificate. For an LLP or company: the "
                         "certificate of incorporation. Add the signatory's PAN and identity proof. File them to PracVault."},
            {"key": "prepare", "title": "Form 49A prepared",
             "guidance": "Fill Form 49A on the Protean or UTIITSL portal from the documents. Save the draft for the review."},
            R,
            {"key": "submit", "title": "Submitted and fee paid", "evidence": "reference", "after_review": True, "hint": "Reference = acknowledgement number",
             "guidance": "Submit after the review and pay the fee. Record the 15-digit acknowledgement number."},
            {"key": "papers", "title": "Signed acknowledgement and proofs sent", "hint": "Mark N/A when the application was e-signed",
             "guidance": "Where the application is not e-signed, send the signed acknowledgement with the proofs to the address "
                         "the portal gives, and note the courier reference."},
            {"key": "allotted", "title": "PAN allotted", "evidence": "reference", "after_review": True, "hint": "Reference = the PAN",
             "guidance": "Record the PAN from the allotment letter or e-PAN. It goes on the register as the entity's PAN, with no expiry."},
            {"key": "hub", "title": "PAN recorded in PracHub", "hint": "Identifier PAN on the party",
             "guidance": "Open the entity in PracHub and add the identifier PAN, so GST, bank and tax work fill it in."},
            {"key": "vault", "title": "e-PAN / PAN card filed to PracVault", "evidence": "document", "hint": "PracVault document id",
             "guidance": "Upload the e-PAN or the allotment letter to the client's folder in PracVault."},
        ],
    },
    "firm_changes": {
        "label": "Changes in a registered firm (sections 60 to 63)", "group": "applications", "subject_type": "license",
        "version": VERSION, "party_types": ["partnership_firm"],
        "fields": [
            {"key": "change", "label": "What changed", "type": "select",
             "options": ["Firm name or principal place (s.60)", "Branch opened or closed (s.61)", "Partner's name or address (s.62)",
                         "Partner joined or left (s.63)", "Dissolution (s.63)", "Minor attaining majority (s.63)"]},
            {"key": "effective_date", "label": "Date of the change", "type": "date"},
            {"key": "details", "label": "Details", "type": "textarea"},
        ],
        "guide": {
            "summary": "Notifies the Registrar of Firms of a change in a registered firm so the Register of Firms stays true. The "
                       "statement is signed by the partners as the Act and state rules require.",
            "highlights": [
                "Each kind of change has its own statement under the state rules; check the form number with the Registrar.",
                "A change in constitution (partner joining or retiring) is normally recorded first in a supplementary or "
                "reconstitution deed drafted in PracDraftDesk.",
                "Until the change is recorded, the old particulars bind the firm in dealings with third parties.",
                "After the Registrar records it, update PracHub (partners, address, name) so every app shows the new particulars.",
                FEES,
            ],
            "sipoc": {
                "suppliers": ["Partners", "Practice team", "Registrar of Firms"],
                "inputs": ["Registration number", "What changed and when", "Deed recording the change"],
                "process": ["Deed for the change", "Statement prepared and signed", "Review", "Filed", "Register updated"],
                "outputs": ["Filed statement", "Acknowledgement", "Updated entry in the Register of Firms"],
                "customers": ["Registrar of Firms", "The firm", "Banks and tax departments", "PracHub party record"],
            },
            "flow": [["inputs"], ["deed", "statement"], ["signed"], ["review"], ["file"], ["recorded"], ["hub"]],
        },
        "steps": [
            {"key": "inputs", "title": "Change and its date confirmed",
             "guidance": "Record what changed, the date it took effect and the registration number of the firm."},
            {"key": "deed", "title": "Deed recording the change", "evidence": "reference", "hint": "PracDraftDesk draft number, or N/A",
             "link": {"app": "pracdraftdesk", "template": "reconstitution_of_partnership", "slot": "firm", "label": "Draft in PracDraftDesk"},
             "guidance": "For a partner joining or leaving, draft an admission, retirement or reconstitution deed in PracDraftDesk. "
                         "Mark not applicable for a change that needs no deed (a partner's address, for example)."},
            {"key": "statement", "title": "Statement of the change prepared",
             "guidance": "Prepare the statement in the form the state rules prescribe for this kind of change, matching the deed."},
            {"key": "signed", "title": "Statement signed", "evidence": "document", "hint": "PracVault id of the signed statement",
             "guidance": "The partners sign the statement as required (for a retirement, the retiring partner may give the notice)."},
            R,
            {"key": "file", "title": "Filed with the Registrar", "evidence": "reference", "after_review": True, "hint": "Acknowledgement number",
             "guidance": "File the statement and pay the fee; record the acknowledgement."},
            {"key": "recorded", "title": "Change recorded by the Registrar", "after_review": True,
             "guidance": "Collect the acknowledgement or extract showing the change entered in the Register of Firms and file it to PracVault."},
            {"key": "hub", "title": "PracHub updated",
             "guidance": "Update the firm in PracHub: name, address, partners (relationships 'partner in') or status if dissolved."},
        ],
    },
}


# ---------------- guidance for the general playbooks (steps unchanged; read with each job) ----------------
STEP_GUIDANCE: dict[str, dict[str, str]] = {
    "licence_new": {
        "eligibility": "Confirm which licence applies and its category or class (by turnover, capacity, activity or area), the "
                       "authority and the jurisdiction, and the term to apply for. List the documents this authority asks for.",
        "documents": "Constitution document (deed, certificate of incorporation, registration), PAN, identity and address proof "
                     "of the proprietor, partners or directors, premises proof (sale deed, lease or owner's consent with a utility "
                     "bill), NOCs (fire, pollution, society) and plans or photographs where asked. File them in PracVault.",
        "premises": "Where the authority inspects, make sure the premises match the application: signboard and licence display, "
                    "fire safety equipment, layout, hygiene. Mark not applicable when there is no inspection.",
        "prepare": "Fill the application on the portal (or the prescribed form) from the documents; save a draft copy for the review.",
        "submit": "Submit after the review. Record the application or acknowledgement number; keep the submitted copy.",
        "fee": "Pay the fee shown by the portal for the category and term. Record the challan or UTR number.",
        "inspection": "Answer the authority's queries or inspection observations; note each query and the reply. Mark not "
                      "applicable when none.",
        "granted": "Save the licence to PracVault and fill the licence number and validity in the job details. The licence is "
                   "added to the register (or updated) with its renewal reminder.",
    },
    "licence_renewal": {
        "confirm": "Ask the client whether to renew, for what term, and whether anything changed (premises, partners or "
                   "directors, capacity, products). A change may need an amendment first or with the renewal.",
        "documents": "Collect the documents the renewal asks for: current licence, updated NOCs or compliance certificates.",
        "prepare": "Prepare the renewal on the portal; check the category and term against the current licence.",
        "submit": "Submit after the review; record the acknowledgement number.",
        "fee": "Pay the renewal fee (and any late fee); record the challan or UTR and the late fee in the job details.",
        "renewed": "Save the renewed licence to PracVault. The licence's expiry moves to the new date in the details (or one "
                   "more term by default).",
    },
    "licence_amendment": {
        "documents": "Collect the proof of the change: deed of change, new premises documents, board resolution, revised plans.",
        "prepare": "Prepare the amendment application for exactly what changed.",
        "submit": "Submit after the review and pay the fee; record the acknowledgement.",
        "amended": "Save the amended licence to PracVault.",
        "register": "Update the licence on the register (premises, conditions) and any other licence that quotes the old details.",
    },
    "licence_surrender": {
        "dues": "Clear dues, pending returns and obligations under the licence first; the authority usually checks them.",
        "prepare": "Prepare the surrender application with the reason and the effective date.",
        "submit": "Submit after the review and record the acknowledgement.",
        "accepted": "Save the surrender or cancellation order; the licence is marked surrendered on the register.",
    },
    "inspection_notice": {
        "notice": "Save the notice or inspection report to PracVault and record what is asked and by when (the job's due date).",
        "rectify": "Fix the observations at the premises and keep photographs or certificates as proof.",
        "draft": "Draft the reply or compliance report point by point against the observations.",
        "submit": "Submit after the review; record the reference.",
        "closed": "Save the closure or order. If a penalty is levied, raise a separate job for the payment or appeal.",
    },
    "periodic_return": {
        "data": "Collect the data for the period from the client's records.",
        "prepare": "Prepare the return in the prescribed form or on the portal.",
        "file": "File after the review; record the acknowledgement.",
    },
}

GUIDES: dict[str, dict] = {
    "licence_new": {
        "summary": "A new business licence or registration (trade licence, Shops and Establishments, FSSAI, drug, fire NOC, "
                   "pollution consent and others). Pick the licence in the details; when it is granted the licence goes on the "
                   "register with its renewal reminder and recurring obligations.",
        "highlights": ["The category or class decides the fee, the documents and sometimes the authority: confirm it first.",
                       "Premises proof and NOCs cause most delays; collect them early, in parallel with the application.",
                       "Filing and fee steps open only after a reviewer, other than the preparer, approves.",
                       "Record the licence number and validity in the details before ticking 'Licence received'.", FEES],
        "sipoc": {"suppliers": ["Client", "Landlord / owner", "Practice team", "Licensing authority"],
                  "inputs": ["Constitution and PAN", "Proofs of the people", "Premises proof and NOCs", "Category and term"],
                  "process": ["Eligibility", "Documents", "Premises ready", "Application", "Review", "Submit and pay", "Inspection", "Licence"],
                  "outputs": ["Application acknowledgement", "Licence or registration", "Register entry with renewal reminder"],
                  "customers": ["Licensing authority", "The client", "Inspectors and auditors"]},
        "flow": [["eligibility"], ["documents", "premises"], ["prepare"], ["review"], ["submit", "fee"], ["inspection"], ["granted"]],
    },
    "licence_renewal": {
        "summary": "Renews a licence on the register before it expires. Raised from the licence (Renew) on its renewal date.",
        "highlights": ["Renew before expiry: a lapsed licence may attract a late fee or need a fresh application.",
                       "Check for changes since the last term; a change may need an amendment with the renewal.",
                       "The new expiry goes in the details; the licence on the register takes it when the renewed licence is saved.", FEES],
        "sipoc": {"suppliers": ["Client", "Practice team", "Licensing authority"], "inputs": ["Current licence", "Changes", "Updated NOCs"],
                  "process": ["Confirm", "Documents", "Prepare", "Review", "Submit and pay", "Renewed licence"],
                  "outputs": ["Renewed licence", "New expiry on the register"], "customers": ["Licensing authority", "The client"]},
        "flow": [["confirm"], ["documents", "prepare"], ["review"], ["submit", "fee"], ["renewed"]],
    },
    "licence_amendment": {
        "summary": "Changes a licence: name, address, partners or directors, capacity, products.",
        "highlights": ["Amend before operating with the change; some changes need a fresh licence instead.",
                       "Update every other licence that quotes the old details.", FEES],
        "sipoc": {"suppliers": ["Client", "Practice team"], "inputs": ["Proof of the change", "Current licence"],
                  "process": ["Documents", "Prepare", "Review", "Submit", "Amended licence", "Register"],
                  "outputs": ["Amended licence", "Updated register"], "customers": ["Licensing authority", "The client"]},
        "flow": [["documents", "prepare"], ["review"], ["submit"], ["amended"], ["register"]],
    },
    "licence_surrender": {
        "summary": "Surrenders or cancels a licence the client no longer needs (business closed, premises moved).",
        "highlights": ["Clear dues and pending returns first.", "Keep the surrender order: it ends future obligations.", FEES],
        "sipoc": {"suppliers": ["Client", "Practice team"], "inputs": ["Licence", "Reason and date", "No-dues proof"],
                  "process": ["Dues cleared", "Prepare", "Review", "Submit", "Order"], "outputs": ["Surrender order", "Register marked surrendered"],
                  "customers": ["Licensing authority", "The client"]},
        "flow": [["dues", "prepare"], ["review"], ["submit"], ["accepted"]],
    },
    "inspection_notice": {
        "summary": "Answers an inspection report or a notice from an authority under a licence.",
        "highlights": ["Put the reply date on the job as its due date.", "Answer point by point, with proof of each fix.",
                       "The reply goes only after a reviewer, other than the preparer, approves.", FEES],
        "sipoc": {"suppliers": ["Authority", "Client", "Practice team"], "inputs": ["Notice or report", "Proof of fixes"],
                  "process": ["Save notice", "Rectify", "Draft reply", "Review", "Submit", "Closure"],
                  "outputs": ["Reply", "Closure or order"], "customers": ["Authority", "The client"]},
        "flow": [["notice"], ["rectify", "draft"], ["review"], ["submit"], ["closed"]],
    },
    "periodic_return": {
        "summary": "A recurring return under a licence (annual return, quarterly update). Usually raised from an obligation.",
        "highlights": ["The obligation on the licence carries the due date; the next one is created when this is done.", FEES],
        "sipoc": {"suppliers": ["Client", "Practice team"], "inputs": ["Data for the period"], "process": ["Data", "Prepare", "Review", "File"],
                  "outputs": ["Filed return"], "customers": ["Authority"]},
        "flow": [["data"], ["prepare"], ["review"], ["file"]],
    },
}

for _kind, _g in GUIDES.items():
    TEMPLATES[_kind]["guide"] = _g
    for _s in TEMPLATES[_kind]["steps"]:
        if _s["key"] in STEP_GUIDANCE.get(_kind, {}) and "guidance" not in _s:
            _s["guidance"] = STEP_GUIDANCE[_kind][_s["key"]]
for _t in TEMPLATES.values():
    _t.setdefault("version", VERSION)
