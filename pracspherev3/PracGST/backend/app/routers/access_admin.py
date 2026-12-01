"""gap1 P0-07 client access administration (admin only): staff list with levels, local-mode level changes, and which
staff are assigned to each taxpayer. In AUTH_MODE=pracauth the level comes from the PracAuth grant and cannot be
changed here; a person appears in the staff list after their first sign-in to PracGST."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import access as ACC
from .. import audit
from ..config import settings
from ..db import get_db
from ..models import Taxpayer, TaxpayerAssignment, User
from ..security import current_user

router = APIRouter(prefix="/api/access", tags=["access"], dependencies=[Depends(ACC.require_admin)])


class LevelIn(BaseModel):
    access_level: str = Field(pattern="^(admin|manager|member|viewer)$")


class AssigneesIn(BaseModel):
    user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=500)


def _user_out(u: User, counts: dict) -> dict:
    return {"id": str(u.id), "username": u.username, "active": u.is_active,
            "access_level": u.access_level if settings.auth_mode == "local" else None,
            "level_source": "local" if settings.auth_mode == "local" else "pracauth grant",
            "assigned_taxpayers": counts.get(u.id, 0)}


@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    counts: dict = {}
    for a in db.query(TaxpayerAssignment).all():
        counts[a.user_id] = counts.get(a.user_id, 0) + 1
    return [_user_out(u, counts) for u in db.query(User).order_by(User.username).all()]


@router.put("/users/{user_id}")
def set_level(user_id: uuid.UUID, body: LevelIn, request: Request, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    if settings.auth_mode != "local":
        raise HTTPException(409, {"error": "level_from_pracauth",
                                  "detail": "Levels come from the PracAuth grant app:pracgst:<level>; change them in PracAuth."})
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")
    if u.id == user.id and body.access_level != "admin":
        raise HTTPException(409, {"error": "self_demotion", "detail": "You cannot remove your own admin level."})
    old, u.access_level = u.access_level, body.access_level
    audit.record(db, actor=user, action="user.level_changed", entity_type="user", entity_id=str(u.id), label=u.username,
                 request=request, emit=False, summary=f"{u.username}: {old} -> {u.access_level}")
    db.commit()
    return _user_out(u, {})


@router.get("/taxpayers/{taxpayer_id}/assignees")
def get_assignees(taxpayer_id: uuid.UUID, db: Session = Depends(get_db)):
    if db.get(Taxpayer, taxpayer_id) is None:
        raise HTTPException(404, "Taxpayer not found")
    rows = db.query(TaxpayerAssignment).filter(TaxpayerAssignment.taxpayer_id == taxpayer_id).all()
    return {"taxpayer_id": str(taxpayer_id), "user_ids": [str(r.user_id) for r in rows]}


@router.put("/taxpayers/{taxpayer_id}/assignees")
def set_assignees(taxpayer_id: uuid.UUID, body: AssigneesIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    tp = db.get(Taxpayer, taxpayer_id)
    if tp is None:
        raise HTTPException(404, "Taxpayer not found")
    wanted = set(body.user_ids)
    known = {u.id for u in db.query(User.id).filter(User.id.in_(list(wanted)))} if wanted else set()
    if wanted - known:
        raise HTTPException(422, {"field": "user_ids", "message": "Unknown user id"})
    rows = db.query(TaxpayerAssignment).filter(TaxpayerAssignment.taxpayer_id == taxpayer_id).all()
    have = {r.user_id: r for r in rows}
    for uid, r in have.items():
        if uid not in wanted:
            db.delete(r)
    for uid in wanted - set(have):
        db.add(TaxpayerAssignment(taxpayer_id=taxpayer_id, user_id=uid, assigned_by=user.username[:64]))
    audit.record(db, actor=user, action="taxpayer.access_changed", entity_type="taxpayer", entity_id=str(tp.id),
                 label=tp.legal_name, party_id=tp.party_id, request=request, emit=False,
                 summary=f"Client access set to {len(wanted)} staff", metadata={"assignees": len(wanted)})
    db.commit()
    return {"taxpayer_id": str(taxpayer_id), "user_ids": sorted(str(u) for u in wanted)}
