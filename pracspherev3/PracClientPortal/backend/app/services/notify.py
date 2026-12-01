"""Inbox notifications and the e-mails that follow them (NTF-01..03, ANN-03).

Every notification goes through `add`, which writes the inbox row and, when the person chose "immediate" e-mail for
that category, queues one e-mail. "daily" categories go into the daily digest (`queue_digests`); "off" sends nothing.
High-priority announcements are e-mailed once to everyone in the audience who has not switched announcements off.
E-mails are only queued here; `mailer.send_pending` (the worker) sends them.
"""
from __future__ import annotations

import uuid
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import nh3
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import i18n
from ..config import get_settings
from ..database import utcnow
from ..models import Announcement, Branding, ClientUser, EmailMessage, Notification, NotificationPref, PartyLink
from . import email_html, firms
from .email_html import Mail
from .party_scope import settings_for
from .views import _in_audience

IST = ZoneInfo("Asia/Kolkata")
DEFAULT_MODE = "daily"


def mode_for(db: Session, user_id: uuid.UUID, category: str) -> str:
    p = db.get(NotificationPref, (user_id, category, "email"))
    return p.mode if p else DEFAULT_MODE


def firm_name(db: Session, firm: str) -> str:
    b = db.get(Branding, firm)
    return (b.display_name if b and b.display_name else "") or "Your firm"


def _portal(firm: str, path: str = "/") -> str:
    return firms.base_url(firm) + path  # the firm's own portal address (D-26)


RASTER_LOGOS = {"image/png", "image/jpeg", "image/gif"}


def compose(db: Session, firm: str, user: ClientUser, lang: str, label: str, mail: Mail) -> tuple[str, str]:
    """(plain text, HTML) for one e-mail: greeting, content, a link to the portal, sign-off and the settings footer."""
    text = [i18n.email("greeting", lang, name=user.display_name or user.email)] + [x for x in mail.paragraphs if x]
    if mail.rich_text:
        text.append(mail.rich_text)
    if mail.items:
        text.append("\n".join("- " + x for x in mail.items))
    if mail.url:
        text.append(i18n.email("open", lang, url=mail.url))
    profile = _portal(firm, "/profile")
    text += [i18n.email("sign_off", lang, firm=label), "--\n" + i18n.email("footer", lang, url=profile)]
    if not get_settings().email_html:
        return "\n\n".join(text), ""
    b = db.get(Branding, firm)
    html_body = email_html.render(lang=lang, mail=mail, greeting=i18n.email("greeting", lang, name=user.display_name or user.email),
                                  sign_off=i18n.email("sign_off", lang, firm=label), button=i18n.email("button", lang),
                                  footer=i18n.email("footer_html", lang), footer_link=i18n.email("footer_link", lang), footer_url=profile,
                                  firm_label=label, primary=b.primary_color if b else None,
                                  has_logo=bool(b and b.logo and b.logo_type in RASTER_LOGOS))
    return "\n\n".join(text), html_body


def add(db: Session, firm: str, user_id: uuid.UUID, *, party_id: str, category: str, kind: str, params: dict | None = None,
        link_path: str = "/", source_event_id: str = "", email: bool = True) -> Notification | None:
    """Create one inbox notification (skipped when this person already has one for the same source event)."""
    sid = (source_event_id or f"n-{uuid.uuid4().hex}")[:64]
    if db.scalar(select(Notification.id).where(Notification.client_user_id == user_id, Notification.source_event_id == sid)) is not None:
        return None
    params = {k: str(v)[:150] for k, v in (params or {}).items()}
    n = Notification(client_user_id=user_id, party_id=party_id, category=category, kind=kind, params=params,
                     title=i18n.title(kind, params, "en", fallback=kind)[:300], link_path=link_path, source_event_id=sid)
    db.add(n)
    db.flush()
    if email and get_settings().email_mode != "off" and mode_for(db, user_id, category) == "immediate":
        queue_immediate(db, firm, n)
    return n


# ---------------- composing ----------------
def queue(db: Session, firm: str, user: ClientUser, *, kind: str, subject: str, body: str, dedupe_key: str,
          body_html: str = "") -> EmailMessage | None:
    if not user.email or get_settings().email_mode == "off":
        return None
    if db.scalar(select(EmailMessage.id).where(EmailMessage.dedupe_key == dedupe_key)) is not None:
        return None
    m = EmailMessage(firm_tenant_id=firm, client_user_id=user.id, to_addr=user.email, subject=subject[:300], body_text=body, body_html=body_html,
                     kind=kind, dedupe_key=dedupe_key[:160])
    db.add(m)
    return m


def queue_immediate(db: Session, firm: str, n: Notification) -> None:
    user = db.get(ClientUser, n.client_user_id)
    if user is None:
        return
    lang, label = i18n.lang_of(user.prefs), firm_name(db, firm)
    minimal = settings_for(db, firm).minimal_email
    if minimal:  # NTF-03 / SEC-DAT-03: no titles, labels, amounts or contents; only the kind of update and a link
        subject = i18n.email("subject_update", lang, firm=label)
        text = i18n.email("update_minimal", lang, category=i18n.category(n.category, lang))
    else:
        t = i18n.title(n.kind, n.params, lang, fallback=n.title)
        subject, text = i18n.email("subject_item", lang, firm=label, title=t), t
    body, body_html = compose(db, firm, user, lang, label, Mail(paragraphs=[text], url=_portal(firm, n.link_path or "/")))
    if queue(db, firm, user, kind="immediate", subject=subject, body=body, body_html=body_html, dedupe_key=f"n:{n.id}"):
        n.emailed_at = utcnow()


def _digest_cutoff(now: datetime) -> datetime | None:
    """Today's digest time in UTC, or None when it is not yet time today."""
    local = now.astimezone(IST)
    at = datetime.combine(local.date(), time(hour=max(0, min(23, get_settings().digest_hour))), tzinfo=IST)
    return at.astimezone(timezone.utc) if local >= at else None


def queue_digests(db: Session, firm: str, now: datetime | None = None) -> int:
    """NTF-02 daily digest: once a day after DIGEST_HOUR (India time), one e-mail per person listing unread notifications
    in their "daily" categories that were not e-mailed yet."""
    if get_settings().email_mode == "off":
        return 0
    now = now or utcnow()
    cutoff = _digest_cutoff(now)
    if cutoff is None:
        return 0
    label, minimal = firm_name(db, firm), settings_for(db, firm).minimal_email
    linked = select(PartyLink.client_user_id).where(PartyLink.firm_tenant_id == firm, PartyLink.status.in_(["active", "invited"]))
    users = db.scalars(select(ClientUser).where(ClientUser.id.in_(linked))).all()
    sent = 0
    for u in users:
        if u.last_digest_at is not None and u.last_digest_at >= cutoff:
            continue
        rows = [n for n in db.scalars(select(Notification).where(Notification.client_user_id == u.id, Notification.emailed_at.is_(None),
                                                                 Notification.read_at.is_(None), Notification.created_at <= now)
                                      .order_by(Notification.created_at)).all()
                if mode_for(db, u.id, n.category) == "daily"]
        u.last_digest_at = now
        if not rows:
            continue
        lang = i18n.lang_of(u.prefs)
        if minimal:
            counts: dict[str, int] = {}
            for n in rows:
                counts[n.category] = counts.get(n.category, 0) + 1
            lines = [i18n.email("digest_minimal_line", lang, category=i18n.category(c, lang), n=k) for c, k in counts.items()]
        else:
            lines = [i18n.title(n.kind, n.params, lang, fallback=n.title) for n in rows]
        body, body_html = compose(db, firm, u, lang, label, Mail(paragraphs=[i18n.email("digest_intro", lang)], items=lines,
                                                                url=_portal(firm, "/notifications")))
        local_day = cutoff.astimezone(IST).date().isoformat()
        if queue(db, firm, u, kind="digest", subject=i18n.email("digest_subject", lang, firm=label, n=len(rows)),
                 body=body, body_html=body_html, dedupe_key=f"digest:{u.id}:{local_day}"):
            for n in rows:
                n.emailed_at = now
            sent += 1
    db.commit()
    return sent


# ---------------- announcements ----------------
def audience_users(db: Session, a: Announcement) -> list[uuid.UUID]:
    seen: list[uuid.UUID] = []
    for lk in db.scalars(select(PartyLink).where(PartyLink.firm_tenant_id == a.firm_tenant_id,
                                                 PartyLink.status.in_(["active", "invited"]))).all():
        if lk.client_user_id not in seen and _in_audience(a, [(lk.party_id, lk.party_snapshot.get("entity_type", ""))]):
            seen.append(lk.client_user_id)
    return seen


def announce(db: Session, a: Announcement, now: datetime | None = None) -> int:
    """Inbox notification for everyone in the audience once the announcement is published (D-18: invited links too).
    High-priority ones are e-mailed by `email_announcement` instead of following the per-category mode."""
    now = now or utcnow()
    if a.notified_at is not None or (a.publish_from and a.publish_from > now):
        return 0
    if a.deleted_at is not None or (a.publish_until and a.publish_until < now):
        a.notified_at = now  # never shown, nothing to send
        return 0
    n = 0
    for uid in audience_users(db, a):
        if add(db, a.firm_tenant_id, uid, party_id="", category="announcement", kind="announcement", params={"label": a.title},
               link_path="/", source_event_id=f"ann-{a.id}", email=a.priority != "high"):
            n += 1
    a.notified_at = now
    if a.priority == "high":
        email_announcement(db, a, now)
    return n


def email_announcement(db: Session, a: Announcement, now: datetime | None = None) -> int:
    """ANN-03: one e-mail per person for a high-priority announcement, unless they switched announcements off."""
    if a.email_sent_at is not None or get_settings().email_mode == "off":
        return 0
    now = now or utcnow()
    label, minimal = firm_name(db, a.firm_tenant_id), settings_for(db, a.firm_tenant_id).minimal_email
    n = 0
    for uid in audience_users(db, a):
        u = db.get(ClientUser, uid)
        if u is None or mode_for(db, uid, "announcement") == "off":
            continue
        lang = i18n.lang_of(u.prefs)
        if minimal:  # nothing of the announcement itself leaves the portal
            subject = i18n.email("ann_subject_minimal", lang, firm=label)
            mail = Mail(paragraphs=[i18n.email("ann_minimal", lang)], url=_portal(a.firm_tenant_id, "/"))
        else:
            plain = nh3.clean(a.body_html.replace("</p>", "</p>\n").replace("<br>", "\n"), tags=set()).strip()
            subject = i18n.email("subject_item", lang, firm=label, title=a.title)
            mail = Mail(paragraphs=[a.title], rich_text=plain, rich_html=a.body_html, url=_portal(a.firm_tenant_id, "/"))
        body, body_html = compose(db, a.firm_tenant_id, u, lang, label, mail)
        if queue(db, a.firm_tenant_id, u, kind="announcement", subject=subject, body=body, body_html=body_html,
                 dedupe_key=f"ann:{a.id}:{uid}"):
            n += 1
        for row in db.scalars(select(Notification).where(Notification.client_user_id == uid,
                                                         Notification.source_event_id == f"ann-{a.id}")).all():
            row.emailed_at = now  # not again in the digest
    a.email_sent_at = now
    return n


def announce_due(db: Session, firm: str, now: datetime | None = None) -> int:
    """Worker: announcements whose publish time has come since they were saved."""
    now = now or utcnow()
    rows = db.scalars(select(Announcement).where(Announcement.firm_tenant_id == firm, Announcement.notified_at.is_(None),
                                                 Announcement.deleted_at.is_(None))).all()
    n = sum(announce(db, a, now) for a in rows if not a.publish_from or a.publish_from <= now)
    db.commit()
    return n
