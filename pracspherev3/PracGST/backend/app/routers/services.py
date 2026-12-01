"""GST registration services and appeals as checklist jobs (gap1 P2-01): REG-01, REG-14 (core / non-core), REG-16,
REG-18 (reply to REG-17), REG-21 (revocation), RFD-11 (LUT) and APL-01 / APL-05 (appeals).

Repo HARD RULE 3: the steps are a checklist, ticked in any order. The only locks are a step's own evidence (documents
received, a draft to review, the ARN, the pre-deposit paid, the order's outcome) and maker-checker (the approver is not
the person who prepared the draft; MAKER_CHECKER=off relaxes it for a one-person practice). An appeal's approval also
needs a verified GST rate set (gap1 P0-07), because the pre-deposit is a statutory figure.

Record keeping only: nothing is filed. Drafts go to PracDraftDesk for review and export; document copies go to PracVault
(contract 6); only their ids are kept here. Time limits: PracHub compliance engine when it has an event rule, else the
cited local table (`gst/registration.py`, `gst/rates.py`, UNVERIFIED) with a warning.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, object_session

from .. import access as ACC
from .. import audit, compliance_engine, draftdesk_client, rate_register, vault_client
from ..config import settings
from ..db import get_db
from ..gst import registration as REG
from ..gst.appeals import LEVELS, pre_deposit
from ..models import GstNotice, GstServiceJob, ReturnFiling, User
from ..security import current_user
from .common import get_taxpayer_or_404

router = APIRouter(prefix="/api/gst-jobs", tags=["registration and appeals"])
MAX_DOC_BYTES = 10 * 1024 * 1024
_FACT_MAX = 2000


class JobIn(BaseModel):
    taxpayer_id: uuid.UUID
    kind: str
    notice_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)
    event_date: date | None = None
    facts: dict[str, Any] = Field(default_factory=dict)


class JobPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    event_date: date | None = None
    facts: dict[str, Any] | None = None
    outcome: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=4000)
    arn: str | None = Field(default=None, max_length=32)
    filed_date: date | None = None
    pre_deposit_paid_amount: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    pre_deposit_paid_date: date | None = None
    assignee_user_id: uuid.UUID | None = None


class DocIn(BaseModel):
    received: bool
    note: str | None = Field(default=None, max_length=300)


class DraftIn(BaseModel):
    text: str = Field(max_length=50000)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _clean_facts(kind: str, facts: dict[str, Any]) -> dict[str, Any]:
    allowed = {k for k, _ in REG.SERVICES[kind]["facts"]} | {"order_date"}
    out = {}
    for k, v in (facts or {}).items():
        if k not in allowed:
            raise HTTPException(422, {"field": f"facts.{k}", "message": f"Unknown input for {REG.SERVICES[kind]['form']}"})
        if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
            v = str(v)
        if v is not None and not isinstance(v, (str, bool)):
            raise HTTPException(422, {"field": f"facts.{k}", "message": "Must be text, a number or yes/no"})
        out[k] = v[:_FACT_MAX] if isinstance(v, str) else v
    if kind == "appeal":
        lvl = out.get("level")
        if lvl not in (None, "", *LEVELS):
            raise HTTPException(422, {"field": "facts.level", "message": f"level must be one of {', '.join(LEVELS)}"})
        for k in ("disputed_igst", "disputed_cgst", "disputed_sgst", "disputed_cess", "admitted_amount", "penalty"):
            if out.get(k) not in (None, ""):
                try:
                    if Decimal(str(out[k])) < 0:
                        raise ValueError
                except Exception:  # noqa: BLE001
                    raise HTTPException(422, {"field": f"facts.{k}", "message": "Enter an amount of 0 or more"}) from None
    return out


def _yes(v: Any) -> bool:
    return v is True or str(v).strip().lower() in ("yes", "y", "true", "1")


def appeal_calc(j: GstServiceJob) -> dict | None:
    if j.kind != "appeal":
        return None
    f = j.facts or {}
    level = f.get("level") or "first_appeal"
    calc = pre_deposit(level, {h: f.get(f"disputed_{h}") or 0 for h in ("igst", "cgst", "sgst", "cess")},
                       f.get("admitted_amount") or 0, penalty_only=_yes(f.get("penalty_only")), penalty=f.get("penalty") or 0)
    paid = float(j.pre_deposit_paid_amount) if j.pre_deposit_paid_amount is not None else None
    calc["paid"] = paid
    calc["short_by"] = round(max(calc["total"] - (paid or 0), 0), 2)
    return calc


def deadline(j: GstServiceJob) -> dict:
    out = REG.deadline(j.kind, j.event_date, j.facts or {})
    eng = compliance_engine.resolve_event(REG.SERVICES[j.kind].get("engine_code"), j.event_date)
    if eng:
        out.update(due_date=eng["due_date"], source="engine", verified=eng["verified"],
                   warning=eng["warning"] or ("" if eng["verified"] else REG.UNVERIFIED), citation=eng["citation"] or out["citation"])
    elif j.event_date is not None:
        out["warning"] = out["warning"] + " " + compliance_engine.LOCAL_WARNING
    if out.get("due_date"):
        out["days_left"] = (date.fromisoformat(out["due_date"]) - date.today()).days
    return out


def pending_returns(db: Session, j: GstServiceJob) -> list[dict] | None:
    """Revocation / cancellation: tracker returns due up to the trigger date (or today) that are not filed."""
    if j.kind not in ("revocation", "cancellation"):
        return None
    upto = j.event_date or date.today()
    rows = (db.query(ReturnFiling).filter(ReturnFiling.taxpayer_id == j.taxpayer_id, ReturnFiling.status != "filed",
                                          ReturnFiling.due_date <= upto).order_by(ReturnFiling.due_date).all())
    return [{"id": r.id, "return_type": r.return_type, "period": r.period, "due_date": r.due_date.isoformat()} for r in rows]


def _lock(j: GstServiceJob, ticked: dict, key: str, user: User | None) -> str | None:
    """Only the step's own evidence and maker-checker; never step order (repo HARD RULE 3)."""
    svc = REG.SERVICES[j.kind]
    if key == "documents_collected":
        missing = [d[1] for d in svc["documents"] if d[0] not in (j.documents or {})]
        if missing:
            return f"Mark every document received first ({len(missing)} of {len(svc['documents'])} still missing)."
    if key == "pre_deposit_paid":
        calc = appeal_calc(j)
        if j.pre_deposit_paid_amount is None or not j.pre_deposit_paid_date:
            return "Enter the amount paid and the payment date (from the challan) first."
        if calc and calc["short_by"] > 0:
            return f"The amount paid is Rs {calc['short_by']:.2f} less than the pre-deposit worked out."
    if key == "draft_prepared" and not (j.draft_text or "").strip():
        return "Generate or write the draft first (Draft card)."
    if key == "reviewed":
        prep = ticked.get("draft_prepared")
        if not prep:
            return "Approval needs a prepared draft to review (tick 'Application / reply drafted' first)."
        if settings.maker_checker and user is not None and prep.get("by_id") == str(user.id):
            return "You prepared this draft; a different person must approve it (maker-checker)."
        if j.kind == "appeal":
            sess = object_session(j)
            st = rate_register.status(sess) if sess is not None else {"verified": False, "lock_reason": rate_register.WARNING}
            if not st["verified"]:
                return st["lock_reason"]
    if key == "filed" and "reviewed" not in ticked:
        return "Filing opens after a second person has approved the draft (maker-checker) and needs the ARN."
    if key == "order_received" and not (j.outcome or "").strip():
        return "Record the outcome of the order first (Outcome field)."
    return None


def _derive_status(done: set[str]) -> str:
    if "order_received" in done:
        return "closed"
    if "filed" in done:
        return "filed"
    if "reviewed" in done:
        return "ready_to_file"
    return "in_progress" if done else "not_started"


def _out(db: Session, j: GstServiceJob, user: User | None = None) -> dict:
    svc = REG.SERVICES[j.kind]
    ticked = dict(j.checklist or {})
    steps = []
    for k in svc["steps"]:
        t = ticked.get(k)
        reason = None if t else _lock(j, ticked, k, user)
        steps.append({"key": k, "label": REG.STEP_LABELS[k], "done": bool(t), "by": (t or {}).get("by"),
                      "at": (t or {}).get("at"), "locked": bool(reason), "lock_reason": reason})
    docs = []
    for key, label, why in svc["documents"]:
        d = (j.documents or {}).get(key)
        docs.append({"key": key, "label": label, "why": why, "received": bool(d), "by": (d or {}).get("by"),
                     "at": (d or {}).get("at"), "note": (d or {}).get("note") or "",
                     "vault_document_id": (d or {}).get("vault_document_id")})
    d = {c.name: getattr(j, c.name) for c in GstServiceJob.__table__.columns if c.name not in ("checklist", "documents")}
    tp = j.taxpayer
    d.update({
        "form": svc["form"], "kind_label": svc["label"],
        "guidance": {"what": svc["what"], "when": svc["when"], "after": svc["after"], "trigger": svc["trigger"]},
        "fact_fields": [{"key": k, "label": lbl} for k, lbl in svc["facts"]],
        "taxpayer": {"id": tp.id, "name": tp.trade_name or tp.legal_name, "gstin": tp.gstin} if tp else None,
        "notice": {"id": j.notice.id, "form": j.notice.form, "reference_no": j.notice.reference_no} if j.notice else None,
        "documents": docs, "documents_received": sum(1 for x in docs if x["received"]),
        "steps": steps, "steps_total": len(steps), "steps_done": sum(1 for s in steps if s["done"]),
        "deadline": deadline(j), "appeal": appeal_calc(j), "pending_returns": pending_returns(db, j),
        "rates": rate_register.status(db), "assignee_name": j.assignee.username if j.assignee else "",
    })
    return d


def _get(db: Session, jid: uuid.UUID) -> GstServiceJob:
    j = db.get(GstServiceJob, jid)
    if not j or not ACC.can_open(db, j.taxpayer_id):  # gap1 P0-07 per-client access: 404, not 403
        raise HTTPException(404, "Job not found")
    return j


def _label(j: GstServiceJob) -> str:  # audit label: never a reference number
    return f"{REG.SERVICES[j.kind]['form']} {REG.SERVICES[j.kind]['label']}"


def _audit(db: Session, request: Request, user: User, j: GstServiceJob, action: str, summary: str, meta: dict | None = None):
    tp = get_taxpayer_or_404(db, j.taxpayer_id)
    audit.taxpayer_activity(db, request, user, tp, f"gst_job.{action}", "gst_job", j.id, _label(j), summary,
                            {"kind": j.kind, **(meta or {})})


# ------------------------------------------------------------------ routes
@router.get("/meta")
def meta():
    return {"kinds": [{"kind": k, "form": s["form"], "label": s["label"], "what": s["what"], "when": s["when"],
                       "trigger": s["trigger"], "facts": [{"key": a, "label": b} for a, b in s["facts"]],
                       "documents": [{"key": a, "label": b, "why": c} for a, b, c in s["documents"]],
                       "steps": [{"key": x, "label": REG.STEP_LABELS[x]} for x in s["steps"]]}
                      for k, s in REG.SERVICES.items()],
            "appeal_levels": [{"code": k, "label": v} for k, v in LEVELS.items()]}


@router.get("")
def list_jobs(taxpayer_id: uuid.UUID, kind: str | None = None, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    get_taxpayer_or_404(db, taxpayer_id)
    q = db.query(GstServiceJob).filter(GstServiceJob.taxpayer_id == taxpayer_id)
    if kind:
        q = q.filter(GstServiceJob.kind == kind)
    return [_out(db, j, user) for j in q.order_by(GstServiceJob.created_at.desc()).all()]


@router.post("", status_code=201)
def create_job(body: JobIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if body.kind not in REG.SERVICES:
        raise HTTPException(422, {"field": "kind", "message": f"kind must be one of {', '.join(REG.SERVICES)}"})
    tp = get_taxpayer_or_404(db, body.taxpayer_id)
    facts = _clean_facts(body.kind, body.facts)
    event = body.event_date
    n = None
    if body.notice_id is not None:
        n = db.get(GstNotice, body.notice_id)
        if not n or n.taxpayer_id != tp.id:
            raise HTTPException(422, {"field": "notice_id", "message": "That notice is not a notice of this taxpayer"})
        if body.kind in ("revocation", "appeal") and n.reference_no:
            facts.setdefault("order_ref", n.reference_no)
        if event is None:  # the trigger date the notice already holds
            event = (n.order_communicated_date or n.received_date or n.order_date or n.issue_date) if body.kind == "appeal" \
                else (n.received_date or n.issue_date)
    j = GstServiceJob(taxpayer_id=tp.id, kind=body.kind, notice_id=n.id if n else None, event_date=event, facts=facts,
                      title=(body.title or "").strip() or REG.SERVICES[body.kind]["label"], documents={}, checklist={},
                      created_by=user.username, draft_text="", outcome="", notes="")
    db.add(j)
    db.flush()
    _audit(db, request, user, j, "created", f"{_label(j)} job started", {"notice": bool(n)})
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


@router.get("/{jid}")
def get_job(jid: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _out(db, _get(db, jid), user)


@router.patch("/{jid}")
def patch_job(jid: uuid.UUID, body: JobPatch, request: Request, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    j = _get(db, jid)
    ch = body.model_dump(exclude_unset=True)
    if "facts" in ch:
        j.facts = {**(j.facts or {}), **_clean_facts(j.kind, ch.pop("facts") or {})}
    if "assignee_user_id" in ch and ch["assignee_user_id"] is not None and db.get(User, ch["assignee_user_id"]) is None:
        raise HTTPException(422, {"field": "assignee_user_id", "message": "Unknown user"})
    for k, v in ch.items():
        if k == "arn" and v is not None:
            v = v.strip() or None
        if k in ("outcome", "notes") and v is None:
            v = ""
        setattr(j, k, v)
    ticked = j.checklist or {}
    if "filed" in ticked and not j.arn:
        raise HTTPException(422, "A filed job keeps its ARN; untick Filed to clear it")
    if "order_received" in ticked and not (j.outcome or "").strip():
        raise HTTPException(422, "A job with the order received keeps its outcome; untick that step to clear it")
    _audit(db, request, user, j, "updated", f"{_label(j)} job updated", {"fields": sorted(k for k in body.model_fields_set
                                                                                           if k != "notes")})
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


@router.delete("/{jid}", status_code=204)
def delete_job(jid: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    j = _get(db, jid)
    if "filed" in (j.checklist or {}):
        raise HTTPException(422, "A filed job cannot be deleted; untick Filed first")
    _audit(db, request, user, j, "deleted", f"{_label(j)} job deleted")
    db.delete(j)
    db.commit()
    return Response(status_code=204)


@router.put("/{jid}/steps/{key}")
def set_step(jid: uuid.UUID, key: str, body: dict, request: Request, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    j = _get(db, jid)
    if key not in REG.SERVICES[j.kind]["steps"]:
        raise HTTPException(404, f"No step '{key}' for {REG.SERVICES[j.kind]['form']}")
    done = bool(body.get("done"))
    ticked = dict(j.checklist or {})
    if done and key not in ticked:
        if key == "filed":
            if body.get("arn"):
                j.arn = str(body["arn"]).strip()[:32]
            if body.get("filed_date"):
                try:
                    j.filed_date = date.fromisoformat(str(body["filed_date"]))
                except ValueError:
                    raise HTTPException(422, "filed_date must be YYYY-MM-DD") from None
        reason = _lock(j, ticked, key, user)
        if reason:
            raise HTTPException(422, reason)
        if key == "filed":
            if not j.arn:
                raise HTTPException(422, "ARN is required to tick Filed")
            j.filed_date = j.filed_date or datetime.now(timezone.utc).date()
        ticked[key] = {"by": user.username, "by_id": str(user.id), "at": _now_iso()}
    elif not done and key in ticked:
        if "filed" in ticked and key in ("draft_prepared", "reviewed"):
            raise HTTPException(422, "Untick Filed first")
        ticked.pop(key)
        if key == "draft_prepared":
            ticked.pop("reviewed", None)
    j.checklist = ticked
    j.status = _derive_status(set(ticked))
    _audit(db, request, user, j, "step_changed", f"{_label(j)}: {REG.STEP_LABELS[key]} {'done' if done else 'reopened'}",
           {"step": key, "done": done})
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


@router.put("/{jid}/documents/{key}")
def set_document(jid: uuid.UUID, key: str, body: DocIn, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    j = _get(db, jid)
    if key not in {d[0] for d in REG.SERVICES[j.kind]["documents"]}:
        raise HTTPException(404, f"No document '{key}' for {REG.SERVICES[j.kind]['form']}")
    docs = dict(j.documents or {})
    if body.received:
        prev = docs.get(key) or {}
        docs[key] = {**prev, "by": user.username, "at": _now_iso(), "note": (body.note or prev.get("note") or "")[:300]}
    else:
        if "documents_collected" in (j.checklist or {}):
            raise HTTPException(422, "Untick 'All documents collected' first")
        docs.pop(key, None)
    j.documents = docs
    _audit(db, request, user, j, "document_changed", f"{_label(j)}: document {'received' if body.received else 'removed'}",
           {"document": key, "received": body.received})
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


@router.post("/{jid}/documents/{key}/file", status_code=201)
def file_document(jid: uuid.UUID, key: str, request: Request, file: UploadFile = File(...), note: str = Form(""),
                  db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Store a copy of the document in PracVault for the taxpayer's party (contract 6); keep only its id."""
    j = _get(db, jid)
    docs_def = {d[0]: d for d in REG.SERVICES[j.kind]["documents"]}
    if key not in docs_def:
        raise HTTPException(404, f"No document '{key}' for {REG.SERVICES[j.kind]['form']}")
    tp = get_taxpayer_or_404(db, j.taxpayer_id)
    if not tp.party_id:
        raise HTTPException(409, "Link this GSTIN to its PracHub party first (Taxpayers screen), so PracVault knows the client")
    if not vault_client.configured():
        raise HTTPException(503, "PracVault is not set up for PracGST (VAULT_URL, VAULT_SERVICE_KEY); tick the document "
                                 "as received and keep the file in the client's folder")
    data = file.file.read(MAX_DOC_BYTES + 1)
    if not data:
        raise HTTPException(422, "Choose the file")
    if len(data) > MAX_DOC_BYTES:
        raise HTTPException(413, "The file is larger than 10 MB")
    fy_start = (j.event_date or date.today()).year - (1 if (j.event_date or date.today()).month < 4 else 0)
    fy = f"{fy_start}-{str(fy_start + 1)[2:]}"
    svc = REG.SERVICES[j.kind]
    try:
        doc = vault_client.file_document(
            party_id=tp.party_id, filename=(file.filename or "document")[:200], data=data,
            mime=file.content_type or "application/octet-stream", title=f"{svc['form']} {docs_def[key][1][:80]}",
            doc_type=f"GST {svc['form']} document", financial_year=fy, folder=f"{settings.vault_folder}/{fy}",
            client_visible=False, source_ref=f"pracgst job {j.id} {key}"[:120], note=note[:500],
            idempotency_key=f"pracgst:job:{j.id}:{key}:{hashlib.sha256(data).hexdigest()[:24]}")
    except vault_client.VaultUnavailable:
        raise HTTPException(503, "PracVault is not reachable; try again shortly") from None
    except vault_client.VaultRefused as x:
        if x.code == "no_client":
            raise HTTPException(409, "This party has no client file in PracVault yet; add the client in PracVault first") from None
        raise HTTPException(502, f"PracVault refused the document: {x.message}") from None
    docs = dict(j.documents or {})
    docs[key] = {**(docs.get(key) or {}), "by": user.username, "at": _now_iso(), "note": (note or "")[:300],
                 "vault_document_id": str(doc["vault_document_id"])}
    j.documents = docs
    _audit(db, request, user, j, "document_filed", f"{_label(j)}: document filed in PracVault",
           {"document": key, "vault_document_id": docs[key]["vault_document_id"], "bytes": len(data)})
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


def _tp_dict(tp) -> dict:
    return {"legal_name": tp.legal_name, "trade_name": tp.trade_name, "gstin": tp.gstin}


@router.post("/{jid}/draft")
def generate_draft(jid: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    j = _get(db, jid)
    if "filed" in (j.checklist or {}):
        raise HTTPException(422, "The job is filed; untick Filed before changing the draft")
    tp = get_taxpayer_or_404(db, j.taxpayer_id)
    n = j.notice
    notice = {"reference_no": n.reference_no, "issue_date": n.issue_date.isoformat() if n.issue_date else None,
              "order_date": n.order_date.isoformat() if n.order_date else None} if n else None
    docs = [label for key, label, _ in REG.SERVICES[j.kind]["documents"] if key in (j.documents or {})]
    _set_draft(j, REG.draft_text(j.kind, _tp_dict(tp), j.facts or {}, j.event_date, notice, docs or None))
    _audit(db, request, user, j, "draft_generated", f"{_label(j)}: draft generated")
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


def _set_draft(j: GstServiceJob, text: str) -> None:
    if text != (j.draft_text or ""):
        ticked = dict(j.checklist or {})
        if ticked.pop("reviewed", None) is not None:  # a changed draft must be approved again
            j.checklist = ticked
            j.status = _derive_status(set(ticked))
        j.draftdesk_draft_id = j.draftdesk_draft_no = j.draftdesk_url = j.draftdesk_status = None
    j.draft_text = text
    j.draft_at = datetime.now(timezone.utc)


@router.put("/{jid}/draft")
def save_draft(jid: uuid.UUID, body: DraftIn, request: Request, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    j = _get(db, jid)
    if "filed" in (j.checklist or {}):
        raise HTTPException(422, "The job is filed; untick Filed before changing the draft")
    _set_draft(j, body.text)
    _audit(db, request, user, j, "draft_saved", f"{_label(j)}: draft edited")
    db.commit()
    db.refresh(j)
    return _out(db, j, user)


@router.post("/{jid}/draftdesk")
def send_to_draftdesk(jid: uuid.UUID, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    j = _get(db, jid)
    if not (j.draft_text or "").strip():
        raise HTTPException(422, "Generate or write the draft first")
    tp = get_taxpayer_or_404(db, j.taxpayer_id)
    svc = REG.SERVICES[j.kind]
    try:
        ref = draftdesk_client.request_draft(
            record="job", record_id=j.id, title=f"{svc['form']} {svc['label']} - {tp.trade_name or tp.legal_name}",
            body=j.draft_text, party_id=tp.party_id, requested_by_name=user.username,
            values={"subject": f"{svc['form']} {svc['label']}", "form": svc["form"],
                    "reference_no": (j.notice.reference_no if j.notice else (j.facts or {}).get("order_ref", "")) or "",
                    "taxpayer_name": tp.legal_name, "gstin_last4": tp.gstin[-4:]})
    except draftdesk_client.DraftDeskUnavailable as e:
        raise HTTPException(503, str(e)) from None
    except draftdesk_client.DraftDeskRefused as e:
        raise HTTPException(422 if e.status < 500 else 502, draftdesk_client.refused_message(e)) from None
    j.draftdesk_draft_id, j.draftdesk_draft_no, j.draftdesk_url, j.draftdesk_status = ref.id, ref.draft_no, ref.url, ref.status
    _audit(db, request, user, j, "draft_sent", f"{_label(j)}: draft sent to PracDraftDesk ({ref.draft_no})",
           {"draftdesk_draft_id": ref.id, "created": ref.created})
    db.commit()
    db.refresh(j)
    out = _out(db, j, user)
    out["draftdesk_missing"] = list(ref.missing)
    return out
