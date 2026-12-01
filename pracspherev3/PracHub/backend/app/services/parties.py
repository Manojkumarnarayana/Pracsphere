"""Party master operations (spec 05): create, update, identifiers, uniqueness, dedupe, versions, relationships, merge.

Routers stay thin; every rule lives here or in party_rules.py. Callers commit.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from .. import audit
from ..actors import Actor
from ..audit import SystemActor
from ..database import utcnow
from ..models import (ActivityEvent, ClientProfile, DuplicateCandidate, Party, PartyAddress, PartyContact,
                      PartyExternalRef, PartyGroupMember, PartyIdentifier, PartyMergeLog, PartyRelationship, PartyRole,
                      PartyVersion)
from . import party_rules as R


def err(status: int, code: str, message: str, **extra: Any) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message, **extra})


# ---------------- serialisation ----------------
def _d(v):  # noqa: ANN001, ANN202
    return v.isoformat() if hasattr(v, "isoformat") else v


def address_dict(a: PartyAddress) -> dict:
    return {"id": str(a.id), "kind": a.kind, "line1": a.line1, "line2": a.line2, "locality": a.locality, "city": a.city,
            "district": a.district, "state_code": a.state_code, "state_name": R.STATE_CODES.get(a.state_code or "", ""),
            "pincode": a.pincode, "country": a.country, "is_primary": a.is_primary}


def full(p: Party) -> dict:
    cp = p.client_profile
    return {
        "id": str(p.id), "entity_type": p.entity_type, "sub_type": p.sub_type, "legal_name": p.legal_name,
        "display_name": p.display_name, "status": p.status, "under_incorporation": p.under_incorporation,
        "merged_into_id": str(p.merged_into_id) if p.merged_into_id else None,
        "primary_identifier": ({"type": p.primary_identifier_type, "value": p.primary_identifier_value}
                               if p.primary_identifier_type else None),
        "identifiers": [{"id": str(i.id), "type": i.id_type, "value": i.value, "label": i.label, "status": i.status,
                         "is_primary": i.is_primary, "state_code": i.state_code, "valid_from": _d(i.valid_from),
                         "valid_to": _d(i.valid_to)} for i in p.identifiers],
        "date_of_birth_or_incorporation": _d(p.date_of_birth_or_incorporation), "gender": p.gender,
        "father_or_spouse_name": p.father_or_spouse_name, "nationality": p.nationality,
        "residential_status": p.residential_status, "occupation": p.occupation,
        "addresses": [address_dict(a) for a in p.addresses],
        "contacts": [{"id": str(c.id), "kind": c.kind, "value": c.value, "label": c.label, "is_primary": c.is_primary}
                     for c in p.contacts],
        "roles": [{"role": r.role, "since": _d(r.since), "until": _d(r.until), "attributes": r.attributes} for r in p.roles],
        "client_profile": ({"client_code": cp.client_code, "file_no": cp.file_no, "onboarding_date": _d(cp.onboarding_date),
                            "client_status": cp.client_status, "engagement_owner_employee_id": cp.engagement_owner_employee_id,
                            "referral_source": cp.referral_source} if cp else None),
        "kyc": {"verified": p.kyc_verified, "verified_by": p.kyc_verified_by, "verified_at": _d(p.kyc_verified_at), **(p.kyc or {})},
        "tags": p.tags, "notes": p.notes, "version": p.version, "created_at": _d(p.created_at), "updated_at": _d(p.updated_at),
        "created_by": p.created_by, "updated_by": p.updated_by, "completeness": completeness(p),
    }


def snapshot(p: Party) -> dict:
    return {"id": str(p.id), "entity_type": p.entity_type, "sub_type": p.sub_type, "display_name": p.display_name,
            "legal_name": p.legal_name, "status": p.status,
            "primary_identifier": ({"type": p.primary_identifier_type, "value": p.primary_identifier_value}
                                   if p.primary_identifier_type else None),
            "merged_into_id": str(p.merged_into_id) if p.merged_into_id else None, "version": p.version}


def completeness(p: Party) -> list[str]:
    """Recommended-but-missing data (spec 05 s2), shown as 'incomplete' hints, never blocking (decision D-15)."""
    have = {i.id_type for i in p.identifiers if i.status == "active"}
    miss = []
    if p.entity_type != "individual" and "PAN" not in have and not p.under_incorporation:
        miss.append("PAN")
    if p.entity_type == "individual":
        if "PAN" not in have:
            miss.append("PAN")
        if not p.date_of_birth_or_incorporation:
            miss.append("date of birth")
    if p.entity_type == "company" and not have & {"CIN", "FCRN"}:
        miss.append("CIN (or mark under incorporation)" if not p.under_incorporation else "CIN once incorporated")
    if p.entity_type == "llp" and not have & {"LLPIN", "FLLPIN"}:
        miss.append("LLPIN (or mark under incorporation)" if not p.under_incorporation else "LLPIN once incorporated")
    if not p.addresses:
        miss.append("address")
    return miss


# ---------------- loading ----------------
def get_party(db: Session, tenant_id: str, pid: str | uuid.UUID, *, live: bool = False) -> Party:
    try:
        u = pid if isinstance(pid, uuid.UUID) else uuid.UUID(str(pid))
    except ValueError:
        raise err(404, "not_found", "Party not found")
    p = db.scalar(select(Party).where(Party.id == u, Party.tenant_id == tenant_id))
    if p is None:
        raise err(404, "not_found", "Party not found")
    if live and p.status == "merged":
        raise err(409, "party_merged", "This party was merged into another one", merged_into_id=str(p.merged_into_id))
    return p


def resolve_final(db: Session, p: Party) -> Party:
    seen = set()
    while p.merged_into_id and p.id not in seen:
        seen.add(p.id)
        nxt = db.get(Party, p.merged_into_id)
        if nxt is None:
            break
        p = nxt
    return p


# ---------------- versions + events ----------------
def save_version(db: Session, p: Party, actor: Actor, kind: str) -> None:
    db.add(PartyVersion(party_id=p.id, version=p.version, snapshot=full(p), changed_by=actor.label, change_kind=kind))
    p.version += 1
    p.updated_by = actor.label


def _audit_actor(actor: Actor):  # noqa: ANN202
    return actor.user if actor.user is not None else SystemActor(actor.name, "service")


def emit(db: Session, actor: Actor, action: str, p: Party | None, summary: str = "", metadata: dict | None = None,
         entity_type: str = "party", entity_id: str | None = None, label: str | None = None) -> None:
    md = dict(metadata or {})
    if p is not None and "snapshot" not in md and action.startswith("party."):
        md["snapshot"] = snapshot(p)
    audit.record(db, actor=_audit_actor(actor), action=action, entity_type=entity_type,
                 entity_id=entity_id or (str(p.id) if p else ""), label=label or (p.display_name if p else ""),
                 party_id=str(p.id) if p else None, summary=summary, metadata=md, tenant_id=actor.tenant_id)


# ---------------- identifiers ----------------
def _party_pan(p: Party) -> str | None:
    return next((i.value for i in p.identifiers if i.id_type == "PAN" and i.status == "active"), None)


def check_unique(db: Session, tenant_id: str, id_type: str, value: str, p_type: str, exclude: uuid.UUID | None) -> list[str]:
    """409 duplicate_identifier on a clash with a live party (spec 05 s3.3 exceptions). Returns warnings."""
    spec = R.ID_TYPES[id_type]
    if not spec.unique:
        return []
    rows = db.execute(select(PartyIdentifier, Party).join(Party, Party.id == PartyIdentifier.party_id).where(
        PartyIdentifier.tenant_id == tenant_id, PartyIdentifier.id_type == id_type, PartyIdentifier.value == value)).all()
    warns = []
    for ident, other in rows:
        if exclude is not None and other.id == exclude:
            continue
        if other.status == "merged":
            continue
        if ident.status != "active":
            warns.append(f"{id_type} {value} was previously held by {other.display_name} (now {ident.status})")
            continue
        if id_type == "PAN" and {p_type, other.entity_type} <= {"individual", "sole_proprietorship"} and \
                "sole_proprietorship" in {p_type, other.entity_type}:
            warns.append(f"PAN is shared with {other.display_name}; link the proprietor with a 'proprietor of' relationship")
            continue
        raise err(409, "duplicate_identifier", f"{id_type} {value} already belongs to {other.display_name}",
                  existing_party_id=str(other.id), field=id_type)
    return warns


def add_identifier(db: Session, p: Party, id_type: str, value: str, *, label: str = "", is_primary: bool = False,
                   valid_from: date | None = None) -> list[str]:
    id_type = (id_type or "").upper()
    if id_type not in R.ID_TYPES:
        raise err(422, "invalid_identifier", f"Unknown identifier type {id_type}", field=id_type)
    try:
        chk = R.check_identifier(id_type, value, p.entity_type, p.sub_type,
                                 party_pan=_party_pan(p) if id_type == "GSTIN" else None, legal_name=p.legal_name)
    except R.IdentifierError as e:
        raise err(422, e.code, e.message, field=id_type)
    warns = list(chk.warnings)
    spec = R.ID_TYPES[id_type]
    active_same = [i for i in p.identifiers if i.id_type == id_type and i.status == "active"]
    if any(i.value == chk.value for i in active_same):
        return warns  # idempotent
    if spec.single and active_same:
        raise err(409, "identifier_exists", f"{p.display_name} already has an active {id_type}; cancel it first", field=id_type)
    warns += check_unique(db, p.tenant_id, id_type, chk.value, p.entity_type, p.id)
    p.identifiers.append(PartyIdentifier(tenant_id=p.tenant_id, id_type=id_type, value=chk.value, label=label[:100],
                                         state_code=chk.state_code, is_primary=is_primary, valid_from=valid_from,
                                         status="active"))
    if id_type in ("CIN", "LLPIN", "FCRN", "FLLPIN"):
        p.under_incorporation = False
    refresh_primary(p)
    return warns


def refresh_primary(p: Party) -> None:
    t, v = R.primary_identifier([(i.id_type, i.value) for i in p.identifiers if i.status == "active"])
    p.primary_identifier_type, p.primary_identifier_value = t, v


# ---------------- dedupe ----------------
def dedupe(db: Session, tenant_id: str, entity_type: str, name_norm: str, dob: date | None, pincodes: set[str],
           states: set[str], contacts: set[str], exclude: uuid.UUID | None = None) -> list[dict]:
    """Candidates with score >= 0.80 (spec 05 s6), best first."""
    q = select(Party).where(Party.tenant_id == tenant_id, Party.entity_type == entity_type, Party.status != "merged")
    if exclude is not None:
        q = q.where(Party.id != exclude)
    out = []
    for o in db.scalars(q).all():
        reasons, score = [], 0.0
        o_pins = {a.pincode for a in o.addresses if a.pincode}
        o_states = {a.state_code for a in o.addresses if a.state_code}
        same_name = o.name_normalised == name_norm and bool(name_norm)
        if same_name and dob and o.date_of_birth_or_incorporation == dob:
            score, reasons = max(score, 0.95), reasons + ["name_dob"]
        if same_name and pincodes & o_pins:
            score, reasons = max(score, 0.90), reasons + ["name_pincode"]
        if states & o_states and R.similarity(name_norm, o.name_normalised) >= 0.85:
            score, reasons = max(score, 0.85), reasons + ["fuzzy_name_state"]
        if contacts & {c.value.lower() for c in o.contacts}:
            # D-17: exact name + same mobile/e-mail is as strong as name + PIN code; contact alone only queues a review
            score, reasons = max(score, 0.90 if same_name else 0.80), reasons + ["same_contact"]
        if score >= 0.80:
            out.append({"party": snapshot(o), "score": round(score, 3), "reasons": reasons})
    return sorted(out, key=lambda x: -x["score"])


def queue_candidates(db: Session, tenant_id: str, p: Party, cands: list[dict]) -> None:
    for c in cands:
        other = uuid.UUID(c["party"]["id"])
        a, b = sorted([p.id, other], key=str)
        if db.scalar(select(DuplicateCandidate).where(DuplicateCandidate.party_a_id == a, DuplicateCandidate.party_b_id == b)):
            continue
        db.add(DuplicateCandidate(tenant_id=tenant_id, party_a_id=a, party_b_id=b, score=Decimal(str(c["score"])),
                                  reasons=c["reasons"]))


def norm_contact(kind: str, value: str) -> str:
    v = (value or "").strip()
    if kind in ("mobile", "phone"):
        digits = "".join(ch for ch in v if ch.isdigit() or ch == "+")
        if kind == "mobile" and len(digits) == 10 and digits[0] in "6789":
            digits = "+91" + digits
        return digits
    return v.lower() if kind == "email" else v


# ---------------- create / update ----------------
SCALARS = ["sub_type", "legal_name", "display_name", "date_of_birth_or_incorporation", "gender", "father_or_spouse_name",
           "nationality", "residential_status", "occupation", "under_incorporation", "tags", "notes", "kyc"]


def _check_type(entity_type: str, sub_type: str | None) -> None:
    if entity_type not in R.ENTITY_TYPES:
        raise err(422, "invalid_entity_type", f"Unknown entity type {entity_type}", field="entity_type")
    subs = R.ENTITY_TYPES[entity_type]["sub"]
    if sub_type and sub_type not in subs:
        raise err(422, "invalid_sub_type", f"{sub_type} is not a sub-type of {entity_type}", field="sub_type")
    if entity_type in R.SUB_REQUIRED and not sub_type:
        raise err(422, "missing_required_field", f"Choose the {R.ENTITY_TYPES[entity_type]['label'].lower()} type",
                  field="sub_type")


def _tags(tags: list[str] | None) -> list[str]:
    out = []
    for t in tags or []:
        t = " ".join(str(t).lower().split())[:40]
        if t and t not in out:
            out.append(t)
    return out


def next_client_code(db: Session, tenant_id: str, prefix: str) -> str:
    codes = db.scalars(select(ClientProfile.client_code).where(ClientProfile.tenant_id == tenant_id,
                                                               ClientProfile.client_code.like(f"{prefix}%"))).all()
    n = max([int(c[len(prefix):]) for c in codes if c[len(prefix):].isdigit()] or [0]) + 1
    return f"{prefix}{n:04d}"


def set_client_profile(db: Session, p: Party, data: dict, prefix: str) -> None:
    code = (data.get("client_code") or "").strip().upper()
    cp = p.client_profile
    if cp is None:
        code = code or next_client_code(db, p.tenant_id, prefix)
        cp = ClientProfile(party_id=p.id, tenant_id=p.tenant_id, client_code=code)
        p.client_profile = cp
    elif code and code != cp.client_code:
        cp.client_code = code
    if db.scalar(select(ClientProfile).where(ClientProfile.tenant_id == p.tenant_id, ClientProfile.client_code == cp.client_code,
                                             ClientProfile.party_id != p.id)):
        raise err(409, "duplicate_client_code", f"Client code {cp.client_code} is already used", field="client_code")
    for k in ("file_no", "onboarding_date", "client_status", "engagement_owner_employee_id", "referral_source"):
        if k in data and data[k] is not None:
            setattr(cp, k, data[k])
    if not any(r.role == "client" and r.until is None for r in p.roles):
        p.roles.append(PartyRole(tenant_id=p.tenant_id, role="client", since=data.get("onboarding_date") or date.today()))


def add_address(p: Party, a: dict) -> None:
    kind = a.get("kind") or ("residential" if p.entity_type == "individual" else "registered_office")
    if kind not in R.ADDRESS_KINDS:
        raise err(422, "invalid_address", f"Unknown address kind {kind}", field="addresses")
    if not (a.get("line1") or "").strip():
        raise err(422, "invalid_address", "Address line 1 is required", field="addresses")
    pin = (a.get("pincode") or "").strip()
    country = (a.get("country") or "IN").upper()[:2]
    if pin and country == "IN" and not (len(pin) == 6 and pin.isdigit() and pin[0] != "0"):
        raise err(422, "invalid_address", f"PIN code {pin} must be 6 digits", field="pincode")
    sc = (a.get("state_code") or "").strip() or None
    if sc and sc not in R.STATE_CODES:
        raise err(422, "invalid_address", f"Unknown state code {sc}", field="state_code")
    primary = bool(a.get("is_primary")) or not any(x.kind == kind for x in p.addresses)
    if primary:
        for x in p.addresses:
            if x.kind == kind:
                x.is_primary = False
    p.addresses.append(PartyAddress(kind=kind, line1=a["line1"].strip()[:300], line2=(a.get("line2") or "")[:300],
                                    locality=(a.get("locality") or "")[:120], city=(a.get("city") or "")[:120],
                                    district=(a.get("district") or "")[:120], state_code=sc, pincode=pin, country=country,
                                    is_primary=primary))


def add_contact(p: Party, c: dict) -> None:
    kind = c.get("kind")
    if kind not in R.CONTACT_KINDS:
        raise err(422, "invalid_contact", f"Unknown contact kind {kind}", field="contacts")
    v = norm_contact(kind, c.get("value") or "")
    if not v:
        raise err(422, "invalid_contact", "Contact value is required", field="contacts")
    if kind == "email" and ("@" not in v or "." not in v.split("@")[-1]):
        raise err(422, "invalid_contact", f"{v} is not an e-mail address", field="contacts")
    if kind == "mobile" and not (v.startswith("+") and 10 <= len(v) <= 16):
        raise err(422, "invalid_contact", f"{c.get('value')} is not a mobile number", field="contacts")
    if any(x.kind == kind and x.value == v for x in p.contacts):
        return
    primary = bool(c.get("is_primary")) or not any(x.kind == kind for x in p.contacts)
    if primary:
        for x in p.contacts:
            if x.kind == kind:
                x.is_primary = False
    p.contacts.append(PartyContact(kind=kind, value=v, label=(c.get("label") or "")[:100], is_primary=primary))


def create_party(db: Session, actor: Actor, data: dict, *, confirm_new: bool = False, client_prefix: str = "C") -> tuple[Party, list[str]]:
    et, st = data.get("entity_type"), data.get("sub_type") or None
    _check_type(et, st)
    legal = " ".join((data.get("legal_name") or data.get("display_name") or "").split())
    if not legal:
        raise err(422, "missing_required_field", "Name is required", field="legal_name")
    display = " ".join((data.get("display_name") or legal).split())[:200]
    p = Party(id=uuid.uuid4(), tenant_id=actor.tenant_id, entity_type=et, sub_type=st, legal_name=legal[:300], status="active",
              version=1, kyc_verified=False,
              display_name=display, name_normalised=R.normalise_name(legal), created_by=actor.label, updated_by=actor.label,
              nationality=(data.get("nationality") or "IN").upper()[:2], under_incorporation=bool(data.get("under_incorporation")),
              tags=_tags(data.get("tags")), notes=data.get("notes") or "", kyc=data.get("kyc") or {})
    for k in ("date_of_birth_or_incorporation", "gender", "father_or_spouse_name", "residential_status", "occupation"):
        if data.get(k) not in (None, ""):
            setattr(p, k, data[k])
    if et == "individual" and not p.residential_status:
        p.residential_status = "nri" if st == "nri" else "foreign" if st == "foreign_national" else "resident"
    warnings = R.name_warnings(et, st, legal)
    # PAN first so GSTINs can be checked against it
    idents = sorted(data.get("identifiers") or [], key=lambda i: 0 if str(i.get("type", "")).upper() == "PAN" else 1)
    for i in idents:
        warnings += add_identifier(db, p, i.get("type", ""), i.get("value", ""), label=i.get("label", ""),
                                   is_primary=bool(i.get("is_primary")))
    for a in data.get("addresses") or []:
        add_address(p, a)
    for c in data.get("contacts") or []:
        add_contact(p, c)
    for r in data.get("roles") or []:
        role = r.get("role") if isinstance(r, dict) else r
        if role not in R.ROLES:
            raise err(422, "invalid_role", f"Unknown role {role}", field="roles")
        p.roles.append(PartyRole(tenant_id=p.tenant_id, role=role, since=(r.get("since") if isinstance(r, dict) else None) or date.today(),
                                 attributes=(r.get("attributes") if isinstance(r, dict) else None) or {}))
    cands = dedupe(db, p.tenant_id, et, p.name_normalised, p.date_of_birth_or_incorporation,
                   {a.pincode for a in p.addresses if a.pincode}, {a.state_code for a in p.addresses if a.state_code},
                   {c.value.lower() for c in p.contacts})
    strong = [c for c in cands if c["score"] >= 0.85]
    if strong and not confirm_new:
        raise err(409, "possible_duplicate", "This looks like a party that already exists", candidates=strong)
    db.add(p)
    db.flush()
    if data.get("client_profile") is not None or any((r.get("role") if isinstance(r, dict) else r) == "client"
                                                     for r in data.get("roles") or []):
        set_client_profile(db, p, data.get("client_profile") or {}, client_prefix)
    queue_candidates(db, p.tenant_id, p, cands)
    for ref in data.get("external_refs") or []:
        db.add(PartyExternalRef(tenant_id=p.tenant_id, party_id=p.id, source=ref["source"], external_id=str(ref["external_id"])))
    emit(db, actor, "party.created", p, summary=f"Created {R.ENTITY_TYPES[et]['label'].lower()} {p.display_name}",
         metadata={"confirm_new": True} if strong else None)
    for rel in data.get("relationships") or []:
        warnings += add_relationship(db, actor, p, rel)
    return p, warnings


def patch_party(db: Session, actor: Actor, p: Party, data: dict, expected_version: int | None) -> tuple[list[str], list[str]]:
    if p.status == "merged":
        raise err(409, "party_merged", "This party was merged into another one", merged_into_id=str(p.merged_into_id))
    if expected_version is not None and expected_version != p.version:
        raise err(412, "version_conflict", f"The party changed since you loaded it (now version {p.version})", version=p.version)
    if "entity_type" in data and data["entity_type"] != p.entity_type:
        if actor.level != "admin":
            raise err(403, "insufficient_level", "Only an admin can change the entity type")
        _check_type(data["entity_type"], data.get("sub_type", p.sub_type))
    elif "sub_type" in data:
        _check_type(p.entity_type, data["sub_type"])
    updates: dict[str, Any] = {}
    if "entity_type" in data and data["entity_type"] != p.entity_type:
        for i in p.identifiers:
            if i.status == "active" and i.id_type != "AADHAAR":
                try:
                    R.check_identifier(i.id_type, i.value, data["entity_type"], data.get("sub_type", p.sub_type))
                except R.IdentifierError as e:
                    raise err(422, e.code, f"Cannot change type: {e.message}", field=i.id_type)
        updates["entity_type"] = data["entity_type"]
    for k in SCALARS:
        if k in data:
            v = data[k]
            if k in ("legal_name", "display_name"):
                v = " ".join((v or "").split())
                if not v:
                    raise err(422, "missing_required_field", "Name cannot be empty", field=k)
            if k == "tags":
                v = _tags(v)
            if _d(getattr(p, k)) != _d(v):
                updates[k] = v
    if not updates:
        return [], []
    save_version(db, p, actor, "update")
    for k, v in updates.items():
        setattr(p, k, v)
    if "legal_name" in updates:
        p.name_normalised = R.normalise_name(p.legal_name)
    changed = list(updates)
    warnings = R.name_warnings(p.entity_type, p.sub_type, p.legal_name)
    emit(db, actor, "party.updated", p, summary=f"Updated {', '.join(changed)}", metadata={"changed_fields": changed})
    return changed, warnings


# ---------------- relationships ----------------
def rel_dict(r: PartyRelationship, view_from: uuid.UUID | None, other: Party | None) -> dict:
    spec = R.REL_TYPES.get(r.rel_type, {})
    outgoing = view_from is None or r.from_party_id == view_from
    return {"id": str(r.id), "rel_type": r.rel_type, "label": r.rel_type if outgoing else spec.get("inverse", r.rel_type),
            "direction": "outgoing" if outgoing else "incoming", "from_party_id": str(r.from_party_id),
            "to_party_id": str(r.to_party_id), "from_date": _d(r.from_date), "to_date": _d(r.to_date),
            "designation": r.designation, "din_dpin": r.din_dpin,
            "share_percent": float(r.share_percent) if r.share_percent is not None else None,
            "capital_contribution": float(r.capital_contribution) if r.capital_contribution is not None else None,
            "is_signatory": r.is_signatory, "notes": r.notes, "active": r.to_date is None or r.to_date > date.today(),
            "other_party": full(other) if other else None}


def incoming_active(db: Session, pid: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(PartyRelationship).where(PartyRelationship.to_party_id == pid,
                                                      or_(PartyRelationship.to_date.is_(None), PartyRelationship.to_date > date.today()))).all()
    return [{"rel_type": r.rel_type, "share_percent": r.share_percent} for r in rows]


def add_relationship(db: Session, actor: Actor, p: Party, data: dict) -> list[str]:
    """`data` from the point of view of `p`: {rel_type, to_party_id} (p -> other) or {rel_type, from_party_id} (other -> p)."""
    rel = data.get("rel_type")
    if data.get("from_party_id") and not data.get("to_party_id"):
        frm, to = get_party(db, actor.tenant_id, data["from_party_id"], live=True), p
    else:
        frm, to = p, get_party(db, actor.tenant_id, data.get("to_party_id") or "", live=True)
    if frm.id == to.id:
        raise err(422, "relationship_not_allowed", "A party cannot be related to itself")
    try:
        R.check_relationship(rel, frm.entity_type, to.entity_type)
    except R.IdentifierError as e:
        raise err(422, e.code, e.message)
    active = select(PartyRelationship).where(PartyRelationship.rel_type == rel,
                                             or_(PartyRelationship.to_date.is_(None), PartyRelationship.to_date > date.today()))
    if db.scalar(active.where(PartyRelationship.from_party_id == frm.id, PartyRelationship.to_party_id == to.id)):
        raise err(409, "duplicate_relationship", f"{frm.display_name} is already {rel.replace('_', ' ')} {to.display_name}")
    if R.REL_TYPES[rel].get("one_active_to") and db.scalar(active.where(PartyRelationship.to_party_id == to.id)):
        raise err(409, "duplicate_relationship", f"{to.display_name} already has an active {rel.replace('_', ' ')}")
    sp = data.get("share_percent")
    if sp is not None and not (0 <= float(sp) <= 100):
        raise err(422, "invalid_share", "Share percent must be between 0 and 100", field="share_percent")
    r = PartyRelationship(tenant_id=actor.tenant_id, from_party_id=frm.id, to_party_id=to.id, rel_type=rel,
                          from_date=data.get("from_date"), designation=(data.get("designation") or "")[:80],
                          din_dpin=(data.get("din_dpin") or "")[:8],
                          share_percent=Decimal(str(sp)) if sp is not None else None,
                          capital_contribution=Decimal(str(data["capital_contribution"])) if data.get("capital_contribution") is not None else None,
                          is_signatory=bool(data.get("is_signatory")), notes=data.get("notes") or "", created_by=actor.label)
    db.add(r)
    db.flush()
    emit(db, actor, "relationship.created", to, summary=f"{frm.display_name} {rel.replace('_', ' ')} {to.display_name}",
         metadata={"rel_type": rel, "from_party_id": str(frm.id), "to_party_id": str(to.id)}, entity_type="relationship",
         entity_id=str(r.id), label=f"{frm.display_name} -> {to.display_name}")
    return R.structure_warnings(to.entity_type, to.sub_type, incoming_active(db, to.id))


def end_relationship(db: Session, actor: Actor, r: PartyRelationship, on: date | None = None) -> None:
    if r.to_date is not None and r.to_date <= date.today():
        return
    r.to_date = on or date.today()
    to = db.get(Party, r.to_party_id)
    frm = db.get(Party, r.from_party_id)
    emit(db, actor, "relationship.ended", to, summary=f"Ended: {frm.display_name} {r.rel_type.replace('_', ' ')} {to.display_name}",
         metadata={"rel_type": r.rel_type, "from_party_id": str(r.from_party_id), "to_party_id": str(r.to_party_id)},
         entity_type="relationship", entity_id=str(r.id), label=f"{frm.display_name} -> {to.display_name}")


# ---------------- merge ----------------
UNIQUE_SINGLE = {k for k, v in R.ID_TYPES.items() if v.unique and v.single}


def merge_preview(db: Session, tenant_id: str, survivor_id: str, merged_id: str) -> dict:
    s = get_party(db, tenant_id, survivor_id, live=True)
    m = get_party(db, tenant_id, merged_id, live=True)
    if s.id == m.id:
        raise err(422, "merge_blocked", "Choose two different parties")
    s_ids = {i.id_type: i.value for i in s.identifiers if i.status == "active"}
    blocking = [f"{t}: {s_ids[t]} vs {i.value}" for i in m.identifiers if i.status == "active"
                for t in [i.id_type] if t in UNIQUE_SINGLE and t in s_ids and s_ids[t] != i.value]
    if blocking:
        raise err(409, "merge_blocked", "Both parties have different " + ", ".join(blocking), conflicts=blocking)
    if s.entity_type != m.entity_type:
        for i in m.identifiers:
            if i.status == "active" and i.id_type != "AADHAAR":
                try:
                    R.check_identifier(i.id_type, i.value, s.entity_type, s.sub_type)
                except R.IdentifierError as e:
                    raise err(409, "merge_blocked", f"{i.id_type} of the merged party does not fit a {s.entity_type}: {e.message}")
    conflicts = {}
    for k in SCALARS:
        a, b = getattr(s, k), getattr(m, k)
        if b not in (None, "", [], {}) and a != b:
            conflicts[k] = {"survivor": _d(a), "merged": _d(b)}
    rels = db.scalar(select(func.count()).select_from(PartyRelationship).where(
        or_(PartyRelationship.from_party_id == m.id, PartyRelationship.to_party_id == m.id))) or 0
    groups = db.scalar(select(func.count()).select_from(PartyGroupMember).where(PartyGroupMember.party_id == m.id)) or 0
    return {"survivor": snapshot(s), "merged": snapshot(m), "conflicts": conflicts,
            "moves": {"identifiers": len(m.identifiers), "addresses": len(m.addresses), "contacts": len(m.contacts),
                      "roles": len(m.roles), "relationships": rels, "groups": groups}}


def merge(db: Session, actor: Actor, survivor_id: str, merged_id: str, field_choices: dict, reason: str) -> Party:
    preview = merge_preview(db, actor.tenant_id, survivor_id, merged_id)
    s = get_party(db, actor.tenant_id, survivor_id, live=True)
    m = get_party(db, actor.tenant_id, merged_id, live=True)
    save_version(db, s, actor, "merge")
    save_version(db, m, actor, "merged_away")
    for k, choice in (field_choices or {}).items():
        if k in SCALARS and choice == "merged":
            setattr(s, k, getattr(m, k))
    s.name_normalised = R.normalise_name(s.legal_name)
    if m.tags:
        s.tags = _tags(list(s.tags) + list(m.tags))
    have = {(i.id_type, i.value) for i in s.identifiers}
    for i in list(m.identifiers):
        if (i.id_type, i.value) in have:
            continue
        if i.status == "active" and i.id_type in UNIQUE_SINGLE and any(x.id_type == i.id_type and x.status == "active" for x in s.identifiers):
            continue  # same value already checked by preview
        m.identifiers.remove(i)
        i.party_id = s.id
        s.identifiers.append(i)
    for a in list(m.addresses):
        if not any(x.kind == a.kind and x.line1 == a.line1 and x.pincode == a.pincode for x in s.addresses):
            m.addresses.remove(a)
            a.is_primary = a.is_primary and not any(x.kind == a.kind and x.is_primary for x in s.addresses)
            s.addresses.append(a)
    for c in list(m.contacts):
        if not any(x.kind == c.kind and x.value == c.value for x in s.contacts):
            m.contacts.remove(c)
            c.is_primary = c.is_primary and not any(x.kind == c.kind and x.is_primary for x in s.contacts)
            s.contacts.append(c)
    for r in list(m.roles):
        mine = [x for x in s.roles if x.role == r.role]
        if mine:
            x = mine[0]
            x.since = min(x.since, r.since)
            x.until = None if (x.until is None or r.until is None) else max(x.until, r.until)
        else:
            m.roles.remove(r)
            s.roles.append(r)
    if m.client_profile is not None:
        old_code = m.client_profile.client_code
        if s.client_profile is None:
            cp = m.client_profile
            m.client_profile = None
            db.flush()
            s.client_profile = ClientProfile(party_id=s.id, tenant_id=s.tenant_id, client_code=cp.client_code, file_no=cp.file_no,
                                             onboarding_date=cp.onboarding_date, client_status=cp.client_status,
                                             engagement_owner_employee_id=cp.engagement_owner_employee_id,
                                             referral_source=cp.referral_source)
        else:
            m.client_profile = None
            db.add(PartyExternalRef(tenant_id=s.tenant_id, party_id=s.id, source="client_code", external_id=old_code))
    db.flush()
    rel_moved = 0
    for r in db.scalars(select(PartyRelationship).where(or_(PartyRelationship.from_party_id == m.id,
                                                            PartyRelationship.to_party_id == m.id))).all():
        frm = s.id if r.from_party_id == m.id else r.from_party_id
        to = s.id if r.to_party_id == m.id else r.to_party_id
        dup = db.scalar(select(PartyRelationship).where(PartyRelationship.id != r.id, PartyRelationship.from_party_id == frm,
                                                        PartyRelationship.to_party_id == to, PartyRelationship.rel_type == r.rel_type))
        if frm == to or dup is not None:
            db.delete(r)
        else:
            r.from_party_id, r.to_party_id = frm, to
            rel_moved += 1
    groups_moved = 0
    for gm in db.scalars(select(PartyGroupMember).where(PartyGroupMember.party_id == m.id)).all():
        if db.get(PartyGroupMember, (gm.group_id, s.id)) is None:
            db.add(PartyGroupMember(group_id=gm.group_id, party_id=s.id, added_by=actor.label))
            groups_moved += 1
        db.delete(gm)
    db.execute(update(PartyExternalRef).where(PartyExternalRef.party_id == m.id).values(party_id=s.id))
    # engagements are PracHub records, so they move to the survivor with the party (gap1 P1-01)
    from ..models import Engagement
    eng_moved = db.execute(update(Engagement).where(Engagement.party_id == m.id).values(party_id=s.id)).rowcount or 0
    __import__("app.services.notices", fromlist=["x"]).repoint_party(db, m.id, s.id)  # gap1 P1-04: notices follow the survivor
    db.execute(update(DuplicateCandidate).where(or_(DuplicateCandidate.party_a_id == m.id, DuplicateCandidate.party_b_id == m.id),
                                                DuplicateCandidate.status == "open").values(status="merged", reviewed_by=actor.label,
                                                                                           reviewed_at=utcnow()))
    m.status, m.merged_into_id = "merged", s.id
    db.execute(update(Party).where(Party.merged_into_id == m.id).values(merged_into_id=s.id))  # collapse chains
    refresh_primary(s)
    moved = {**preview["moves"], "relationships": rel_moved, "groups": groups_moved, "engagements": eng_moved}
    db.add(PartyMergeLog(tenant_id=actor.tenant_id, survivor_id=s.id, merged_id=m.id, field_choices=field_choices or {},
                         moved_counts=moved, merged_by=actor.label, reason=reason or ""))
    emit(db, actor, "party.merged", s, summary=f"Merged {m.display_name} into {s.display_name}",
         metadata={"survivor_id": str(s.id), "merged_id": str(m.id), "survivor_snapshot": snapshot(s)})
    return s


def is_referenced(db: Session, p: Party) -> list[str]:
    reasons = []
    if p.roles:
        reasons.append("roles")
    if db.scalar(select(func.count()).select_from(PartyRelationship).where(
            or_(PartyRelationship.from_party_id == p.id, PartyRelationship.to_party_id == p.id))):
        reasons.append("relationships")
    if db.scalar(select(func.count()).select_from(ActivityEvent).where(ActivityEvent.party_id == str(p.id),
                                                                       ActivityEvent.app_key != "prachub")):
        reasons.append("activity in other apps")
    if db.scalar(select(func.count()).select_from(PartyExternalRef).where(PartyExternalRef.party_id == p.id)):
        reasons.append("external references")
    from ..models import Engagement
    if db.scalar(select(func.count()).select_from(Engagement).where(Engagement.party_id == p.id)):
        reasons.append("engagements")
    return reasons
