"""PracBridge domain logic: pairing, agent polls, ingest of synced data and the approval outbox (spec 05)."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..database import utcnow
from ..deps import err
from ..device_auth import new_device_token, new_pairing_code, normalise_code, sha
from ..models import Company, Device, OutboxItem, PairingCode, SyncedRecord, SyncJob, User
from ..schemas import (AgentCompaniesIn, AgentJobResult, AgentPresentIn, AgentRecordsIn, AgentWriteResult, InvoiceIn,
                       LedgerIn, OutboxCreate, PairIn, PollIn, VoucherIn)
from ..tally_xml import BUILDERS, sha256

SENT_TIMEOUT = timedelta(minutes=10)  # a write the device took but never reported on (spec 05 R-15)
RUNNING_TIMEOUT = timedelta(minutes=45)  # a sync job the device started but never finished
OPEN_JOB = ("queued", "running")
REVIEWABLE = ("pending_approval",)


def device_actor(dev: Device) -> audit.SystemActor:
    return audit.SystemActor(f"device:{dev.name}", "system")


def is_online(dev: Device) -> bool:
    if dev.revoked_at is not None or dev.last_seen_at is None:
        return False
    return (utcnow() - dev.last_seen_at).total_seconds() <= get_settings().offline_after_seconds


# ---------------------------------------------------------------- pairing
def create_pairing(db: Session, user: User, tenant: str, device_name: str) -> tuple[str, PairingCode]:
    now = utcnow()
    code = new_pairing_code()
    row = PairingCode(tenant_id=tenant, code_hash=sha(code), device_name=device_name.strip(),
                      created_by=user.display_name or user.email, created_at=now,
                      expires_at=now + timedelta(minutes=get_settings().pairing_code_minutes))
    db.add(row)
    db.flush()
    audit.record(db, actor=user, action="device.pairing_code", entity_type="pairing_code", entity_id=str(row.id),
                 label=row.device_name, summary=f"Pairing code made for {row.device_name}", tenant_id=tenant)
    return code, row


def pair(db: Session, body: PairIn, ip: str) -> tuple[Device, str]:
    now = utcnow()
    row = db.scalars(select(PairingCode).where(PairingCode.code_hash == sha(normalise_code(body.code)))).first()
    if row is None or row.used_at is not None or row.expires_at < now:
        raise err(400, "pairing_code_invalid", "This pairing code is wrong, used or expired. Ask for a new one.")
    token = new_device_token()
    dev = Device(tenant_id=row.tenant_id, name=row.device_name, hostname=body.hostname, os_user=body.os_user,
                 agent_version=body.agent_version, token_hash=sha(token), paired_by=row.created_by, paired_at=now,
                 last_seen_at=now, last_ip=ip[:64], status={})
    db.add(dev)
    db.flush()
    row.used_at, row.device_id = now, dev.id
    audit.record(db, actor=device_actor(dev), action="device.paired", entity_type="device", entity_id=str(dev.id),
                 label=dev.name, summary=f"Paired from {body.hostname or 'unknown host'}", tenant_id=dev.tenant_id)
    db.commit()
    return dev, token


def revoke(db: Session, user: User, dev: Device) -> None:
    if dev.revoked_at is not None:
        return
    dev.revoked_at, dev.revoked_by = utcnow(), user.display_name or user.email
    # Open sync jobs of the device are cancelled; approved writes stay approved and wait for the device to be paired again.
    db.execute(update(SyncJob).where(SyncJob.device_id == dev.id, SyncJob.status.in_(OPEN_JOB))
               .values(status="cancelled", finished_at=utcnow(), error="Device removed"))
    audit.record(db, actor=user, action="device.revoked", entity_type="device", entity_id=str(dev.id), label=dev.name,
                 summary="Device removed; its token no longer works", tenant_id=dev.tenant_id)
    db.commit()


# ---------------------------------------------------------------- agent poll
def _expire_stale(db: Session, dev: Device) -> None:
    now = utcnow()
    for item in db.scalars(select(OutboxItem).join(Company, Company.id == OutboxItem.company_id)
                           .where(Company.device_id == dev.id, OutboxItem.status == "sent",
                                  OutboxItem.sent_at < now - SENT_TIMEOUT)):
        # Never re-send on our own: Tally may have taken it. A manager checks Tally and retries (spec 05 R-15).
        item.status, item.error = "failed", "No result came back from the device. Check Tally before retrying."
        audit.record(db, actor=device_actor(dev), action="outbox.no_result", entity_type="outbox_item",
                     entity_id=str(item.id), label=item.title, summary=item.error, tenant_id=item.tenant_id)
    db.execute(update(SyncJob).where(SyncJob.device_id == dev.id, SyncJob.status == "running",
                                     SyncJob.started_at < now - RUNNING_TIMEOUT)
               .values(status="failed", finished_at=now, error="The device did not finish this sync in time."))


def _queue_auto_jobs(db: Session, dev: Device) -> None:
    now = utcnow()
    for c in db.scalars(select(Company).where(Company.device_id == dev.id, Company.subscribed.is_(True),
                                              Company.auto_sync_minutes > 0)):
        if c.last_synced_at and now - c.last_synced_at < timedelta(minutes=c.auto_sync_minutes):
            continue
        open_job = db.scalar(select(func.count()).select_from(SyncJob).where(SyncJob.company_id == c.id,
                                                                             SyncJob.status.in_(OPEN_JOB)))
        last_auto = db.scalar(select(func.max(SyncJob.created_at)).where(SyncJob.company_id == c.id, SyncJob.trigger == "auto"))
        if open_job or (last_auto and now - last_auto < timedelta(minutes=max(c.auto_sync_minutes, 5))):
            continue
        db.add(SyncJob(tenant_id=c.tenant_id, device_id=dev.id, company_id=c.id, kind="full", trigger="auto",
                       requested_by="auto sync"))


def poll(db: Session, dev: Device, body: PollIn) -> dict:
    dev.agent_version = body.agent_version or dev.agent_version
    dev.hostname = body.hostname or dev.hostname
    dev.status = {**(dev.status or {}), "tally": body.tally, "reported_at": utcnow().isoformat()}
    _expire_stale(db, dev)
    _queue_auto_jobs(db, dev)
    from . import backup as BK  # local import: backup imports this module's models only

    BK.expire_stale(db, dev)
    BK.queue_auto(db, dev)
    db.flush()
    now = utcnow()
    jobs = []
    for j in db.scalars(select(SyncJob).where(SyncJob.device_id == dev.id, SyncJob.status == "queued")
                        .order_by(SyncJob.created_at).limit(5)):
        c = db.get(Company, j.company_id) if j.company_id else None
        j.status, j.started_at = "running", now
        jobs.append({"id": str(j.id), "kind": j.kind, "company_id": str(c.id) if c else None,
                     "company_guid": c.guid if c else None, "company_number": c.number if c else None,
                     "company_name": c.name if c else None, "books_from": c.books_from if c else None,
                     "from_date": j.from_date.isoformat() if j.from_date else None,
                     "to_date": j.to_date.isoformat() if j.to_date else None,
                     "cursors": dict(c.cursors or {}) if c else {}})
    writes = []
    tally_ok = bool((body.tally or {}).get("reachable")) and not (body.tally or {}).get("edu_mode")
    if tally_ok:
        for item in db.scalars(select(OutboxItem).join(Company, Company.id == OutboxItem.company_id)
                               .where(Company.device_id == dev.id, OutboxItem.status == "approved")
                               .order_by(OutboxItem.reviewed_at).limit(10)):
            c = db.get(Company, item.company_id)
            item.status, item.sent_at, item.attempts = "sent", now, item.attempts + 1
            writes.append({"id": str(item.id), "company_guid": c.guid, "company_name": c.name, "title": item.title,
                           "xml": item.xml, "xml_sha256": item.xml_sha256, "action": item.action,
                           "object_type": item.object_type})
    backups = BK.hand_out(db, dev)
    db.commit()
    return {"poll_seconds": get_settings().poll_seconds, "device_name": dev.name, "jobs": jobs, "writes": writes,
            "backups": backups}


def upsert_companies(db: Session, dev: Device, body: AgentCompaniesIn) -> list[Company]:
    now = utcnow()
    seen: set[uuid.UUID] = set()
    out = []
    for ac in body.companies:
        c = db.scalars(select(Company).where(Company.device_id == dev.id, Company.guid == ac.guid,
                                             Company.number == ac.number)).first()
        if c is None:
            c = Company(tenant_id=dev.tenant_id, device_id=dev.id, connector=body.connector, guid=ac.guid, number=ac.number,
                        name=ac.name, auto_sync_minutes=get_settings().default_auto_sync_minutes, cursors={},
                        backup_hours=get_settings().default_backup_hours)
            db.add(c)
            db.flush()
            audit.record(db, actor=device_actor(dev), action="company.found", entity_type="company", entity_id=str(c.id),
                         label=ac.name, summary=f"Found in {body.connector} on {dev.name}", tenant_id=dev.tenant_id)
        c.name, c.gstin, c.state, c.books_from = ac.name, ac.gstin, ac.state, ac.books_from
        c.details, c.is_open, c.last_seen_at = ac.details, ac.is_open, now
        seen.add(c.id)
        out.append(c)
    for c in db.scalars(select(Company).where(Company.device_id == dev.id)):
        if c.id not in seen:
            c.is_open = False
    db.commit()
    return out


def _company_of_device(db: Session, dev: Device, company_id: uuid.UUID) -> Company:
    c = db.get(Company, company_id)
    if c is None or c.device_id != dev.id:
        raise err(404, "company_not_found", "Company not found on this device")
    return c


def _job_of_device(db: Session, dev: Device, job_id: uuid.UUID | None) -> SyncJob | None:
    if job_id is None:
        return None
    j = db.get(SyncJob, job_id)
    if j is None or j.device_id != dev.id:
        raise err(404, "job_not_found", "Sync job not found on this device")
    if j.status != "running":
        raise err(409, "job_not_running", f"This sync job is {j.status}")
    return j


def ingest_records(db: Session, dev: Device, body: AgentRecordsIn) -> dict:
    if len(body.records) > get_settings().max_batch_records:
        raise err(413, "batch_too_large", f"Send at most {get_settings().max_batch_records} records per call")
    c = _company_of_device(db, dev, body.company_id)
    _job_of_device(db, dev, body.job_id)
    now = utcnow()
    guids = [r.guid for r in body.records]
    existing = {r.guid: r for r in db.scalars(select(SyncedRecord).where(
        SyncedRecord.company_id == c.id, SyncedRecord.record_type == body.record_type, SyncedRecord.guid.in_(guids)))} if guids else {}
    created = updated = 0
    for r in body.records:
        row = existing.get(r.guid)
        if row is None:
            row = SyncedRecord(tenant_id=c.tenant_id, company_id=c.id, record_type=body.record_type, guid=r.guid)
            db.add(row)
            existing[r.guid] = row
            created += 1
        else:
            updated += 1
        row.master_id, row.alter_id, row.name, row.parent = r.master_id, r.alter_id, r.name, r.parent
        row.voucher_date, row.amount, row.body, row.deleted, row.synced_at = r.voucher_date, r.amount, r.body, False, now
    db.commit()
    return {"created": created, "updated": updated}


def mark_present(db: Session, dev: Device, body: AgentPresentIn) -> dict:
    c = _company_of_device(db, dev, body.company_id)
    _job_of_device(db, dev, body.job_id)
    keep = set(body.master_ids)
    gone = 0
    for row in db.scalars(select(SyncedRecord).where(SyncedRecord.company_id == c.id,
                                                     SyncedRecord.record_type == body.record_type,
                                                     SyncedRecord.deleted.is_(False), SyncedRecord.master_id.is_not(None))):
        if row.master_id not in keep:
            row.deleted, row.synced_at, gone = True, utcnow(), gone + 1
    db.commit()
    return {"deleted": gone}


def finish_job(db: Session, dev: Device, job_id: uuid.UUID, body: AgentJobResult) -> SyncJob:
    j = _job_of_device(db, dev, job_id)
    assert j is not None
    now = utcnow()
    j.status, j.finished_at, j.counts, j.error = body.status, now, body.counts, body.error
    if j.company_id and body.status == "done":
        c = db.get(Company, j.company_id)
        c.cursors = {**(c.cursors or {}), **{k: int(v) for k, v in body.cursors.items()}}
        c.last_synced_at = now
    c_name = db.get(Company, j.company_id).name if j.company_id else ""
    audit.record(db, actor=device_actor(dev), action=f"sync.{body.status}", entity_type="sync_job", entity_id=str(j.id),
                 label=c_name, summary=(body.error[:300] if body.error else f"{j.kind} sync {body.status}"),
                 tenant_id=j.tenant_id, emit=body.status == "failed" or j.trigger != "auto")
    db.commit()
    return j


def write_result(db: Session, dev: Device, item_id: uuid.UUID, body: AgentWriteResult) -> OutboxItem:
    item = db.get(OutboxItem, item_id)
    if item is None or db.get(Company, item.company_id).device_id != dev.id:
        raise err(404, "outbox_not_found", "Outbox item not found on this device")
    if item.status != "sent":
        raise err(409, "outbox_not_sent", f"This write is {item.status}")
    if body.xml_sha256 != item.xml_sha256:
        raise err(409, "xml_mismatch", "The device reported on different XML than was approved")
    now = utcnow()
    item.tally_response, item.error = body.response, body.error
    if body.ok:
        item.status, item.pushed_at, item.master_id = "pushed", now, body.master_id or item.master_id
    else:
        item.status = "failed"
    audit.record(db, actor=device_actor(dev), action=f"outbox.{item.status}", entity_type="outbox_item",
                 entity_id=str(item.id), label=item.title,
                 summary=("Written to Tally" if body.ok else f"Tally refused: {body.error[:300]}"), tenant_id=item.tenant_id)
    db.commit()
    return item


# ---------------------------------------------------------------- outbox (maker-checker)
MASTER_LABEL = {"ledger": "ledger", "group": "group", "stock_group": "stock group", "unit": "unit", "stock_item": "stock item"}


def _title(object_type: str, payload) -> str:  # noqa: ANN001
    if isinstance(payload, (VoucherIn, InvoiceIn)):
        amt = payload.total()
        verb = {"create": "", "alter": "Alter ", "delete": "Delete "}[payload.action]
        num = f" {payload.number}" if payload.number else ""
        who = f" {payload.party_ledger}" if isinstance(payload, InvoiceIn) else ""
        return (f"{verb}{payload.voucher_type}{num}{who} {payload.date.strftime('%d-%m-%Y')}"
                + (f" Rs {amt:,.2f}" if amt and payload.action != "delete" else ""))[:300]
    verb = {"create": "New", "alter": "Alter", "delete": "Delete"}[payload.action]
    name = getattr(payload, "name", None) or getattr(payload, "symbol", "")
    parent = getattr(payload, "parent", "")
    return f"{verb} {MASTER_LABEL[object_type]} {name}" + (f" ({parent})" if parent else "")


def create_item(db: Session, *, tenant: str, body: OutboxCreate, preparer_id: str, preparer_name: str,
                source_app: str = "pracbridge", actor: User | audit.SystemActor | None = None) -> OutboxItem:
    c = db.get(Company, body.company_id)
    if c is None or c.tenant_id != tenant:
        raise err(404, "company_not_found", "Company not found")
    if body.source_ref:
        dup = db.scalars(select(OutboxItem).where(OutboxItem.tenant_id == tenant, OutboxItem.source_app == source_app,
                                                  OutboxItem.source_ref == body.source_ref,
                                                  OutboxItem.status.not_in(("rejected", "cancelled")))).first()
        if dup is not None:
            return dup  # idempotent for callers that retry
    payload = body.payload()
    xml = BUILDERS[body.object_type](c.name, payload)
    item = OutboxItem(tenant_id=tenant, company_id=c.id, object_type=body.object_type, action=payload.action,
                      title=_title(body.object_type, payload), payload=payload.model_dump(mode="json"), xml=xml,
                      xml_sha256=sha256(xml), status="pending_approval", source_app=source_app, source_ref=body.source_ref,
                      prepared_by_id=preparer_id, prepared_by=preparer_name, tally_response={})
    db.add(item)
    db.flush()
    audit.record(db, actor=actor, action="outbox.created", entity_type="outbox_item", entity_id=str(item.id),
                 label=item.title, party_id=c.party_id, summary=f"For {c.name}; waiting for approval", tenant_id=tenant)
    db.commit()
    return item


def can_review(user: User, item: OutboxItem) -> bool:
    from ..vendor.pracauth_client import at_least

    return item.status in REVIEWABLE and at_least(user.level, "manager") and item.prepared_by_id != user.pracauth_user_id


def review(db: Session, user: User, item: OutboxItem, approve: bool, note: str) -> OutboxItem:
    if item.status not in REVIEWABLE:
        raise err(409, "not_pending", f"This write is {item.status}")
    if item.prepared_by_id == user.pracauth_user_id:
        raise err(403, "maker_checker", "Someone other than the preparer must approve or reject this write")
    item.status = "approved" if approve else "rejected"
    item.reviewed_by_id, item.reviewed_by = user.pracauth_user_id, user.display_name or user.email
    item.reviewed_at, item.review_note = utcnow(), note
    c = db.get(Company, item.company_id)
    audit.record(db, actor=user, action=f"outbox.{item.status}", entity_type="outbox_item", entity_id=str(item.id),
                 label=item.title, party_id=c.party_id if c else None, summary=note or item.status, tenant_id=item.tenant_id)
    db.commit()
    return item


def review_many(db: Session, user: User, tenant: str, ids: list[uuid.UUID], note: str) -> dict:
    """Approve several writes at once (bank statement batches). The preparer's own items are skipped, not failed."""
    done, skipped = [], []
    for item in db.scalars(select(OutboxItem).where(OutboxItem.tenant_id == tenant, OutboxItem.id.in_(ids))):
        if item.status in REVIEWABLE and item.prepared_by_id != user.pracauth_user_id:
            review(db, user, item, True, note)
            done.append(str(item.id))
        else:
            skipped.append(str(item.id))
    return {"approved": done, "skipped": skipped}


def cancel(db: Session, user: User, item: OutboxItem) -> OutboxItem:
    from ..vendor.pracauth_client import at_least

    if item.status not in ("pending_approval", "approved", "failed"):
        raise err(409, "cannot_cancel", f"A {item.status} write cannot be cancelled")
    if item.prepared_by_id != user.pracauth_user_id and not at_least(user.level, "manager"):
        raise err(403, "insufficient_level", "Only the preparer or a manager can cancel")
    item.status = "cancelled"
    audit.record(db, actor=user, action="outbox.cancelled", entity_type="outbox_item", entity_id=str(item.id),
                 label=item.title, tenant_id=item.tenant_id)
    db.commit()
    return item


def retry(db: Session, user: User, item: OutboxItem) -> OutboxItem:
    """A failed write goes back to approved. The person retrying confirms they checked Tally (it was not written)."""
    if item.status != "failed":
        raise err(409, "not_failed", "Only a failed write can be retried")
    if item.prepared_by_id == user.pracauth_user_id:
        raise err(403, "maker_checker", "Someone other than the preparer must retry this write")
    item.status, item.error = "approved", ""
    item.reviewed_by_id, item.reviewed_by, item.reviewed_at = user.pracauth_user_id, user.display_name or user.email, utcnow()
    audit.record(db, actor=user, action="outbox.retry", entity_type="outbox_item", entity_id=str(item.id),
                 label=item.title, summary="Sent again after checking Tally", tenant_id=item.tenant_id)
    db.commit()
    return item


def record_counts(db: Session, company_id: uuid.UUID) -> dict[str, int]:
    rows = db.execute(select(SyncedRecord.record_type, func.count()).where(SyncedRecord.company_id == company_id,
                                                                           SyncedRecord.deleted.is_(False))
                      .group_by(SyncedRecord.record_type)).all()
    return {t: n for t, n in rows}


def summary(db: Session, tenant: str) -> dict:
    devs = list(db.scalars(select(Device).where(Device.tenant_id == tenant, Device.revoked_at.is_(None))))
    cnt = lambda q: db.scalar(select(func.count()).select_from(q.subquery())) or 0  # noqa: E731
    week = utcnow() - timedelta(days=7)
    return {
        "devices": len(devs), "devices_online": sum(1 for d in devs if is_online(d)),
        "companies": cnt(select(Company.id).where(Company.tenant_id == tenant)),
        "companies_subscribed": cnt(select(Company.id).where(Company.tenant_id == tenant, Company.subscribed.is_(True))),
        "pending_approval": cnt(select(OutboxItem.id).where(OutboxItem.tenant_id == tenant, OutboxItem.status == "pending_approval")),
        "failed_writes": cnt(select(OutboxItem.id).where(OutboxItem.tenant_id == tenant, OutboxItem.status == "failed")),
        "jobs_running": cnt(select(SyncJob.id).where(SyncJob.tenant_id == tenant, SyncJob.status.in_(OPEN_JOB))),
        "jobs_failed_7d": cnt(select(SyncJob.id).where(SyncJob.tenant_id == tenant, SyncJob.status == "failed",
                                                       SyncJob.created_at >= week)),
    }

