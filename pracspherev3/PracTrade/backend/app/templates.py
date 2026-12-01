"""PracTrade work types. Each one is a checklist (HARD RULE 3): steps in any order; the only locks are evidence
(`document` = a PracVault document id, `reference` = a reference number) and maker-checker (`after_review` steps open after
a reviewer other than the preparer approves the `review` step). `hint` is guidance only ("usually ..."), never enforced.

Nothing here is filed with DGFT, ICEGATE or any other portal by PracTrade: the person files and records the reference.
"""
from __future__ import annotations

R = {"key": "review", "title": "Review by a second person", "evidence": "review", "hint": "Maker-checker: not the preparer"}

TEMPLATES: dict[str, dict] = {
    "iec_update": {
        "label": "IEC annual update (DGFT)", "group": "iec", "subject_type": "iec_profile",
        "fields": [{"key": "update_year", "label": "Update year", "type": "number"},
                   {"key": "changes", "label": "Changes to report (or 'none')", "type": "textarea"}],
        "steps": [
            {"key": "check", "title": "IEC details checked against the DGFT portal (address, partners / directors, branches, bank)"},
            {"key": "documents", "title": "Supporting papers for any change collected", "evidence": "document",
             "hint": "Mark not applicable when nothing changed"},
            {"key": "prepare", "title": "Update or confirmation prepared"},
            R,
            {"key": "submit", "title": "Updated / confirmed on the DGFT portal (April to June)", "evidence": "reference",
             "after_review": True, "hint": "Reference = DGFT acknowledgement or request number"},
            {"key": "ack", "title": "Updated IEC print saved in PracVault", "evidence": "document", "after_review": True},
        ],
    },
    "iec_amendment": {
        "label": "IEC modification (DGFT)", "group": "iec", "subject_type": "iec_profile",
        "fields": [{"key": "change", "label": "What changes", "type": "textarea"}],
        "steps": [
            {"key": "documents", "title": "Proof of the change collected (address proof, deed, board resolution, bank letter)",
             "evidence": "document"},
            {"key": "prepare", "title": "Modification application prepared"},
            R,
            {"key": "submit", "title": "Modification filed on the DGFT portal", "evidence": "reference", "after_review": True},
            {"key": "ack", "title": "Modified IEC saved in PracVault", "evidence": "document", "after_review": True},
            {"key": "others", "title": "Other registrations told (AD bank, GST, RCMC, PracLicenses record)",
             "hint": "Usually done after the IEC is modified"},
        ],
    },
    "export_shipment": {
        "label": "Export shipment documents", "group": "shipments", "subject_type": "shipment",
        "fields": [],
        "steps": [
            {"key": "invoice", "title": "Commercial invoice", "evidence": "document"},
            {"key": "packing", "title": "Packing list", "evidence": "document"},
            {"key": "sb", "title": "Shipping bill filed (ICEGATE, by the exporter or customs broker)", "evidence": "reference",
             "hint": "Reference = shipping bill number"},
            {"key": "leo", "title": "Let export order received", "hint": "Enter the LEO date on the shipment"},
            {"key": "bl", "title": "Bill of lading / airway bill", "evidence": "document"},
            {"key": "coo", "title": "Certificate of origin", "evidence": "document",
             "hint": "Mark not applicable when the buyer does not need one"},
            {"key": "insurance", "title": "Insurance certificate", "evidence": "document",
             "hint": "Not applicable when the buyer insures (FOB, CFR)"},
            {"key": "gst", "title": "GST: export under LUT or IGST paid", "evidence": "reference",
             "hint": "Reference = LUT ARN or the IGST invoice; LUT and refunds are kept in PracGST"},
            {"key": "realisation", "title": "Export proceeds realised (e-BRC)", "hint": "Tracked in PracFEMA; status shown on the shipment"},
            {"key": "incentives", "title": "Incentive claims raised (RoDTEP, drawback)", "hint": "Add them under Incentive claims"},
        ],
    },
    "import_shipment": {
        "label": "Import shipment documents", "group": "shipments", "subject_type": "shipment",
        "fields": [],
        "steps": [
            {"key": "invoice", "title": "Supplier's commercial invoice", "evidence": "document"},
            {"key": "packing", "title": "Packing list", "evidence": "document"},
            {"key": "bl", "title": "Bill of lading / airway bill", "evidence": "document"},
            {"key": "coo", "title": "Certificate of origin (for a preferential duty claim)", "evidence": "document",
             "hint": "Not applicable when no preference is claimed"},
            {"key": "boe", "title": "Bill of entry filed", "evidence": "reference", "hint": "Reference = bill of entry number"},
            {"key": "duty", "title": "Customs duty paid", "evidence": "reference", "hint": "Reference = challan / payment number"},
            {"key": "ooc", "title": "Out of charge received", "hint": "Enter the date on the shipment"},
            {"key": "authorisation", "title": "Import debited against an authorisation (AA / EPCG)",
             "hint": "Not applicable for a normal import"},
        ],
    },
    "incentive_claim": {
        "label": "Export incentive claim", "group": "incentives", "subject_type": "incentive_claim",
        "fields": [],
        "steps": [
            {"key": "working", "title": "Claim worked out (rate, FOB, cap) and papers ready", "evidence": "document"},
            R,
            {"key": "file", "title": "Claim filed / scroll generated on ICEGATE", "evidence": "reference", "after_review": True,
             "hint": "Reference = claim, scroll or supplementary claim number"},
            {"key": "credit", "title": "e-scrip / drawback credit received", "evidence": "reference", "after_review": True},
            {"key": "use", "title": "Scrip used against duty or transferred", "hint": "Not applicable for drawback"},
        ],
    },
    "aa_redemption": {
        "label": "Advance Authorisation: EO discharge and redemption", "group": "authorisations", "subject_type": "authorisation",
        "fields": [],
        "steps": [
            {"key": "exports", "title": "Exports against the obligation completed and listed", "hint": "Counted on the authorisation page"},
            {"key": "papers", "title": "Shipping bills, e-BRCs and import bills of entry collected", "evidence": "document"},
            {"key": "certificate", "title": "Chartered accountant / engineer certificate (consumption, value addition)",
             "evidence": "document"},
            R,
            {"key": "apply", "title": "EODC / redemption application filed on the DGFT portal", "evidence": "reference",
             "after_review": True},
            {"key": "eodc", "title": "EODC / redemption letter received", "evidence": "reference", "after_review": True},
            {"key": "bond", "title": "Customs bond / bank guarantee released", "hint": "Usually after the redemption letter"},
        ],
    },
    "epcg_redemption": {
        "label": "EPCG: EO discharge and redemption", "group": "authorisations", "subject_type": "authorisation",
        "fields": [],
        "steps": [
            {"key": "installation", "title": "Installation certificate of the capital goods filed", "evidence": "document",
             "hint": "Usually within months of import; see the citation on the authorisation"},
            {"key": "block1", "title": "Block 1 (years 1-4) exports reviewed", "hint": "Progress is shown on the authorisation"},
            {"key": "exports", "title": "Full export obligation completed and listed"},
            {"key": "papers", "title": "Shipping bills and e-BRCs collected", "evidence": "document"},
            {"key": "certificate", "title": "Chartered accountant certificate (exports, average EO)", "evidence": "document"},
            R,
            {"key": "apply", "title": "EODC / redemption application filed on the DGFT portal", "evidence": "reference",
             "after_review": True},
            {"key": "eodc", "title": "EODC / redemption letter received", "evidence": "reference", "after_review": True},
            {"key": "bond", "title": "Customs bond / bank guarantee released"},
        ],
    },
}
