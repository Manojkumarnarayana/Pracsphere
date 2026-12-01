"""Tally data backups to the firm's Google Drive (spec 05 R-26..R-30; Suvit's auto backup, Sai 2026-11-15).

The PC zips the company's Tally data folder and sends it in chunks; PracBridge checks the size and SHA-256, stores it in
the firm's Drive under "<root>/<company>/", keeps the newest BACKUP_KEEP copies per company and deletes the older ones.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit, drive
from ..config import get_settings
from ..database import SessionLocal, utcnow
from ..deps import err
from ..models import Company, Device, TallyBackup, User

CHUNK = 8 * 1024 * 1024
OPEN = ("requested", "uploading", "received")
STALE = timedelta(hours=3)


def staging(backup_id: uuid.UUID) -> Path:
    d = Path(get_settings().backup_staging_dir)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{backup_id}.zip.part"


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9 ._()&-]+", "_", text).strip()[:120] or "company"


def request(db: Session, company: Company, trigger: str, user: User | None = None) -> TallyBackup:
    open_one = db.scalars(select(TallyBackup).where(TallyBackup.company_id == company.id, TallyBackup.status.in_(OPEN))).first()
    if open_one is not None:
        if trigger == "manual":
            raise err(409, "backup_open", "A backup of this company is already on its way")
        return open_one
    b = TallyBackup(tenant_id=company.tenant_id, company_id=company.id, device_id=company.device_id, trigger=trigger,
                    requested_by=(user.display_name or user.email) if user else "auto backup")
    db.add(b)
    db.flush()
    if user is not None:
        audit.record(db, actor=user, action="backup.requested", entity_type="tally_backup", entity_id=str(b.id),
                     label=company.name, party_id=company.party_id, summary="Backup of the Tally data folder requested",
                     tenant_id=company.tenant_id)
    return b


def queue_auto(db: Session, dev: Device) -> None:
    now = utcnow()
    for c in db.scalars(select(Company).where(Company.device_id == dev.id, Company.subscribed.is_(True), Company.backup_hours > 0)):
        if c.last_backup_at and now - c.last_backup_at < timedelta(hours=c.backup_hours):
            continue
        last_try = db.scalar(select(func.max(TallyBackup.created_at)).where(TallyBackup.company_id == c.id))
        if last_try and now - last_try < timedelta(hours=min(c.backup_hours, 6)):
            continue  # a failed attempt waits a while before the next one
        request(db, c, "auto")


def expire_stale(db: Session, dev: Device) -> None:
    for b in db.scalars(select(TallyBackup).where(TallyBackup.device_id == dev.id, TallyBackup.status == "uploading",
                                                  TallyBackup.started_at < utcnow() - STALE)):
        b.status, b.error, b.finished_at = "failed", "The PC stopped sending this backup.", utcnow()
        staging(b.id).unlink(missing_ok=True)


def hand_out(db: Session, dev: Device) -> list[dict]:
    """Backups the PC should make now (one at a time: a data folder can be large)."""
    if db.scalar(select(func.count()).select_from(TallyBackup).where(TallyBackup.device_id == dev.id,
                                                                     TallyBackup.status == "uploading")):
        return []
    b = db.scalars(select(TallyBackup).where(TallyBackup.device_id == dev.id, TallyBackup.status == "requested")
                   .order_by(TallyBackup.created_at)).first()
    if b is None:
        return []
    c = db.get(Company, b.company_id)
    b.status, b.started_at, b.received = "uploading", utcnow(), 0
    staging(b.id).unlink(missing_ok=True)
    return [{"id": str(b.id), "company_guid": c.guid, "company_number": c.number, "company_name": c.name,
             "chunk_bytes": CHUNK, "max_bytes": get_settings().backup_max_mb * 1024 * 1024}]


def _mine(db: Session, dev: Device, backup_id: uuid.UUID) -> TallyBackup:
    b = db.get(TallyBackup, backup_id)
    if b is None or b.device_id != dev.id:
        raise err(404, "backup_not_found", "Backup not found on this device")
    if b.status != "uploading":
        raise err(409, "backup_not_uploading", f"This backup is {b.status}")
    return b


def chunk(db: Session, dev: Device, backup_id: uuid.UUID, offset: int, data: bytes) -> dict:
    b = _mine(db, dev, backup_id)
    if offset != b.received:
        raise err(409, "wrong_offset", f"Expected offset {b.received}", expected=b.received)
    if len(data) > CHUNK:
        raise err(413, "chunk_too_large", f"Send at most {CHUNK} bytes per chunk")
    if b.received + len(data) > get_settings().backup_max_mb * 1024 * 1024:
        raise err(413, "backup_too_large", f"Backups larger than {get_settings().backup_max_mb} MB are refused")
    with staging(b.id).open("ab") as f:
        f.write(data)
    b.received += len(data)
    db.commit()
    return {"received": b.received}


def complete(db: Session, dev: Device, backup_id: uuid.UUID, size: int, sha256: str, file_name: str) -> TallyBackup:
    b = _mine(db, dev, backup_id)
    path = staging(b.id)
    if b.received != size or not path.exists() or path.stat().st_size != size:
        raise err(409, "size_mismatch", f"Received {b.received} of {size} bytes")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for piece in iter(lambda: f.read(1024 * 1024), b""):
            h.update(piece)
    if h.hexdigest() != sha256.lower():
        b.status, b.error, b.finished_at = "failed", "Checksum did not match; the PC sends it again next time.", utcnow()
        path.unlink(missing_ok=True)
        db.commit()
        raise err(409, "checksum_mismatch", "The backup's SHA-256 does not match what was received")
    c = db.get(Company, b.company_id)
    b.size, b.sha256, b.status = size, sha256.lower(), "received"
    b.file_name = f"{safe_name(c.name)}_{utcnow().strftime('%Y%m%d-%H%M')}_{safe_name(file_name)}"[:300]
    db.commit()
    return b


def fail(db: Session, dev: Device, backup_id: uuid.UUID, error: str) -> TallyBackup:
    b = _mine(db, dev, backup_id)
    b.status, b.error, b.finished_at = "failed", error[:2000], utcnow()
    staging(b.id).unlink(missing_ok=True)
    c = db.get(Company, b.company_id)
    audit.record(db, actor=audit.SystemActor(f"device:{dev.name}", "system"), action="backup.failed", entity_type="tally_backup",
                 entity_id=str(b.id), label=c.name, summary=error[:300], tenant_id=b.tenant_id)
    db.commit()
    return b


def store(backup_id: uuid.UUID) -> None:
    """Send a received backup to Drive and rotate old copies. Runs after the response (FastAPI background task)."""
    with SessionLocal() as db:
        b = db.get(TallyBackup, backup_id)
        if b is None or b.status != "received":
            return
        c = db.get(Company, b.company_id)
        path = staging(b.id)
        try:
            folder = [get_settings().drive_root_folder, f"{safe_name(c.name)} ({c.guid[:8]})"]
            b.drive_file_id, b.drive_folder_id = drive.upload(path, b.file_name, folder)
            b.status, b.finished_at, b.error = "stored", utcnow(), ""
            c.last_backup_at = utcnow()
            audit.record(db, actor=audit.SystemActor("backup", "system"), action="backup.stored", entity_type="tally_backup",
                         entity_id=str(b.id), label=c.name, party_id=c.party_id,
                         summary=f"{b.file_name} ({(b.size or 0) / 1048576:.1f} MB) stored in Google Drive", tenant_id=b.tenant_id)
            db.commit()
            rotate(db, c)
        except drive.DriveError as e:
            b.status, b.error, b.finished_at = "failed", str(e)[:2000], utcnow()
            db.commit()
        finally:
            path.unlink(missing_ok=True)


def rotate(db: Session, c: Company) -> int:
    keep = max(get_settings().backup_keep, 1)
    stored = list(db.scalars(select(TallyBackup).where(TallyBackup.company_id == c.id, TallyBackup.status == "stored")
                             .order_by(TallyBackup.finished_at.desc())))
    removed = 0
    for old in stored[keep:]:
        try:
            drive.delete(old.drive_file_id)
            old.status = "deleted"
            removed += 1
        except drive.DriveError as e:
            old.error = f"Could not delete from Drive: {e}"[:2000]
    db.commit()
    return removed
