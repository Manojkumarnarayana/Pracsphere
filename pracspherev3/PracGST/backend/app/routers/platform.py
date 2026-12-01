"""Platform routes (PLATFORM-CONTRACTS.md): app manifest and PracHub party webhooks."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..audit import SystemActor
from ..db import get_db
from ..hub_client import snapshot
from ..manifest import build_manifest
from ..models import Taxpayer
from ..service_auth import ServiceCaller, require_service

router = APIRouter(prefix="/api", tags=["platform"])


@router.get("/manifest")
def manifest():
    return build_manifest()


class PartyEvent(BaseModel):
    action: str
    party_id: str | None = None
    entity: dict | None = None
    metadata: dict = {}


@router.post("/events/party")
def party_event(body: PartyEvent, db: Session = Depends(get_db), caller: ServiceCaller = Depends(require_service("events"))):
    """PracHub webhook. party.updated refreshes the snapshot on every linked GSTIN; party.merged re-points them all.
    Several taxpayers may share one party (one PAN, GSTINs in several states), so a merge never conflicts here."""
    actor = SystemActor(caller.name, "service")
    if body.action == "party.updated":
        pid = body.party_id or (body.entity or {}).get("id")
        snap = body.metadata.get("snapshot")
        if not pid or not isinstance(snap, dict):
            raise HTTPException(422, {"code": "invalid_input", "message": "party_id and metadata.snapshot are required"})
        rows = db.scalars(select(Taxpayer).where(Taxpayer.party_id == pid)).all()
        for t in rows:
            for k, v in snapshot({**snap, "id": pid}).items():
                setattr(t, k, v)
        if rows:
            audit.record(db, actor=actor, action="taxpayer.party_refreshed", entity_type="party", entity_id=pid, party_id=pid,
                         summary=f"Party details refreshed from PracHub on {len(rows)} GSTIN(s)", emit=False)
        db.commit()
        return {"updated": len(rows)}
    if body.action == "party.merged":
        survivor = body.metadata.get("survivor_id") or body.metadata.get("merged_into_id") or body.party_id
        merged = body.metadata.get("merged_id")
        if not survivor or not merged:
            raise HTTPException(422, {"code": "invalid_input", "message": "metadata.survivor_id and metadata.merged_id are required"})
        rows = db.scalars(select(Taxpayer).where(Taxpayer.party_id == merged)).all() if survivor != merged else []
        snap = body.metadata.get("snapshot")
        for t in rows:
            t.party_id = survivor
            if isinstance(snap, dict):
                for k, v in snapshot({**snap, "id": survivor}).items():
                    setattr(t, k, v)
        if rows:
            audit.record(db, actor=actor, action="taxpayer.party_merged", entity_type="party", entity_id=merged, party_id=survivor,
                         metadata={"merged_id": merged, "gstins": [t.gstin for t in rows]},
                         summary=f"Re-pointed {len(rows)} GSTIN(s) from {merged}", emit=False)
        db.commit()
        return {"repointed": len(rows)}
    return {"ignored": body.action}
