"""Tally data backups to the firm's Google Drive (spec 02 BKP-*): staff list and request backups; the PC uploads chunks."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import drive
from ..auth import member, viewer
from ..config import get_settings
from ..database import get_db
from ..deps import as_uuid, err, tenant_of
from ..device_auth import current_device
from ..models import Company, Device, TallyBackup, User
from ..schemas import BackupComplete, BackupFail, BackupOut
from ..services import backup as BK

router = APIRouter(tags=["backups"])


def backup_out(db: Session, b: TallyBackup) -> BackupOut:
    c = db.get(Company, b.company_id)
    return BackupOut.model_validate(b).model_copy(update={"company_name": c.name if c else ""})


@router.get("/backups/state")
def state(user: User = Depends(viewer)):
    s = get_settings()
    return {"drive_connected": drive.configured(), "root_folder": s.drive_root_folder, "keep": s.backup_keep,
            "max_mb": s.backup_max_mb}


@router.get("/backups", response_model=list[BackupOut])
def list_backups(company_id: str | None = None, limit: int = Query(200, ge=1, le=1000), user: User = Depends(viewer),
                 db: Session = Depends(get_db)):
    q = select(TallyBackup).where(TallyBackup.tenant_id == tenant_of(user))
    if company_id:
        q = q.where(TallyBackup.company_id == as_uuid(company_id))
    return [backup_out(db, b) for b in db.scalars(q.order_by(TallyBackup.created_at.desc()).limit(limit))]


@router.post("/companies/{company_id}/backups", response_model=BackupOut, status_code=201)
def request_backup(company_id: str, user: User = Depends(member), db: Session = Depends(get_db)):
    c = db.get(Company, as_uuid(company_id))
    if c is None or c.tenant_id != tenant_of(user):
        raise err(404, "company_not_found", "Company not found")
    if not drive.configured():
        raise err(409, "drive_not_connected", "Google Drive is not connected yet (docs/runbook.md, Tally backups)")
    b = BK.request(db, c, "manual", user)
    db.commit()
    return backup_out(db, b)


# ---- the PC (Authorization: Device <token>) ----
@router.post("/agent/backups/{backup_id}/chunk")
async def chunk(backup_id: str, request: Request, offset: int = Query(..., ge=0), dev: Device = Depends(current_device),
                db: Session = Depends(get_db)):
    data = await request.body()
    return BK.chunk(db, dev, as_uuid(backup_id), offset, data)


@router.post("/agent/backups/{backup_id}/complete")
def complete(backup_id: str, body: BackupComplete, tasks: BackgroundTasks, dev: Device = Depends(current_device),
             db: Session = Depends(get_db)):
    b = BK.complete(db, dev, as_uuid(backup_id), body.size, body.sha256, body.file_name)
    tasks.add_task(BK.store, b.id)
    return {"id": str(b.id), "status": b.status}


@router.post("/agent/backups/{backup_id}/fail")
def fail(backup_id: str, body: BackupFail, dev: Device = Depends(current_device), db: Session = Depends(get_db)):
    b = BK.fail(db, dev, as_uuid(backup_id), body.error)
    return {"id": str(b.id), "status": b.status}
