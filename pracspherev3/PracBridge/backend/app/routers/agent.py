"""Desktop agent routes (`Authorization: Device <token>`), spec 04 section 3. Outbound-only from the PC: the agent
polls; PracBridge never connects to a PC.

Pairing is the one call without a token: it takes a one-time pairing code.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..audit import client_ip
from ..database import get_db
from ..deps import as_uuid
from ..device_auth import current_device
from ..models import Device
from ..schemas import (AgentCompaniesIn, AgentJobResult, AgentPresentIn, AgentRecordsIn, AgentWriteResult, PairIn,
                       PairResult, PollIn)
from ..services import bridge as B

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/pair", response_model=PairResult)
def pair(body: PairIn, request: Request, db: Session = Depends(get_db)):
    dev, token = B.pair(db, body, client_ip(request))
    return PairResult(device_id=dev.id, device_name=dev.name, token=token, tenant_id=dev.tenant_id)


@router.post("/poll")
def poll(body: PollIn, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    return B.poll(db, dev, body)


@router.post("/companies")
def companies(body: AgentCompaniesIn, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    rows = B.upsert_companies(db, dev, body)
    return {"companies": [{"id": str(c.id), "guid": c.guid, "number": c.number, "name": c.name,
                           "subscribed": c.subscribed} for c in rows]}


@router.post("/records")
def records(body: AgentRecordsIn, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    return B.ingest_records(db, dev, body)


@router.post("/records/present")
def present(body: AgentPresentIn, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    return B.mark_present(db, dev, body)


@router.post("/jobs/{job_id}/result")
def job_result(job_id: str, body: AgentJobResult, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    j = B.finish_job(db, dev, as_uuid(job_id), body)
    return {"id": str(j.id), "status": j.status}


@router.post("/writes/{item_id}/result")
def write_result(item_id: str, body: AgentWriteResult, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    i = B.write_result(db, dev, as_uuid(item_id), body)
    return {"id": str(i.id), "status": i.status}
