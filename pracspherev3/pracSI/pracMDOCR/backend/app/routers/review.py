"""Review of extracted fields: list, confirm, correct, reject, add / not in document, reveal (REV-01..04, PII-03)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import manager, member, viewer
from ..database import get_db, utcnow
from ..models import ExtractedField, FieldCorrection, Job, Page, User
from ..schemas import AddFieldIn, CorrectIn, DocTypeRef, FieldOut, FieldsOut, ReasonIn, RevealOut
from ..services import storage
from ..services.checklist import derive_status, doc_type_for, steps_by_key, wake
from ..services.fields.masking import mask
from ..services.fields.patterns import mask_text
from ..services.fields.validators import VAULT_TYPES, validate
from ..services.pagetext import index_text
from ..services.runner import PLAIN_TYPES, page_words, resolve_value
from ..services.tenant_settings import effective
from ..services.vault import VaultItem, VaultRefused, VaultUnavailable, get_vault
from .jobs import err, job_for_user

router = APIRouter()


def display_of(f: ExtractedField) -> str:
    if f.review_status == "not_in_document":
        return "(not in document)"
    if f.value_enc:
        try:
            return storage.decrypt_text(f.value_enc)
        except Exception:  # noqa: BLE001
            return ""
    return f.masked_display


def field_out(f: ExtractedField) -> FieldOut:
    return FieldOut(id=f.id, key=f.field_key, type=f.field_type, label=f.label, required=f.required, expected=f.expected,
                    vault=f.vault, token=f.value_token, display=display_of(f),
                    value=f.value_plain if (not f.vault and f.field_type in PLAIN_TYPES) else None,
                    confidence=float(f.confidence), source=f.source, rule_id=f.rule_id, page=f.page_no, bbox=f.bbox,
                    validation=f.validation, validation_message=f.validation_message, char_diff=list(f.char_diff or []),
                    review_reason=f.review_reason, review_status=f.review_status, reviewed_by_name=f.reviewed_by_name,
                    reviewed_at=f.reviewed_at)


def _field(db: Session, job: Job, fid: uuid.UUID) -> ExtractedField:
    f = db.get(ExtractedField, fid)
    if f is None or f.job_id != job.id:
        raise err(404, "field_not_found", "Field not found")
    return f


def _open(job: Job) -> None:
    if job.status in ("purged", "cancelled"):
        raise err(409, "job_closed", f"Job is {job.status}")


def _expected(db: Session, job: Job) -> list[dict]:
    dt = doc_type_for(db, job)
    return list(dt.expected_fields) if dt else []


def _after_change(db: Session, job: Job, user: User) -> None:
    wake(job)
    derive_status(db, job, user)


@router.get("/jobs/{job_id}/fields", response_model=FieldsOut)
def list_fields(job_id: uuid.UUID, user: User = Depends(viewer), db: Session = Depends(get_db)):
    job = job_for_user(db, job_id, user)
    fields = db.scalars(select(ExtractedField).where(ExtractedField.job_id == job.id)).all()
    order = {e["key"]: i for i, e in enumerate(_expected(db, job))}
    fields = sorted(fields, key=lambda f: (0 if f.expected else 1, order.get(f.field_key, 999), f.page_no or 0, f.field_key))
    have = {f.field_key for f in fields}
    ex = steps_by_key(job)["extract"]
    missing = [m for m in (ex.detail or {}).get("missing", []) if m["key"] not in have]
    dt = doc_type_for(db, job)
    return FieldsOut(fields=[field_out(f) for f in fields], missing=missing, threshold=effective(db, job.tenant_id).confidence_threshold,
                     template=DocTypeRef(code=job.doc_type_code, name=dt.name if dt else None,
                                         version=dt.version if dt else None, require_review=bool(dt and dt.require_review)))


def _review(f: ExtractedField, user: User, status: str) -> None:
    f.review_status, f.reviewed_by_user_id = status, user.pracauth_user_id
    f.reviewed_by_name, f.reviewed_at = user.display_name or user.email, utcnow()


@router.post("/jobs/{job_id}/fields/{fid}/confirm", response_model=FieldOut)
def confirm_field(job_id: uuid.UUID, fid: uuid.UUID, request: Request, user: User = Depends(member),
                  db: Session = Depends(get_db)):
    job = job_for_user(db, job_id, user)
    _open(job)
    f = _field(db, job, fid)
    _review(f, user, "confirmed")
    audit.record(db, actor=user, action="field.confirm", entity_type="ocr_job", entity_id=str(job.id), label=job.job_no,
                 request=request, summary=f"{job.job_no} {f.field_key} confirmed",
                 metadata={"field": f.field_key, "masked": f.masked_display})
    _after_change(db, job, user)
    db.commit()
    return field_out(f)


@router.post("/jobs/{job_id}/fields/{fid}/reject", response_model=FieldOut)
def reject_field(job_id: uuid.UUID, fid: uuid.UUID, request: Request, user: User = Depends(member),
                 db: Session = Depends(get_db)):
    job = job_for_user(db, job_id, user)
    _open(job)
    f = _field(db, job, fid)
    _review(f, user, "rejected")
    audit.record(db, actor=user, action="field.reject", entity_type="ocr_job", entity_id=str(job.id), label=job.job_no,
                 request=request, summary=f"{job.job_no} {f.field_key} rejected", metadata={"field": f.field_key})
    _after_change(db, job, user)
    db.commit()
    return field_out(f)


def _set_value(db: Session, job: Job, f: ExtractedField, value: str) -> str:
    """Validate and store a reviewer value: vault types go to the vault (token), others plain or encrypted.
    Returns the normalised value (memory only)."""
    norm, check = validate(value, f.field_type)
    if check.status != "valid":
        raise err(422, "value_invalid", f"{f.label or f.field_key}: {check.message}")
    if f.field_type == "aadhaar":
        digits = "".join(ch for ch in norm if ch.isdigit())
        norm = "XXXXXXXX" + digits[-4:]  # only the last 4 are kept (PII-01)
    if f.vault:
        try:
            (tok, _m), = get_vault().store([VaultItem(f.field_type, norm, job.purpose, (job.party_ids or [None])[0])],
                                           tenant=job.tenant_id, source_ref=str(job.id))
        except VaultUnavailable:
            raise err(503, "vault_unavailable", "The vault is unreachable; try again shortly")
        except VaultRefused:
            raise err(502, "vault_refused", "The vault refused the value")
        f.value_token, f.masked_display = tok, mask(norm, f.field_type, vaulted=True)
    elif f.field_type in PLAIN_TYPES:
        f.value_plain, f.masked_display, f.value_enc = norm[:100], mask(norm, f.field_type), None
    else:
        f.value_enc, f.masked_display = storage.encrypt_text(norm), ""
    f.validation, f.validation_message = check.status, check.message
    return norm


def _char_diff(old: str | None, new: str) -> list[dict]:
    if not old or len(old) != len(new):
        return []
    return [{"pos": i + 1, "from": a, "to": b} for i, (a, b) in enumerate(zip(old, new)) if a != b]


def _snippet(db: Session, f: ExtractedField) -> str:
    if not f.text_span:
        return ""
    p = db.scalar(select(Page).where(Page.job_id == f.job_id, Page.page_no == f.text_span["page"]))
    if p is None or not p.text_ref:
        return ""
    text = index_text(page_words(p)).text
    a, b = max(0, f.text_span["start"] - 40), f.text_span["end"] + 40
    return mask_text(text[a:b].replace("\n", " "))[:500]


@router.patch("/jobs/{job_id}/fields/{fid}", response_model=FieldOut)
def correct_field(job_id: uuid.UUID, fid: uuid.UUID, body: CorrectIn, request: Request, user: User = Depends(member),
                  db: Session = Depends(get_db)):
    """REV-02/03: correct a value; re-validated; the correction is kept (masked + tokens) for rule suggestions."""
    job = job_for_user(db, job_id, user)
    _open(job)
    f = _field(db, job, fid)
    old_raw = resolve_value(db, f) if f.vault else None  # memory only, for the character diff
    old_token, old_masked = f.value_token, f.masked_display  # "" for encrypted names/addresses
    new = _set_value(db, job, f, body.value)
    diff = _char_diff(old_raw, new) if f.vault else []
    db.add(FieldCorrection(tenant_id=job.tenant_id, job_id=job.id, field_id=f.id, doc_type_code=job.doc_type_code,
                           field_key=f.field_key, field_type=f.field_type, old_token=old_token, new_token=f.value_token,
                           old_masked=old_masked, new_masked=f.masked_display,
                           snippet_masked=_snippet(db, f), rule_id=f.rule_id, char_diff=diff,
                           created_by_user_id=user.pracauth_user_id))
    f.source, f.confidence = "reviewer", 0.99
    f.char_diff = diff
    _review(f, user, "corrected")
    audit.record(db, actor=user, action="field.correct", entity_type="ocr_job", entity_id=str(job.id), label=job.job_no,
                 request=request, summary=f"{job.job_no} {f.field_key} corrected",
                 metadata={"field": f.field_key, "old": old_masked, "new": f.masked_display,
                           "char_diff": diff, "note": body.note[:200]})
    _after_change(db, job, user)
    db.commit()
    return field_out(f)


@router.post("/jobs/{job_id}/fields", response_model=FieldOut, status_code=201)
def add_field(job_id: uuid.UUID, body: AddFieldIn, request: Request, user: User = Depends(member),
              db: Session = Depends(get_db)):
    """REV-02: add a missing field (value goes to the vault for identifier types) or mark it not in document."""
    job = job_for_user(db, job_id, user)
    _open(job)
    exp = next((e for e in _expected(db, job) if e["key"] == body.field_key), None)
    if exp is None:
        raise err(422, "field_key_unknown", "This doc type does not expect that field")
    if db.scalar(select(ExtractedField).where(ExtractedField.job_id == job.id, ExtractedField.field_key == body.field_key)):
        raise err(409, "field_exists", "The field already exists; correct it instead")
    f = ExtractedField(job_id=job.id, output_version=job.output_version, field_key=exp["key"], field_type=exp["type"],
                       label=exp.get("label", exp["key"]), required=bool(exp.get("required")), expected=True,
                       vault=bool(exp.get("vault", exp["type"] in VAULT_TYPES)), confidence=0.99, source="reviewer",
                       page_no=body.page_no, bbox=body.bbox, char_diff=[])
    if body.not_in_document:
        f.confidence, f.validation = 0, "unchecked"
        _review(f, user, "not_in_document")
    else:
        if not body.value:
            raise err(422, "value_required", "Enter the value or mark the field not in the document")
        _set_value(db, job, f, body.value)
        _review(f, user, "corrected")
    db.add(f)
    db.flush()
    audit.record(db, actor=user, action="field.add", entity_type="ocr_job", entity_id=str(job.id), label=job.job_no,
                 request=request, summary=f"{job.job_no} {f.field_key} "
                                          + ("marked not in document" if body.not_in_document else "added"),
                 metadata={"field": f.field_key, "masked": f.masked_display, "not_in_document": body.not_in_document})
    _after_change(db, job, user)
    db.commit()
    return field_out(f)


def reveal_value(db: Session, job: Job, f: ExtractedField, user: User, reason: str, request: Request | None,
                 audit_each: bool = True) -> str:
    if f.vault:
        if not f.value_token:
            raise err(409, "no_token", "This value is not in the vault yet (vault step)")
        try:
            value = get_vault().reveal(f.value_token, tenant=job.tenant_id, purpose=job.purpose, reason=reason,
                                       user=user.email or user.pracauth_user_id, job_ref=str(job.id))
        except VaultUnavailable:
            raise err(503, "vault_unavailable", "The vault is unreachable; try again shortly")
        except VaultRefused:
            raise err(502, "vault_refused", "The vault refused the reveal")
    else:
        value = f.value_plain or display_of(f)
    if audit_each:
        audit.record(db, actor=user, action="field.reveal", entity_type="ocr_job", entity_id=str(job.id),
                     label=job.job_no, request=request, summary=f"{job.job_no} {f.field_key} revealed",
                     metadata={"field": f.field_key, "token": f.value_token, "reason": reason[:300],
                               "purpose": job.purpose, "job_id": str(job.id)})
    return value


@router.post("/jobs/{job_id}/fields/{fid}/reveal", response_model=RevealOut)
def reveal_field(job_id: uuid.UUID, fid: uuid.UUID, body: ReasonIn, request: Request, user: User = Depends(manager),
                 db: Session = Depends(get_db)):
    """PII-03: manager only, reason required, audited here (PracSIVault keeps its own audit). Shown 60 s, no-store."""
    job = job_for_user(db, job_id, user)
    if not body.reason.strip():
        raise err(422, "reason_required", "Give a reason for revealing this value")
    f = _field(db, job, fid)
    value = reveal_value(db, job, f, user, body.reason.strip(), request)
    db.commit()
    return JSONResponse(RevealOut(value=value).model_dump(), headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- review queue (REV-06)
REASON_KINDS = ["low_confidence", "invalid", "missing", "ai_sourced", "doc_type_unsure", "template_requires_review"]


@router.get("/review/queue")
def review_queue(user: User = Depends(member), db: Session = Depends(get_db), view: str = "all",
                 reason: str | None = None, doc_type: str | None = None, q: str | None = None,
                 page: int = 1, page_size: int = 25):
    """Waiting jobs, oldest first, with the reason per job. `view=mine` = waiting jobs submitted by someone else
    (the ones this user can review under maker-checker)."""
    from .jobs import tenant_of

    page, page_size = max(1, page), min(100, max(1, page_size))
    tenant = tenant_of(user)
    base = select(Job).where(Job.tenant_id == tenant, Job.status == "waiting_for_human")
    rows = db.scalars(base.order_by(Job.updated_at.asc())).all()
    now = utcnow()

    def kinds(j: Job) -> list[str]:
        return sorted({r.split(":")[0] for r in (j.review_reasons or [])}, key=lambda k: REASON_KINDS.index(k)
                      if k in REASON_KINDS else 99)

    def others(j: Job) -> bool:
        return j.created_by_user_id != user.pracauth_user_id

    counts = {"all": len(rows), "mine": sum(1 for j in rows if others(j))}
    reason_counts = {k: sum(1 for j in rows if k in kinds(j)) for k in REASON_KINDS}
    sel = [j for j in rows if (view != "mine" or others(j))]
    if reason:
        sel = [j for j in sel if reason in kinds(j)]
    if doc_type:
        sel = [j for j in sel if (j.doc_type_code or "") == doc_type]
    if q:
        ql = q.strip().lower()
        sel = [j for j in sel if ql in f"{j.job_no} {j.file_name} {j.source_ref}".lower()]
    total = len(sel)
    items = []
    for j in sel[(page - 1) * page_size: page * page_size]:
        items.append({"id": str(j.id), "job_no": j.job_no, "file_name": j.file_name, "source_app": j.source_app,
                      "source_ref": j.source_ref, "doc_type_code": j.doc_type_code, "doc_type_unsure": j.doc_type_unsure,
                      "data_class": j.data_class, "purpose": j.purpose, "created_by_name": j.created_by_name,
                      "submitted_by_me": not others(j), "created_at": j.created_at.isoformat().replace("+00:00", "Z"),
                      "waiting_since": j.updated_at.isoformat().replace("+00:00", "Z"),
                      "waiting_minutes": int((now - j.updated_at).total_seconds() // 60),
                      "reasons": list(j.review_reasons or []), "reason_kinds": kinds(j)})
    return {"items": items, "total": total, "page": page, "page_size": page_size, "counts": counts,
            "reason_counts": reason_counts}
