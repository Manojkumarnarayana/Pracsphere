"""Party master rules (spec 05): entity types, identifiers (formats + checksums), relationships, roles, names.

Pure functions only (no database) so every rule is unit-testable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------- 1. entity types ----------------
ENTITY_TYPES: dict[str, dict] = {
    "individual": {"sub": ["resident", "nri", "foreign_national", "minor"], "pan4": "P", "label": "Individual"},
    "huf": {"sub": [], "pan4": "H", "label": "HUF"},
    "sole_proprietorship": {"sub": [], "pan4": "P", "label": "Sole proprietorship"},
    "partnership_firm": {"sub": ["registered", "unregistered"], "pan4": "F", "label": "Partnership firm"},
    "llp": {"sub": ["indian", "foreign"], "pan4": "F", "label": "LLP"},
    "company": {"sub": ["private_limited", "public_unlisted", "public_listed", "opc", "section_8", "nidhi", "producer",
                        "government", "foreign_company", "unlimited"], "pan4": "C", "label": "Company"},
    "trust": {"sub": ["public_charitable", "private", "religious"], "pan4": "T", "label": "Trust"},
    "society": {"sub": [], "pan4": "ATL", "label": "Society"},
    "cooperative_society": {"sub": [], "pan4": "A", "label": "Co-operative society"},
    "aop": {"sub": [], "pan4": "A", "label": "AOP"},
    "boi": {"sub": [], "pan4": "B", "label": "BOI"},
    "government_body": {"sub": ["central", "state", "psu_department"], "pan4": "G", "label": "Government body"},
    "local_authority": {"sub": ["municipal", "panchayat", "other"], "pan4": "L", "label": "Local authority"},
    "artificial_juridical_person": {"sub": [], "pan4": "J", "label": "Artificial juridical person"},
}
BUSINESS_TYPES = {"sole_proprietorship", "partnership_firm", "llp", "company", "huf", "trust", "society",
                  "cooperative_society", "aop", "boi", "government_body", "local_authority", "artificial_juridical_person"}
SUB_REQUIRED = {"partnership_firm", "company"}

# ---------------- 2. GST state codes ----------------
STATE_CODES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand",
    "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya",
    "18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
    "24": "Gujarat", "25": "Daman and Diu", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra",
    "28": "Andhra Pradesh (old)", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
    "34": "Puducherry", "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh",
    "97": "Other Territory", "99": "Centre Jurisdiction",
}


# ---------------- 3. identifiers ----------------
class IdentifierError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


def _gstin_check_char(first14: str) -> str:
    cs = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    total = 0
    for i, ch in enumerate(first14):
        v = cs.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return cs[(36 - total % 36) % 36]


_VD = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
       [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
       [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
       [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_VP = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
       [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
       [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def verhoeff_ok(num: str) -> bool:
    c = 0
    for i, d in enumerate(reversed(num)):
        c = _VD[c][_VP[i % 8][int(d)]]
    return c == 0


def verhoeff_check_digit(num: str) -> str:
    c = 0
    for i, d in enumerate(reversed(num)):
        c = _VD[c][_VP[(i + 1) % 8][int(d)]]
    inv = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]
    return str(inv[c])


def lei_ok(v: str) -> bool:
    return int("".join(str(int(ch, 36)) for ch in v)) % 97 == 1


@dataclass
class IdSpec:
    pattern: str
    unique: bool
    types: set[str] | None = None  # allowed entity types (None = any)
    single: bool = False  # only one active per party
    free: bool = False  # free text (no upper-casing beyond trim)


ID_TYPES: dict[str, IdSpec] = {
    "PAN": IdSpec(r"^[A-Z]{5}[0-9]{4}[A-Z]$", True, None, True),
    "TAN": IdSpec(r"^[A-Z]{4}[0-9]{5}[A-Z]$", True, BUSINESS_TYPES, True),
    "GSTIN": IdSpec(r"^[0-9]{2}[A-Z0-9]{10}[0-9A-Z][Z0-9A-Z][0-9A-Z]$", True, BUSINESS_TYPES | {"individual"}),
    "CIN": IdSpec(r"^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$", True, {"company"}, True),
    "FCRN": IdSpec(r"^F[0-9]{5}$", True, {"company"}, True),
    "LLPIN": IdSpec(r"^[A-Z]{3}-[0-9]{4}$", True, {"llp"}, True),
    "FLLPIN": IdSpec(r"^F[A-Z]{2}-[0-9]{4}$", True, {"llp"}, True),
    "DIN": IdSpec(r"^[0-9]{8}$", True, {"individual"}, True),
    "DPIN": IdSpec(r"^[0-9]{8}$", True, {"individual"}, True),
    "UDYAM": IdSpec(r"^UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}$", True, BUSINESS_TYPES | {"individual"}),
    "IEC": IdSpec(r"^[A-Z0-9]{10}$", True, BUSINESS_TYPES | {"individual"}),
    "AADHAAR": IdSpec(r"^[2-9][0-9]{11}$", False, {"individual"}, True),
    "PASSPORT": IdSpec(r"^[A-Z0-9]{6,12}$", False, {"individual"}),
    "FIRM_REG": IdSpec(r"^.{1,50}$", False, {"partnership_firm"}, free=True),
    "TRUST_REG": IdSpec(r"^.{1,50}$", False, {"trust"}, free=True),
    "SOCIETY_REG": IdSpec(r"^.{1,50}$", False, {"society"}, free=True),
    "COOP_REG": IdSpec(r"^.{1,50}$", False, {"cooperative_society"}, free=True),
    "REG_12A": IdSpec(r"^.{1,50}$", False, {"trust", "society", "company"}, free=True),
    "REG_80G": IdSpec(r"^.{1,50}$", False, {"trust", "society", "company"}, free=True),
    "CSR_REG": IdSpec(r"^CSR[0-9]{8}$", True, {"trust", "society", "company"}),
    "DARPAN": IdSpec(r"^[A-Z]{2}/[0-9]{4}/[0-9]{7}$", True, {"trust", "society", "company"}),
    "LEI": IdSpec(r"^[A-Z0-9]{18}[0-9]{2}$", True, BUSINESS_TYPES),
    "OTHER": IdSpec(r"^.{1,100}$", False, None, free=True),
}
CIN_STATES = {"AN", "AP", "AR", "AS", "BR", "CH", "CT", "CG", "DD", "DL", "DN", "GA", "GJ", "HP", "HR", "JH", "JK", "KA",
              "KL", "LA", "LD", "MH", "ML", "MN", "MP", "MZ", "NL", "OR", "OD", "PB", "PY", "RJ", "SK", "TG", "TS", "TN",
              "TR", "UP", "UR", "UT", "WB"}
CIN_CLASS = {"PTC": {"private_limited"}, "PLC": {"public_unlisted", "public_listed"}, "OPC": {"opc"}, "NPL": {"section_8"},
             "GOI": {"government"}, "SGC": {"government"}, "FTC": {"foreign_company"}, "FLC": {"foreign_company"},
             "GAP": {"section_8"}, "GAT": {"section_8"}, "ULL": {"unlimited"}, "ULT": {"unlimited"}}


def normalise_value(id_type: str, value: str) -> str:
    v = (value or "").strip()
    spec = ID_TYPES.get(id_type)
    if spec and spec.free:
        return re.sub(r"\s+", " ", v)
    v = re.sub(r"\s+", "", v).upper()
    if id_type == "AADHAAR":
        v = v.replace("-", "")
    return v


@dataclass
class IdCheck:
    value: str  # normalised (Aadhaar: masked)
    warnings: list[str] = field(default_factory=list)
    state_code: str | None = None
    last4: str | None = None


def check_identifier(id_type: str, value: str, entity_type: str, sub_type: str | None = None,
                     party_pan: str | None = None, legal_name: str = "") -> IdCheck:
    """Validate one identifier for a party of `entity_type`. Raises IdentifierError (hard); returns warnings (soft)."""
    spec = ID_TYPES.get(id_type)
    if spec is None:
        raise IdentifierError("invalid_identifier", f"Unknown identifier type {id_type}")
    v = normalise_value(id_type, value)
    if not re.match(spec.pattern, v):
        raise IdentifierError("invalid_identifier", f"{id_type} {('ending ' + v[-4:]) if id_type == 'AADHAAR' else v!r} has the wrong format")
    if spec.types is not None and entity_type not in spec.types:
        raise IdentifierError("invalid_identifier", f"{id_type} does not apply to {ENTITY_TYPES[entity_type]['label']}")
    out = IdCheck(value=v)
    if id_type == "PAN":
        allowed = ENTITY_TYPES[entity_type]["pan4"]
        if v[3] not in allowed:
            raise IdentifierError("pan_type_mismatch", f"PAN 4th character {v[3]!r} does not match {ENTITY_TYPES[entity_type]['label']} (expected {'/'.join(allowed)})")
        if entity_type == "individual" and legal_name:
            surname = legal_name.strip().split()[-1][:1].upper() if legal_name.strip() else ""
            if surname and v[4] != surname and v[4] != legal_name.strip()[:1].upper():
                out.warnings.append("PAN 5th character usually matches the surname initial")
    elif id_type == "GSTIN":
        if v[:2] not in STATE_CODES:
            raise IdentifierError("invalid_identifier", f"GSTIN state code {v[:2]} is not a valid GST state code")
        if _gstin_check_char(v[:14]) != v[14]:
            raise IdentifierError("invalid_identifier", "GSTIN check digit is wrong")
        if party_pan and v[2:12] != party_pan:
            raise IdentifierError("gstin_pan_mismatch", f"GSTIN {v} is not built on the party PAN {party_pan}")
        out.state_code = v[:2]
    elif id_type == "CIN":
        cls = v[12:15]
        if sub_type and cls in CIN_CLASS and sub_type not in CIN_CLASS[cls]:
            out.warnings.append(f"CIN class {cls} does not match company type {sub_type}")
        if v[6:8] not in CIN_STATES:
            out.warnings.append(f"CIN state code {v[6:8]} is not recognised")
    elif id_type == "AADHAAR":
        if not verhoeff_ok(v):
            raise IdentifierError("invalid_identifier", "Aadhaar checksum is wrong")
        out.last4 = v[-4:]
        out.value = "XXXX-XXXX-" + v[-4:]  # the full number is never stored (invariant)
    elif id_type == "LEI":
        if not lei_ok(v):
            raise IdentifierError("invalid_identifier", "LEI check digits are wrong")
    elif id_type == "LLPIN" and legal_name and not legal_name.upper().rstrip(". ").endswith("LLP"):
        out.warnings.append("LLP names usually end with 'LLP'")
    return out


def primary_identifier(idents: list[tuple[str, str]]) -> tuple[str | None, str | None]:
    """[(type, value)] of active identifiers -> (type, value): CIN/LLPIN, else PAN, else first GSTIN."""
    by = {}
    for t, v in idents:
        by.setdefault(t, v)
    for t in ("CIN", "FCRN", "LLPIN", "FLLPIN", "PAN", "GSTIN"):
        if t in by:
            return t, by[t]
    return None, None


# ---------------- 4. names ----------------
_SUFFIXES = ["M/S", "MESSRS", "SHRI", "SMT", "MR", "MRS", "MS", "DR", "PVT", "PRIVATE", "LTD", "LIMITED", "LLP", "CO",
             "COMPANY", "THE"]


def normalise_name(name: str) -> str:
    s = (name or "").upper().replace("M/S", " ").replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    words = [w for w in s.split() if w not in _SUFFIXES]
    return " ".join(words)


def trigrams(s: str) -> set[str]:
    s = f"  {s.lower()} "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def similarity(a: str, b: str) -> float:
    """pg_trgm-compatible trigram similarity on words."""
    ta, tb = set(), set()
    for w in a.split():
        ta |= trigrams(w)
    for w in b.split():
        tb |= trigrams(w)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def name_warnings(entity_type: str, sub_type: str | None, legal_name: str) -> list[str]:
    n = legal_name.upper().replace(".", "").strip()
    w = []
    if entity_type == "company":
        if sub_type == "private_limited" and not re.search(r"(PRIVATE LIMITED|PVT LTD|PRIVATE LTD)$", n):
            w.append("A private company name usually ends with 'Private Limited'")
        elif sub_type in ("public_unlisted", "public_listed") and not n.endswith(("LIMITED", "LTD")):
            w.append("A public company name usually ends with 'Limited'")
        elif sub_type == "opc" and "OPC" not in n:
            w.append("A One Person Company name usually includes '(OPC) Private Limited'")
    if entity_type == "llp" and not n.endswith("LLP"):
        w.append("LLP names usually end with 'LLP'")
    return w


# ---------------- 5. relationships ----------------
ANY = set(ENTITY_TYPES)
NON_INDIVIDUAL = ANY - {"individual"}
REL_TYPES: dict[str, dict] = {
    "director_of": {"inverse": "has_director", "from": {"individual"}, "to": {"company"}},
    "kmp_of": {"inverse": "has_kmp", "from": {"individual"}, "to": {"company", "llp"}},
    "designated_partner_of": {"inverse": "has_designated_partner", "from": {"individual", "company", "llp"}, "to": {"llp"}},
    "partner_in": {"inverse": "has_partner", "from": {"individual", "huf", "company", "llp", "partnership_firm"},
                   "to": {"partnership_firm", "llp"}},
    "proprietor_of": {"inverse": "has_proprietor", "from": {"individual"}, "to": {"sole_proprietorship"}, "one_active_to": True},
    "karta_of": {"inverse": "has_karta", "from": {"individual"}, "to": {"huf"}, "one_active_to": True},
    "coparcener_of": {"inverse": "has_coparcener", "from": {"individual"}, "to": {"huf"}},
    "trustee_of": {"inverse": "has_trustee", "from": {"individual", "company"}, "to": {"trust"}},
    "office_bearer_of": {"inverse": "has_office_bearer", "from": {"individual"}, "to": {"society", "cooperative_society", "trust"}},
    "shareholder_of": {"inverse": "has_shareholder", "from": ANY, "to": {"company"}},
    "member_of": {"inverse": "has_member", "from": ANY, "to": {"aop", "boi", "cooperative_society", "company"}},
    "authorised_signatory_of": {"inverse": "has_authorised_signatory", "from": {"individual"}, "to": NON_INDIVIDUAL},
    "subsidiary_of": {"inverse": "has_subsidiary", "from": {"company", "llp"}, "to": {"company", "llp"}},
    "guardian_of": {"inverse": "has_guardian", "from": {"individual"}, "to": {"individual"}},
    "spouse_of": {"inverse": "spouse_of", "from": {"individual"}, "to": {"individual"}},
    "parent_of": {"inverse": "child_of", "from": {"individual"}, "to": {"individual"}},
    "sibling_of": {"inverse": "sibling_of", "from": {"individual"}, "to": {"individual"}},
    "contact_person_for": {"inverse": "has_contact_person", "from": {"individual"}, "to": ANY},
    "related_to": {"inverse": "related_to", "from": ANY, "to": ANY},
    "auditor_of": {"inverse": "has_auditor", "from": ANY, "to": NON_INDIVIDUAL},
}
ROLES = ["client", "prospect", "vendor", "counterparty", "opposite_party", "contact", "auditor", "banker",
         "employee_link", "self"]
ADDRESS_KINDS = ["registered_office", "principal_place", "additional_place", "communication", "residential", "permanent",
                 "branch"]
CONTACT_KINDS = ["mobile", "phone", "email", "website", "fax"]


def check_relationship(rel_type: str, from_type: str, to_type: str) -> None:
    spec = REL_TYPES.get(rel_type)
    if spec is None:
        raise IdentifierError("relationship_not_allowed", f"Unknown relationship {rel_type}")
    if from_type not in spec["from"] or to_type not in spec["to"]:
        raise IdentifierError("relationship_not_allowed",
                              f"{rel_type.replace('_', ' ')} is not allowed from {ENTITY_TYPES[from_type]['label']} to {ENTITY_TYPES[to_type]['label']}")


def structure_warnings(entity_type: str, sub_type: str | None, incoming: list[dict]) -> list[str]:
    """REL-05 warnings from the party's active incoming relationships [{rel_type, share_percent}]."""
    w = []
    count = lambda t: sum(1 for r in incoming if r["rel_type"] == t)  # noqa: E731
    if entity_type == "company" and sub_type == "private_limited" and count("director_of") < 2:
        w.append("A private company needs at least 2 directors")
    if entity_type == "company" and sub_type in ("public_unlisted", "public_listed") and count("director_of") < 3:
        w.append("A public company needs at least 3 directors")
    if entity_type == "company" and sub_type == "opc" and count("member_of") > 1:
        w.append("A One Person Company has only one member")
    if entity_type == "llp" and count("designated_partner_of") < 2:
        w.append("An LLP needs at least 2 designated partners")
    if entity_type in ("partnership_firm", "llp"):
        shares = [r.get("share_percent") for r in incoming if r["rel_type"] in ("partner_in", "designated_partner_of")]
        if shares and all(s is not None for s in shares) and abs(sum(float(s) for s in shares) - 100) > 0.01:
            w.append(f"Partners' profit shares total {sum(float(s) for s in shares):g}%, not 100%")
    return w
