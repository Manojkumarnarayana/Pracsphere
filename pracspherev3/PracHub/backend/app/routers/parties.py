"""Party master API (spec 04 s3). Contract for every PracSphere app."""
from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..actors import Actor, party_access
from ..config import get_settings
from ..database import get_db, utcnow
from ..models import (ActivityEvent, DuplicateCandidate, Party, PartyAddress, PartyContact, PartyGroup, PartyGroupMember,
                      PartyIdentifier, PartyRelationship, PartyRole, PartyVersion)
from ..schemas import (AddressIn, ClientProfileIn, ContactIn, DecisionIn, GroupIn, GroupPatch, IdentifierIn, MembersIn,
                       MergeIn, PartyIn, PartyPatch, RelationshipIn, RelPatch, ResolveIn, RoleIn)
from ..services import feed
from ..services import parties as P
from ..services import party_rules as R
from ..services.search import search as party_search

router = APIRouter()
read = party_access("viewer", "parties:read")
write = party_access("member", "parties:write")
manage = party_access("manager", "parties:write")
admin_only = party_access("admin", "parties:write")


def _hub_level(actor: Actor, minimum: str) -> None:
    """Steward/admin actions need a real PracHub grant (not just another app's grant), or a service key."""
    from ..vendor.pracauth_client import at_least
    if actor.user is not None and not at_least(actor.user.level if actor.user.level != "none" else None, minimum):
        raise P.err(403, "insufficient_level", f"Requires PracHub {minimum} access")


def _out(p: Party, warnings: list[str] | None = None) -> dict:
    d = P.full(p)
    if warnings is not None:
        d["warnings"] = warnings
    return d


# ---------------- meta ----------------
@router.get("/meta/party")
def meta():
    """Enums for forms and other apps (public)."""
    return {
        "entity_types": [{"value": k, "label": v["label"], "sub_types": v["sub"], "pan_4th_char": v["pan4"],
                          "sub_type_required": k in R.SUB_REQUIRED} for k, v in R.ENTITY_TYPES.items()],
        "id_types": [{"value": k, "pattern": v.pattern, "unique": v.unique, "single": v.single,
                      "entity_types": sorted(v.types) if v.types else None} for k, v in R.ID_TYPES.items()],
        "rel_types": [{"value": k, "inverse": v["inverse"], "from": sorted(v["from"]), "to": sorted(v["to"])}
                      for k, v in R.REL_TYPES.items()],
        "roles": R.ROLES, "address_kinds": R.ADDRESS_KINDS, "contact_kinds": R.CONTACT_KINDS,
        "state_codes": [{"code": k, "name": v} for k, v in R.STATE_CODES.items()],
    }


# ---------------- read ----------------
@router.get("/parties")
def list_parties(actor: Actor = Depends(read), db: Session = Depends(get_db), q: str | None = None,
                 entity_type: str | None = None, role: str | None = None, status: str | None = None,
                 group_id: uuid.UUID | None = None, state_code: str | None = None, tag: str | None = None,
                 expand: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                 sort: str = "display_name"):
    stmt = select(Party).where(Party.tenant_id == actor.tenant_id)
    stmt = stmt.where(Party.status == status) if status else stmt.where(Party.status.in_(["active", "inactive"]))
    if entity_type:
        stmt = stmt.where(Party.entity_type == entity_type)
    if role:
        stmt = stmt.where(Party.id.in_(select(PartyRole.party_id).where(PartyRole.role == role, PartyRole.until.is_(None))))
    if group_id:
        stmt = stmt.where(Party.id.in_(select(PartyGroupMember.party_id).where(PartyGroupMember.group_id == group_id)))
    if state_code:
        stmt = stmt.where(Party.id.in_(select(PartyAddress.party_id).where(PartyAddress.state_code == state_code)))
    if tag:
        from sqlalchemy import String, cast
        stmt = stmt.where(cast(Party.tags, String).like(f'%"{tag.lower()}"%'))
    if q:
        hits = party_search(db, actor.tenant_id, q, entity_type=entity_type, role=role, limit=500,
                            include_archived=status == "archived")
        stmt = stmt.where(Party.id.in_([h[0].id for h in hits] or [uuid.uuid4()]))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    col = {"display_name": Party.display_name, "updated_at": Party.updated_at, "created_at": Party.created_at}.get(
        sort.lstrip("-"), Party.display_name)
    rows = db.scalars(stmt.order_by(col.desc() if sort.startswith("-") else col.asc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    items = [P.full(p) if expand == "full" else {**P.snapshot(p), "roles": sorted({r.role for r in p.roles if r.until is None}),
                                                 "client_code": p.client_profile.client_code if p.client_profile else None,
                                                 "city": next((a.city for a in p.addresses if a.is_primary), "")}
             for p in rows]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/parties/search")
def search(actor: Actor = Depends(read), db: Session = Depends(get_db), q: str = Query(..., min_length=1),
           entity_type: str | None = None, role: str | None = None, limit: int = Query(20, ge=1, le=25)):
    """Name (fuzzy), exact identifier, client code, mobile or e-mail. Items are full party objects plus match and score."""
    return {"items": [{**P.full(p), "match": m, "score": s}
                      for p, m, s in party_search(db, actor.tenant_id, q, entity_type=entity_type, role=role, limit=limit)]}


@router.get("/parties/lookup")
def lookup(id_type: str, value: str, actor: Actor = Depends(read), db: Session = Depends(get_db)):
    """Exact lookup by identifier, e.g. ?id_type=PAN&value=AAACW0000A."""
    v = R.normalise_value(id_type.upper(), value)
    p = db.scalar(select(Party).join(PartyIdentifier, PartyIdentifier.party_id == Party.id).where(
        Party.tenant_id == actor.tenant_id, PartyIdentifier.id_type == id_type.upper(), PartyIdentifier.value == v,
        PartyIdentifier.status == "active", Party.status != "merged"))
    if p is None:
        raise P.err(404, "not_found", "No party with that identifier")
    return P.full(p)


@router.post("/parties/resolve")
def resolve(body: ResolveIn, actor: Actor = Depends(read), db: Session = Depends(get_db)):
    """Bulk snapshot refresh for other apps; merged ids resolve to the survivor with requested_id."""
    out = {}
    for i in body.ids:
        try:
            p = P.get_party(db, actor.tenant_id, i)
        except Exception:  # noqa: BLE001
            continue
        f = P.resolve_final(db, p)
        out[i] = {**P.snapshot(f), "requested_id": i} if f.id != p.id else P.snapshot(p)
    return {"results": out}


@router.get("/parties/{pid}")
def get_one(pid: str, actor: Actor = Depends(read), db: Session = Depends(get_db)):
    return P.full(P.get_party(db, actor.tenant_id, pid))


# ---------------- create / update ----------------
@router.post("/parties", status_code=201)
def create(body: PartyIn, actor: Actor = Depends(write), db: Session = Depends(get_db), confirm_new: bool = False):
    p, warnings = P.create_party(db, actor, body.model_dump(exclude_unset=False), confirm_new=confirm_new,
                                 client_prefix=get_settings().client_code_prefix)
    db.commit()
    db.refresh(p)
    return _out(p, warnings)


@router.patch("/parties/{pid}")
def patch(pid: str, body: PartyPatch, actor: Actor = Depends(write), db: Session = Depends(get_db),
          if_match: str | None = Header(default=None)):
    p = P.get_party(db, actor.tenant_id, pid)
    exp = None
    if if_match is not None:
        try:
            exp = int(if_match.strip('"W/ '))
        except ValueError:
            raise P.err(400, "invalid_if_match", "If-Match must be the party version number")
    changed, warnings = P.patch_party(db, actor, p, body.model_dump(exclude_unset=True), exp)
    db.commit()
    db.refresh(p)
    return {**_out(p, warnings), "changed_fields": changed}


def _touch(db: Session, actor: Actor, pid: str, kind: str):  # noqa: ANN202
    p = P.get_party(db, actor.tenant_id, pid, live=True)
    P.save_version(db, p, actor, kind)
    return p


def _done(db: Session, actor: Actor, p: Party, changed: str, warnings: list[str] | None = None) -> dict:
    P.emit(db, actor, "party.updated", p, summary=f"Updated {changed}", metadata={"changed_fields": [changed]})
    db.commit()
    db.refresh(p)
    return _out(p, warnings or [])


@router.post("/parties/{pid}/archive")
def archive(pid: str, actor: Actor = Depends(manage), db: Session = Depends(get_db)):
    _hub_level(actor, "manager")
    p = _touch(db, actor, pid, "archive")
    p.status = "archived"
    P.emit(db, actor, "party.archived", p, summary=f"Archived {p.display_name}")
    db.commit()
    return P.full(p)


@router.post("/parties/{pid}/restore")
def restore(pid: str, actor: Actor = Depends(manage), db: Session = Depends(get_db)):
    _hub_level(actor, "manager")
    p = _touch(db, actor, pid, "restore")
    p.status = "active"
    P.emit(db, actor, "party.restored", p, summary=f"Restored {p.display_name}")
    db.commit()
    return P.full(p)


@router.delete("/parties/{pid}", status_code=204)
def delete(pid: str, actor: Actor = Depends(admin_only), db: Session = Depends(get_db)):
    _hub_level(actor, "admin")
    p = P.get_party(db, actor.tenant_id, pid, live=True)
    used = P.is_referenced(db, p)
    if used:
        raise P.err(409, "party_in_use", f"Cannot delete: the party has {', '.join(used)}; archive it instead", reasons=used)
    P.emit(db, actor, "party.deleted", p, summary=f"Deleted {p.display_name}")
    db.query(PartyVersion).filter(PartyVersion.party_id == p.id).delete()
    db.query(DuplicateCandidate).filter(or_(DuplicateCandidate.party_a_id == p.id, DuplicateCandidate.party_b_id == p.id)).delete()
    db.query(PartyGroupMember).filter(PartyGroupMember.party_id == p.id).delete()
    db.delete(p)
    db.commit()


# ---------------- sub-resources ----------------
@router.post("/parties/{pid}/identifiers")
def add_identifier(pid: str, body: IdentifierIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "identifier_add")
    warnings = P.add_identifier(db, p, body.type, body.value, label=body.label, is_primary=body.is_primary,
                                valid_from=body.valid_from)
    return _done(db, actor, p, "identifiers", warnings)


@router.delete("/parties/{pid}/identifiers/{iid}")
def cancel_identifier(pid: str, iid: uuid.UUID, actor: Actor = Depends(write), db: Session = Depends(get_db),
                      status: str = Query("cancelled", pattern="^(cancelled|surrendered)$")):
    p = _touch(db, actor, pid, "identifier_cancel")
    i = next((x for x in p.identifiers if x.id == iid), None)
    if i is None:
        raise P.err(404, "not_found", "Identifier not found")
    i.status, i.valid_to = status, date.today()
    P.refresh_primary(p)
    return _done(db, actor, p, "identifiers")


@router.post("/parties/{pid}/addresses")
def add_address(pid: str, body: AddressIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "address_add")
    P.add_address(p, body.model_dump())
    return _done(db, actor, p, "addresses")


@router.patch("/parties/{pid}/addresses/{aid}")
def edit_address(pid: str, aid: uuid.UUID, body: AddressIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "address_edit")
    a = next((x for x in p.addresses if x.id == aid), None)
    if a is None:
        raise P.err(404, "not_found", "Address not found")
    p.addresses.remove(a)
    P.add_address(p, {**body.model_dump(), "kind": body.kind or a.kind})
    return _done(db, actor, p, "addresses")


@router.delete("/parties/{pid}/addresses/{aid}")
def delete_address(pid: str, aid: uuid.UUID, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "address_delete")
    a = next((x for x in p.addresses if x.id == aid), None)
    if a is None:
        raise P.err(404, "not_found", "Address not found")
    p.addresses.remove(a)
    if a.is_primary:
        nxt = next((x for x in p.addresses if x.kind == a.kind), None)
        if nxt:
            nxt.is_primary = True
    return _done(db, actor, p, "addresses")


@router.post("/parties/{pid}/contacts")
def add_contact(pid: str, body: ContactIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "contact_add")
    P.add_contact(p, body.model_dump())
    return _done(db, actor, p, "contacts")


@router.delete("/parties/{pid}/contacts/{cid}")
def delete_contact(pid: str, cid: uuid.UUID, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "contact_delete")
    c = next((x for x in p.contacts if x.id == cid), None)
    if c is None:
        raise P.err(404, "not_found", "Contact not found")
    p.contacts.remove(c)
    return _done(db, actor, p, "contacts")


@router.post("/parties/{pid}/roles")
def add_role(pid: str, body: RoleIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    """Idempotent: an active role of the same name is kept."""
    if body.role not in R.ROLES:
        raise P.err(422, "invalid_role", f"Unknown role {body.role}")
    p = P.get_party(db, actor.tenant_id, pid, live=True)
    if any(r.role == body.role and r.until is None for r in p.roles):
        return P.full(p)
    P.save_version(db, p, actor, "role_add")
    if body.role == "client":
        P.set_client_profile(db, p, {"onboarding_date": body.since}, get_settings().client_code_prefix)
        for r in p.roles:
            if r.role == "client" and r.until is None:
                r.attributes = body.attributes or r.attributes
    else:
        p.roles.append(PartyRole(tenant_id=p.tenant_id, role=body.role, since=body.since or date.today(), attributes=body.attributes))
    P.emit(db, actor, "party.role_added", p, summary=f"{p.display_name} is now {body.role.replace('_', ' ')}",
           metadata={"role": body.role, "since": (body.since or date.today()).isoformat()})
    db.commit()
    db.refresh(p)
    return P.full(p)


@router.delete("/parties/{pid}/roles/{role}")
def end_role(pid: str, role: str, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = P.get_party(db, actor.tenant_id, pid, live=True)
    active = [r for r in p.roles if r.role == role and r.until is None]
    if not active:
        raise P.err(404, "not_found", f"No active {role} role")
    P.save_version(db, p, actor, "role_remove")
    for r in active:
        r.until = date.today()
    P.emit(db, actor, "party.role_removed", p, summary=f"{p.display_name} is no longer {role.replace('_', ' ')}",
           metadata={"role": role, "until": date.today().isoformat()})
    db.commit()
    db.refresh(p)
    return P.full(p)


@router.put("/parties/{pid}/client-profile")
def client_profile(pid: str, body: ClientProfileIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = _touch(db, actor, pid, "client_profile")
    P.set_client_profile(db, p, body.model_dump(exclude_unset=True), get_settings().client_code_prefix)
    return _done(db, actor, p, "client_profile")


@router.get("/parties/{pid}/history")
def history(pid: str, actor: Actor = Depends(manage), db: Session = Depends(get_db)):
    _hub_level(actor, "manager")
    p = P.get_party(db, actor.tenant_id, pid)
    rows = db.scalars(select(PartyVersion).where(PartyVersion.party_id == p.id).order_by(PartyVersion.version.desc())).all()
    return {"items": [{"version": v.version, "change_kind": v.change_kind, "changed_by": v.changed_by,
                       "changed_at": v.changed_at.isoformat().replace("+00:00", "Z"), "snapshot": v.snapshot} for v in rows]}


@router.get("/parties/{pid}/timeline")
def timeline(pid: str, actor: Actor = Depends(read), db: Session = Depends(get_db), limit: int = Query(50, ge=1, le=200)):
    p = P.get_party(db, actor.tenant_id, pid)
    ids = [str(p.id)] + [str(x) for x in db.scalars(select(Party.id).where(Party.merged_into_id == p.id)).all()]
    is_mgr = actor.kind == "service" or (actor.user is not None and actor.user.level in ("admin", "manager"))
    q = feed.visible_query(actor.tenant_id, actor.app_levels, is_mgr, actor.user is not None and actor.user.level == "admin")
    rows = db.scalars(q.where(feed.party_clause(ids)).order_by(ActivityEvent.occurred_at.desc()).limit(limit)).all()
    from .events import event_out
    return {"items": [event_out(e) for e in rows]}


# ---------------- relationships ----------------
@router.get("/parties/{pid}/relationships")
def relationships(pid: str, actor: Actor = Depends(read), db: Session = Depends(get_db), rel_type: str | None = None,
                  active: bool = True):
    p = P.get_party(db, actor.tenant_id, pid)
    q = select(PartyRelationship).where(or_(PartyRelationship.from_party_id == p.id, PartyRelationship.to_party_id == p.id))
    if rel_type:
        q = q.where(PartyRelationship.rel_type == rel_type)
    if active:
        q = q.where(or_(PartyRelationship.to_date.is_(None), PartyRelationship.to_date > date.today()))
    rows = db.scalars(q.order_by(PartyRelationship.rel_type, PartyRelationship.created_at)).all()
    items = []
    for r in rows:
        other = db.get(Party, r.to_party_id if r.from_party_id == p.id else r.from_party_id)
        items.append(P.rel_dict(r, p.id, other))
    warnings = R.structure_warnings(p.entity_type, p.sub_type, P.incoming_active(db, p.id))
    return {"items": items, "warnings": warnings}


@router.post("/parties/{pid}/relationships", status_code=201)
def add_relationship(pid: str, body: RelationshipIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    p = P.get_party(db, actor.tenant_id, pid, live=True)
    warnings = P.add_relationship(db, actor, p, body.model_dump())
    db.commit()
    return {"warnings": warnings}


@router.patch("/relationships/{rid}")
def patch_relationship(rid: uuid.UUID, body: RelPatch, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    r = db.scalar(select(PartyRelationship).where(PartyRelationship.id == rid, PartyRelationship.tenant_id == actor.tenant_id))
    if r is None:
        raise P.err(404, "not_found", "Relationship not found")
    data = body.model_dump(exclude_unset=True)
    if "to_date" in data and data["to_date"]:
        P.end_relationship(db, actor, r, data.pop("to_date"))
    for k, v in data.items():
        setattr(r, k, v)
    db.commit()
    return P.rel_dict(r, None, None)


@router.delete("/relationships/{rid}", status_code=204)
def delete_relationship(rid: uuid.UUID, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    """Ends the relationship today (history kept); a relationship created in the last 24 h is removed outright."""
    r = db.scalar(select(PartyRelationship).where(PartyRelationship.id == rid, PartyRelationship.tenant_id == actor.tenant_id))
    if r is None:
        raise P.err(404, "not_found", "Relationship not found")
    if (utcnow() - r.created_at).total_seconds() < 86400:
        P.end_relationship(db, actor, r)
        db.delete(r)
    else:
        P.end_relationship(db, actor, r)
    db.commit()


# ---------------- groups ----------------
def _group(db: Session, actor: Actor, gid: uuid.UUID) -> PartyGroup:
    g = db.scalar(select(PartyGroup).where(PartyGroup.id == gid, PartyGroup.tenant_id == actor.tenant_id))
    if g is None:
        raise P.err(404, "not_found", "Group not found")
    return g


def _group_out(db: Session, g: PartyGroup, members: bool = False) -> dict:
    n = db.scalar(select(func.count()).select_from(PartyGroupMember).where(PartyGroupMember.group_id == g.id)) or 0
    d = {"id": str(g.id), "name": g.name, "kind": g.kind, "description": g.description, "member_count": n,
         "created_at": g.created_at.isoformat().replace("+00:00", "Z")}
    if members:
        ps = db.scalars(select(Party).join(PartyGroupMember, PartyGroupMember.party_id == Party.id)
                        .where(PartyGroupMember.group_id == g.id).order_by(Party.display_name)).all()
        d["members"] = [{**P.snapshot(p), "roles": sorted({r.role for r in p.roles if r.until is None})} for p in ps]
    return d


@router.get("/groups")
def groups(actor: Actor = Depends(read), db: Session = Depends(get_db)):
    rows = db.scalars(select(PartyGroup).where(PartyGroup.tenant_id == actor.tenant_id).order_by(PartyGroup.name)).all()
    return {"items": [_group_out(db, g) for g in rows]}


@router.post("/groups", status_code=201)
def create_group(body: GroupIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    if db.scalar(select(PartyGroup).where(PartyGroup.tenant_id == actor.tenant_id, func.lower(PartyGroup.name) == body.name.lower())):
        raise P.err(409, "duplicate_group", "A group with this name exists")
    g = PartyGroup(tenant_id=actor.tenant_id, created_by=actor.label, **body.model_dump())
    db.add(g)
    db.commit()
    return _group_out(db, g)


@router.get("/groups/{gid}")
def get_group(gid: uuid.UUID, actor: Actor = Depends(read), db: Session = Depends(get_db)):
    return _group_out(db, _group(db, actor, gid), members=True)


@router.patch("/groups/{gid}")
def patch_group(gid: uuid.UUID, body: GroupPatch, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    g = _group(db, actor, gid)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(g, k, v)
    db.commit()
    return _group_out(db, g)


@router.delete("/groups/{gid}", status_code=204)
def delete_group(gid: uuid.UUID, actor: Actor = Depends(manage), db: Session = Depends(get_db)):
    _hub_level(actor, "manager")
    db.delete(_group(db, actor, gid))
    db.commit()


@router.post("/groups/{gid}/members")
def add_members(gid: uuid.UUID, body: MembersIn, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    g = _group(db, actor, gid)
    for pid in body.party_ids:
        p = P.get_party(db, actor.tenant_id, pid, live=True)
        if db.get(PartyGroupMember, (g.id, p.id)) is None:
            db.add(PartyGroupMember(group_id=g.id, party_id=p.id, added_by=actor.label))
            P.emit(db, actor, "group.member_added", p, summary=f"Added {p.display_name} to {g.name}",
                   metadata={"group_id": str(g.id), "party_id": str(p.id)}, entity_type="group", entity_id=str(g.id), label=g.name)
    db.commit()
    return _group_out(db, g, members=True)


@router.delete("/groups/{gid}/members/{pid}")
def remove_member(gid: uuid.UUID, pid: str, actor: Actor = Depends(write), db: Session = Depends(get_db)):
    g = _group(db, actor, gid)
    p = P.get_party(db, actor.tenant_id, pid)
    m = db.get(PartyGroupMember, (g.id, p.id))
    if m is not None:
        db.delete(m)
        P.emit(db, actor, "group.member_removed", p, summary=f"Removed {p.display_name} from {g.name}",
               metadata={"group_id": str(g.id), "party_id": str(p.id)}, entity_type="group", entity_id=str(g.id), label=g.name)
        db.commit()
    return _group_out(db, g, members=True)


# ---------------- duplicates + merge ----------------
@router.get("/duplicates")
def duplicates(actor: Actor = Depends(manage), db: Session = Depends(get_db), min_score: float = 0.0,
               status: str = "open"):
    _hub_level(actor, "manager")
    rows = db.scalars(select(DuplicateCandidate).where(DuplicateCandidate.tenant_id == actor.tenant_id,
                                                       DuplicateCandidate.status == status,
                                                       DuplicateCandidate.score >= min_score)
                      .order_by(DuplicateCandidate.score.desc())).all()
    out = []
    for c in rows:
        a, b = db.get(Party, c.party_a_id), db.get(Party, c.party_b_id)
        if a and b and a.status != "merged" and b.status != "merged":
            out.append({"id": str(c.id), "score": float(c.score), "reasons": c.reasons, "status": c.status,
                        "a": P.full(a), "b": P.full(b)})
    return {"items": out}


@router.post("/duplicates/{cid}/decision")
def decide(cid: uuid.UUID, body: DecisionIn, actor: Actor = Depends(manage), db: Session = Depends(get_db)):
    _hub_level(actor, "manager")
    c = db.scalar(select(DuplicateCandidate).where(DuplicateCandidate.id == cid, DuplicateCandidate.tenant_id == actor.tenant_id))
    if c is None:
        raise P.err(404, "not_found", "Candidate not found")
    c.status, c.reviewed_by, c.reviewed_at = ("not_duplicate" if body.decision == "not_duplicate" else "deferred"), actor.label, utcnow()
    db.commit()
    return {"id": str(c.id), "status": c.status}


@router.post("/parties/merge/preview")
def merge_preview(body: MergeIn, actor: Actor = Depends(admin_only), db: Session = Depends(get_db)):
    _hub_level(actor, "admin")
    return P.merge_preview(db, actor.tenant_id, body.survivor_id, body.merged_id)


@router.post("/parties/merge")
def merge(body: MergeIn, actor: Actor = Depends(admin_only), db: Session = Depends(get_db)):
    _hub_level(actor, "admin")
    s = P.merge(db, actor, body.survivor_id, body.merged_id, body.field_choices, body.reason)
    db.commit()
    db.refresh(s)
    return P.full(s)
