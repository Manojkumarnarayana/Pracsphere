"""Sends queued e-mails (`email_messages`). Called only by the worker.

EMAIL_MODE=prachub hands each message to PracHub communications (gap1 P1-06): PracHub sends from mail@db2.in through
its provider adapter, checks consent and test mode, and keeps the delivery log and the client's correspondence timeline.
The portal holds no SMTP code; EMAIL_MODE=smtp is a deprecated alias of prachub. EMAIL_MODE=file writes each message as
an .eml file to EMAIL_FILE_DIR (development); EMAIL_MODE=off sends nothing (and nothing is queued). PracHub unreachable:
retry with backoff (1, 2, 4 ... 60 minutes), give up after 8 attempts. PracHub refusal (for example opted out, test mode,
template not approved): failed at once with PracHub's reason code. The error is kept on the row for the runbook.
PracHub templates are plain text, so the HTML alternative (D-27) is written only in file mode.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from email.message import EmailMessage as Mime
from email.utils import formatdate, make_msgid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import utcnow
from ..models import Branding, EmailMessage, PartyLink
from . import comms_client

log = logging.getLogger("prac.mailer")
MAX_ATTEMPTS = 8


RASTER = {"image/png": "png", "image/jpeg": "jpeg", "image/gif": "gif"}


def _mime(m: EmailMessage, reply_to: str, logo: bytes | None = None, logo_type: str = "") -> Mime:
    s = get_settings()
    msg = Mime()
    msg["From"] = s.email_from
    msg["To"] = m.to_addr
    msg["Subject"] = m.subject
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=(s.email_from.rsplit("@", 1)[-1].strip("> ") or "localhost"))
    msg["Auto-Submitted"] = "auto-generated"
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(m.body_text)
    if m.body_html:  # D-27: HTML alternative with no script and no remote content; the logo travels inside the message
        msg.add_alternative(m.body_html, subtype="html")
        if logo and logo_type in RASTER and "cid:logo" in m.body_html:
            msg.get_payload()[1].add_related(logo, maintype="image", subtype=RASTER[logo_type], cid="<logo>", filename="logo")
    return msg


def _send_prachub(db: Session, m: EmailMessage) -> None:
    """Raises comms_client.CommsUnavailable (retry) or CommsRefused (give up)."""
    links = db.scalars(select(PartyLink.party_id).where(PartyLink.client_user_id == m.client_user_id,
                                                        PartyLink.firm_tenant_id == m.firm_tenant_id,
                                                        PartyLink.status == "active")).all() if m.client_user_id else []
    comms_client.send(m.firm_tenant_id, {
        "channel": "email", "template_code": comms_client.TEMPLATE, "to": m.to_addr,
        "party_id": links[0] if len(set(links)) == 1 else None,  # one party: shows on its correspondence timeline
        "variables": {"subject": m.subject, "body": m.body_text},
        "source_record_type": f"portal_{m.kind}"[:40], "source_record_id": str(m.id),
        "idempotency_key": f"portal-email:{m.id}",
    })


def _send_file(m: EmailMessage, msg: Mime) -> None:
    d = Path(get_settings().email_file_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{m.created_at:%Y%m%dT%H%M%S}_{m.kind}_{m.id.hex[:8]}.eml").write_bytes(bytes(msg))


def send_pending(db: Session, limit: int = 50) -> dict:
    mode = get_settings().email_mode
    if mode == "off":
        return {"sent": 0, "failed": 0}
    now = utcnow()
    rows = db.scalars(select(EmailMessage).where(EmailMessage.status == "queued", EmailMessage.next_attempt_at <= now)
                      .order_by(EmailMessage.created_at).limit(limit)).all()
    sent = failed = 0
    for m in rows:
        try:
            if mode in ("prachub", "smtp"):  # smtp = deprecated alias (gap1 P1-06)
                _send_prachub(db, m)
            else:
                b = db.get(Branding, m.firm_tenant_id)
                _send_file(m, _mime(m, b.support_email if b else "", b.logo if b else None, b.logo_type if b else ""))
        except comms_client.CommsRefused as e:  # PracHub said no: retrying the same message will not help
            m.attempts += 1
            m.status, m.last_error = "failed", f"prachub refused: {e.code}"[:300]
            log.warning("e-mail %s not accepted by PracHub: %s", m.id, e.code)
            failed += 1
        except Exception as e:  # noqa: BLE001  (network, auth, refused recipient: retry, then give up)
            m.attempts += 1
            m.last_error = f"{type(e).__name__}: {e}"[:300]
            if m.attempts >= MAX_ATTEMPTS:
                m.status = "failed"
                log.error("e-mail %s to %s failed for good: %s", m.id, m.to_addr, m.last_error)
            else:
                m.next_attempt_at = now + timedelta(minutes=min(60, 2 ** (m.attempts - 1)))
            failed += 1
        else:
            m.status, m.sent_at, m.attempts, m.last_error = "sent", now, m.attempts + 1, ""
            sent += 1
        db.commit()
    return {"sent": sent, "failed": failed}
