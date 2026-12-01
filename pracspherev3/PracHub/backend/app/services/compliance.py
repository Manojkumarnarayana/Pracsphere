"""Compliance engine rules and storage (gap1 P1-07). Routers stay thin; callers commit.

Rules and extensions are platform-wide statute (decision D-P107-1): only platform admins create versions, publish,
apply or withdraw extensions and record a professional's verification. Party facts, calendars and obligation links are
per tenant. Every output carries `verified` and a warning while the rule or extension behind a date is unverified.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit
from ..actors import Actor
from ..audit import SystemActor
from ..database import utcnow
from ..models import ComplianceExtension, ComplianceObligationLink, CompliancePartyProfile, ComplianceRule, Party
from . import compliance_rules as CR
from . import parties as P

err = P.err
SEED_FILE = Path(__file__).resolve().parents[1] / "compliance_seed.json"
# further seed files added by later batches (e.g. compliance_seed_p303_trade.json, gap1 P3-03), loaded after the first
SEED_FILES = [SEED_FILE, *sorted(SEED_FILE.parent.glob("compliance_seed_*.json"))]
UNVERIFIED_WARNING = ("Due date from a rule not yet verified by a professional. Check the cited source before relying on it.")
RULE_FIELDS = ("title", "act", "form", "authority", "owning_app", "frequency", "due_rule", "applicability", "citation",
               "source_url", "effective_from", "effective_to")
FACT_KEYS = {  # facts the party master does not hold; shown on the calendar's facts form
    "gst_scheme": "GST scheme (regular / composition)", "gst_filing": "GST return filing (monthly / quarterly)",
    "aggregate_turnover": "Aggregate turnover, Rs", "gst_tds_deductor": "GST TDS deductor (GSTR-7)",
    "ecommerce_operator": "E-commerce operator collecting TCS (GSTR-8)", "tds_salary": "Deducts TDS on salary",
    "advance_tax": "Advance tax payable", "tax_audit": "Tax audit applies", "business_income": "Business or profession income",
    "small_company": "Small company", "auditor_appointed_this_year": "Auditor appointed at this year's AGM",
    "has_deposits_or_exempt_loans": "Has deposits or loans to report (DPT-3)",
    "msme_dues_over_45_days": "Owes micro/small suppliers beyond 45 days (MSME-1)",
    "fema_foreign_investment": "Has foreign investment or liabilities (FLA)",
    "fema_overseas_investment": "Has overseas direct investment (APR)", "agm_date": "AGM date per financial year",
    "foreign_trade": "Imports or exports goods (IEC holder; PracTrade rules)",
    "labour_epf": "EPF applies (PracLabour)", "labour_esic": "ESI applies (PracLabour)",
    "labour_clra_contractor": "Licensed CLRA contractor (Form XXIV)", "labour_clra_principal": "CLRA principal employer (Form XXV)",
    "labour_bonus": "Payment of Bonus Act applies", "labour_gratuity": "Gratuity payable to a leaver (event)",
    "sebi_listed_equity": "Equity listed (PracSEBI rules)", "sebi_main_board": "Listed on the main board (not SME)",
    "sebi_cg_applicable": "LODR corporate governance applies (not exempt under Reg 15(2))", "sebi_issue_proceeds": "Issue proceeds being used (LODR Reg 32)",
    "sebi_sast_promoter": "Promoters report under SAST", "sebi_ia_ra": "SEBI investment adviser or research analyst",
}


# ---------------- helpers ----------------
def _d(v: date | None) -> str | None:
    return v.isoformat() if v else None


def _ts(v):  # noqa: ANN001, ANN202
    return v.isoformat().replace("+00:00", "Z") if v is not None else None


def _actor_audit(actor: Actor):  # noqa: ANN202
    return actor.user if actor.user is not None else SystemActor(actor.name, "service")


def require_platform_admin(actor: Actor) -> None:
    if actor.kind != "staff" or not getattr(actor.user, "_platform_admin", False):
        raise err(403, "platform_admin_required", "Statutory rules and extensions are changed by a platform administrator only")


def record(db: Session, actor: Actor, action: str, entity_type: str, entity_id: str, label: str, summary: str, *,
           party_id: str | None = None, metadata: dict | None = None, tenant_id: str | None = None) -> None:
    audit.record(db, actor=_actor_audit(actor), action=action, entity_type=entity_type, entity_id=entity_id, label=label,
                 party_id=party_id, summary=summary, metadata=metadata or {}, tenant_id=tenant_id or actor.tenant_id)


def rule_dict(r: ComplianceRule) -> dict:
    return {"id": str(r.id), "code": r.code, "version": r.version, "title": r.title, "act": r.act, "form": r.form,
            "authority": r.authority, "owning_app": r.owning_app, "frequency": r.frequency, "due_rule": r.due_rule,
            "due_text": CR.describe(r.due_rule), "applicability": r.applicability, "citation": r.citation,
            "source_url": r.source_url, "effective_from": _d(r.effective_from), "effective_to": _d(r.effective_to),
            "state": r.state, "verification": r.verification, "verified": r.verification == "verified",
            "verified_by": r.verified_by, "verified_on": _d(r.verified_on), "verification_note": r.verification_note,
            "verification_recorded_by": r.verification_recorded_by, "change_note": r.change_note,
            "created_by": r.created_by, "created_at": _ts(r.created_at), "published_by": r.published_by,
            "published_at": _ts(r.published_at)}


def extension_dict(x: ComplianceExtension) -> dict:
    return {"id": str(x.id), "reference": x.reference, "authority": x.authority, "title": x.title,
            "rule_codes": list(x.rule_codes or []), "periods": list(x.periods or []), "new_due_date": _d(x.new_due_date),
            "states": list(x.states or []), "citation": x.citation, "source_url": x.source_url, "state": x.state,
            "verification": x.verification, "verified": x.verification == "verified", "verified_by": x.verified_by,
            "verified_on": _d(x.verified_on), "verification_note": x.verification_note,
            "verification_recorded_by": x.verification_recorded_by, "created_by": x.created_by,
            "created_at": _ts(x.created_at), "applied_by": x.applied_by, "applied_at": _ts(x.applied_at),
            "withdrawn_by": x.withdrawn_by, "withdrawn_at": _ts(x.withdrawn_at)}


def link_dict(link: ComplianceObligationLink) -> dict:
    return {"id": str(link.id), "party_id": str(link.party_id), "rule_code": link.rule_code, "period": link.period,
            "app_key": link.app_key, "record_type": link.record_type, "record_id": link.record_id, "label": link.label,
            "url": link.url, "due_date": _d(link.due_date), "note": link.note, "registered_by": link.registered_by,
            "created_at": _ts(link.created_at), "updated_at": _ts(link.updated_at)}


# ---------------- seed ----------------
def seed(db: Session, actor_label: str = "seed (gap1 P1-07)") -> int:
    """Insert seeded rule versions that are not there yet (by code and version). Seeded rules are published but
    unverified. Returns the number added. Never changes an existing version."""
    rules_all = [r for f in SEED_FILES for r in json.loads(f.read_text(encoding="utf-8"))["rules"]]
    have = {(c, v) for c, v in db.execute(select(ComplianceRule.code, ComplianceRule.version)).all()}
    added = 0
    for r in rules_all:
        if (r["code"], r["version"]) in have:
            continue
        db.add(ComplianceRule(code=r["code"], version=r["version"], title=r["title"], act=r["act"], form=r.get("form", ""),
                              authority=r.get("authority", ""), owning_app=r.get("owning_app", ""), frequency=r["frequency"],
                              due_rule=r["due_rule"], applicability=r.get("applicability", {}), citation=r["citation"],
                              source_url=r.get("source_url", ""), effective_from=date.fromisoformat(r["effective_from"]),
                              effective_to=date.fromisoformat(r["effective_to"]) if r.get("effective_to") else None,
                              state="published", verification="unverified", change_note=r.get("change_note", ""),
                              created_by=actor_label, published_by=actor_label, published_at=utcnow()))
        added += 1
    db.flush()
    return added


# ---------------- evaluation context ----------------
@dataclass
class Engine:
    """Published rule versions and applied extensions, loaded once per request. `swap_version` and `extra_extension` /
    `drop_extension` let impact analysis compare a draft version or an extension with the current state."""
    versions: dict[str, list[ComplianceRule]] = field(default_factory=dict)
    extensions: list[ComplianceExtension] = field(default_factory=list)

    @classmethod
    def load(cls, db: Session, codes: list[str] | None = None) -> "Engine":
        stmt = select(ComplianceRule).where(ComplianceRule.state == "published")
        if codes:
            stmt = stmt.where(ComplianceRule.code.in_(codes))
        e = cls()
        for r in db.scalars(stmt.order_by(ComplianceRule.code, ComplianceRule.version)).all():
            e.versions.setdefault(r.code, []).append(r)
        e.extensions = list(db.scalars(select(ComplianceExtension).where(ComplianceExtension.state == "applied")).all())
        return e

    def with_version(self, draft: ComplianceRule) -> "Engine":
        """The engine as it would be after `draft` is published (earlier open-ended version closed the day before)."""
        from datetime import timedelta

        out = Engine(versions={k: list(v) for k, v in self.versions.items()}, extensions=list(self.extensions))
        vs = []
        for v in out.versions.get(draft.code, []):
            if v.effective_to is None and v.effective_from < draft.effective_from:
                v = _Shadow(v, effective_to=draft.effective_from - timedelta(days=1))
            vs.append(v)
        vs.append(_Shadow(draft, state="published"))
        out.versions[draft.code] = vs
        return out

    def with_extension(self, x: ComplianceExtension, present: bool) -> "Engine":
        others = [e for e in self.extensions if e.id != x.id]
        return Engine(versions=self.versions, extensions=others + ([_Shadow(x, state="applied", applied_at=x.applied_at or utcnow())]
                                                                   if present else []))

    def rule_on(self, code: str, period_end: date) -> ComplianceRule | None:
        return CR.version_for(self.versions.get(code, []), period_end)

    def due(self, code: str, period: str, *, state: str | None = None, context: dict | None = None) -> dict | None:
        """Date of one obligation: rule version in force on the period's last day, its formula, then the last applied
        extension for that rule, period and GST state. None when there is no published version for that period."""
        vs = self.versions.get(code)
        if not vs:
            return None
        freq = vs[-1].frequency
        _, end = CR.period_bounds(period, freq)
        rule = self.rule_on(code, end)
        if rule is None:
            return None
        base = CR.compute_due(rule.due_rule, period, rule.frequency, context or {})
        ext = CR.matching_extension(self.extensions, code, period, state)
        due = ext.new_due_date if ext is not None and base["due_date"] is not None else base["due_date"]
        verified = rule.verification == "verified" and (ext is None or ext.verification == "verified")
        return {"rule_code": code, "rule_version": rule.version, "title": rule.title, "form": rule.form, "act": rule.act,
                "frequency": rule.frequency, "period": period, "statutory_due_date": _d(base["due_date"]),
                "due_date": _d(due), "basis": base["basis"], "estimated": base["estimated"], "needs": base["needs"],
                "extension": None if ext is None else {"id": str(ext.id), "reference": ext.reference,
                                                       "new_due_date": _d(ext.new_due_date),
                                                       "verified": ext.verification == "verified"},
                "citation": rule.citation, "verified": verified, "warning": "" if verified else UNVERIFIED_WARNING}


class _Shadow:
    """A read-only stand-in for a row with some attributes replaced (never added to the session)."""

    def __init__(self, row: Any, **over: Any) -> None:
        self._row, self._over = row, over

    def __getattr__(self, k: str) -> Any:
        return self._over[k] if k in self._over else getattr(self._row, k)


# ---------------- party facts ----------------
def party_facts(db: Session, party: Party) -> tuple[dict, dict]:
    """(facts used for applicability, stored profile facts). Party master gives entity type, sub type, active
    identifier types and the GST state (from the first active GSTIN); TAN implies a TDS deductor."""
    prof = db.get(CompliancePartyProfile, party.id)
    stored = dict(prof.facts) if prof else {}
    regs = sorted({i.id_type for i in party.identifiers if i.status == "active"})
    gst_state = None
    for i in party.identifiers:
        if i.id_type == "GSTIN" and i.status == "active":
            gst_state = i.state_code or i.value[:2]
            break
    facts = {"entity_type": party.entity_type, "sub_type": party.sub_type, "registrations": regs, "gst_state": gst_state}
    if "TAN" in regs:
        facts["tds_deductor"] = True
    facts.update({k: v for k, v in stored.items() if v is not None and v != ""})
    return facts, stored


def put_profile(db: Session, actor: Actor, party: Party, facts: dict) -> CompliancePartyProfile:
    unknown = set(facts) - set(FACT_KEYS)
    if unknown:
        raise err(422, "unknown_fact", f"Unknown fact(s): {', '.join(sorted(unknown))}", allowed=sorted(FACT_KEYS))
    prof = db.get(CompliancePartyProfile, party.id)
    if prof is None:
        prof = CompliancePartyProfile(party_id=party.id, tenant_id=party.tenant_id, facts={})
        db.add(prof)
    old = dict(prof.facts or {})
    new = {**old, **facts}
    new = {k: v for k, v in new.items() if v is not None and v != ""}
    prof.facts, prof.updated_by = new, actor.label
    changed = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    record(db, actor, "compliance.profile_updated", "party", str(party.id), party.display_name,
           f"Compliance facts updated: {', '.join(changed) or 'no change'}", party_id=str(party.id), metadata={"changed": changed})
    return prof


# ---------------- calendar ----------------
def calendar(db: Session, party: Party, fy: str, engine: Engine | None = None) -> dict:
    if not CR.fy_valid(fy):
        raise err(422, "invalid_fy", "Financial year is written 2026-27")
    engine = engine or Engine.load(db)
    facts, stored = party_facts(db, party)
    links = db.scalars(select(ComplianceObligationLink).where(ComplianceObligationLink.tenant_id == party.tenant_id,
                                                              ComplianceObligationLink.party_id == party.id)).all()
    by_ob: dict[tuple[str, str], list[dict]] = {}
    for link in links:
        by_ob.setdefault((link.rule_code, link.period), []).append(link_dict(link))
    items, not_applicable, needs_input = [], [], []
    for code, vs in sorted(engine.versions.items()):
        freq = vs[-1].frequency
        _, fy_end = CR.period_bounds(fy, "annual")
        rule = engine.rule_on(code, fy_end) or vs[-1]
        verdict, reasons, missing = CR.evaluate(rule.applicability or {}, facts)
        head = {"rule_code": code, "title": rule.title, "form": rule.form, "act": rule.act,
                "verified": rule.verification == "verified"}
        if verdict is False:
            not_applicable.append({**head, "reasons": reasons})
            continue
        if verdict is None:
            needs_input.append({**head, "missing": missing})
            continue
        for period in CR.periods_for_fy(fy, freq):
            d = engine.due(code, period, state=facts.get("gst_state"), context=facts)
            if d is None:
                continue
            items.append({**d, "links": by_ob.get((code, period), [])})
    items.sort(key=lambda i: (i["due_date"] or "9999", i["rule_code"]))
    unverified = sum(1 for i in items if not i["verified"])
    return {"party": {"id": str(party.id), "display_name": party.display_name, "entity_type": party.entity_type,
                      "sub_type": party.sub_type}, "fy": fy, "facts": facts, "stored_facts": stored,
            "fact_labels": FACT_KEYS, "items": items, "not_applicable": not_applicable, "needs_input": needs_input,
            "unverified": unverified, "warning": UNVERIFIED_WARNING if unverified else ""}


def due_dates(db: Session, fy: str, codes: list[str], state: str | None) -> dict:
    """Consumer feed: every period of `fy` for each rule code (applicability is the caller's business)."""
    if not CR.fy_valid(fy):
        raise err(422, "invalid_fy", "Financial year is written 2026-27")
    engine = Engine.load(db, codes or None)
    out = []
    for code in codes or sorted(engine.versions):
        vs = engine.versions.get(code)
        if not vs:
            continue
        for period in CR.periods_for_fy(fy, vs[-1].frequency):
            d = engine.due(code, period, state=state)
            if d is not None:
                out.append(d)
    missing = [c for c in codes if c not in engine.versions]
    return {"fy": fy, "state": state, "items": out, "unknown_rule_codes": missing,
            "generated_at": _ts(utcnow())}


def resolve(db: Session, code: str, period: str, state: str | None, event_date: date | None, event: str | None) -> dict:
    engine = Engine.load(db, [code])
    vs = engine.versions.get(code)
    if not vs:
        raise err(404, "unknown_rule", f"No published rule {code}")
    ctx = {}
    if event_date:
        ctx[event or (vs[-1].due_rule or {}).get("event", "event_date")] = event_date
    try:
        d = engine.due(code, period, state=state, context=ctx)
    except CR.PeriodError as e:
        raise err(422, "invalid_period", str(e)) from None
    if d is None:
        raise err(404, "no_version", f"No version of {code} is in force for {period}")
    return d


# ---------------- rule versions ----------------
def get_versions(db: Session, code: str) -> list[ComplianceRule]:
    vs = list(db.scalars(select(ComplianceRule).where(ComplianceRule.code == code).order_by(ComplianceRule.version)).all())
    if not vs:
        raise err(404, "not_found", f"No rule {code}")
    return vs


def get_version(db: Session, code: str, version: int) -> ComplianceRule:
    r = db.scalar(select(ComplianceRule).where(ComplianceRule.code == code, ComplianceRule.version == version))
    if r is None:
        raise err(404, "not_found", f"No version {version} of {code}")
    return r


def _check_rule(data: dict) -> None:
    if data["frequency"] not in ("monthly", "quarterly", "half_yearly", "annual", "event"):
        raise err(422, "invalid_frequency", "Frequency is monthly, quarterly, half_yearly, annual or event")
    try:
        CR.validate_due_rule(data["due_rule"], data["frequency"])
        CR.validate_applicability(data.get("applicability") or {})
    except (ValueError, KeyError, TypeError) as e:
        raise err(422, "invalid_rule", f"Rule cannot be evaluated: {e}") from None
    if data.get("effective_to") and data["effective_to"] < data["effective_from"]:
        raise err(422, "invalid_dates", "Effective to is before effective from")
    if not (data.get("citation") or "").strip():
        raise err(422, "citation_required", "Cite the Act, rule or notification and its date")


def create_version(db: Session, actor: Actor, code: str, data: dict) -> ComplianceRule:
    """New draft version of a rule (or the first version of a new rule). Copies unspecified fields from the latest."""
    require_platform_admin(actor)
    code = code.strip().upper()
    latest = db.scalar(select(ComplianceRule).where(ComplianceRule.code == code).order_by(ComplianceRule.version.desc()))
    if latest is not None and latest.state == "draft":
        raise err(409, "draft_exists", f"Version {latest.version} of {code} is still a draft; publish or discard it first")
    base = {k: getattr(latest, k) for k in RULE_FIELDS} if latest is not None else {}
    merged = {**base, **{k: v for k, v in data.items() if v is not None and k in RULE_FIELDS}}
    missing = [k for k in ("title", "act", "frequency", "due_rule", "citation", "effective_from") if not merged.get(k)]
    if missing:
        raise err(422, "invalid_rule", f"Missing: {', '.join(missing)}")
    _check_rule(merged)
    r = ComplianceRule(code=code, version=(latest.version + 1) if latest else 1, state="draft", verification="unverified",
                       change_note=data.get("change_note") or "", created_by=actor.label,
                       **{k: merged.get(k) if merged.get(k) is not None else ("" if k in ("form", "authority", "owning_app", "source_url") else None)
                          for k in RULE_FIELDS})
    if r.applicability is None:
        r.applicability = {}
    db.add(r)
    db.flush()
    record(db, actor, "compliance.rule_drafted", "compliance_rule", str(r.id), f"{code} v{r.version}",
           f"Drafted version {r.version} of {code}: {r.change_note or r.title}")
    return r


def discard_draft(db: Session, actor: Actor, r: ComplianceRule) -> None:
    require_platform_admin(actor)
    if r.state != "draft":
        raise err(409, "not_draft", "Only a draft version can be discarded; published versions are kept for history")
    record(db, actor, "compliance.rule_discarded", "compliance_rule", str(r.id), f"{r.code} v{r.version}",
           f"Discarded draft version {r.version} of {r.code}")
    db.delete(r)


def diff(a: ComplianceRule, b: ComplianceRule) -> list[dict]:
    out = []
    for k in RULE_FIELDS + ("change_note", "state", "verification"):
        va, vb = getattr(a, k), getattr(b, k)
        if va != vb:
            out.append({"field": k, "a": va.isoformat() if isinstance(va, date) else va,
                        "b": vb.isoformat() if isinstance(vb, date) else vb})
    return out


def publish(db: Session, actor: Actor, r: ComplianceRule) -> dict:
    """Publish a draft: the earlier open-ended version is closed the day before; obligation links whose date changes
    are re-dated with a note and their apps told (one `compliance.due_date_changed` event each)."""
    require_platform_admin(actor)
    if r.state != "draft":
        raise err(409, "not_draft", "This version is already published")
    for v in db.scalars(select(ComplianceRule).where(ComplianceRule.code == r.code, ComplianceRule.state == "published")).all():
        end = v.effective_to or date.max
        if v.effective_from >= r.effective_from:
            raise err(409, "overlap", f"Version {v.version} starts on or after this one; set a later effective date")
        if end >= r.effective_from and v.effective_to is not None:
            raise err(409, "overlap", f"Version {v.version} is in force until {v.effective_to}; this one starts earlier")
    before = Engine.load(db)
    after = before.with_version(r)
    reason = f"Rule {r.code} version {r.version} published" + (f": {r.change_note}" if r.change_note else "")
    # re-date first: `before` holds the live rows, which are changed just below
    changed = _redate(db, actor, [r.code], before, after, reason=reason, reference=f"{r.code} v{r.version}")
    from datetime import timedelta

    for v in db.scalars(select(ComplianceRule).where(ComplianceRule.code == r.code, ComplianceRule.state == "published",
                                                     ComplianceRule.effective_to.is_(None))).all():
        v.effective_to = r.effective_from - timedelta(days=1)
    r.state, r.published_by, r.published_at = "published", actor.label, utcnow()
    record(db, actor, "compliance.rule_published", "compliance_rule", str(r.id), f"{r.code} v{r.version}",
           f"Published version {r.version} of {r.code}; {len(changed)} linked record(s) re-dated",
           metadata={"redated": len(changed)})
    return {"rule": rule_dict(r), "redated": changed}


def record_verification(db: Session, actor: Actor, row: ComplianceRule | ComplianceExtension, data: dict, label: str) -> None:
    """A platform admin records that a named professional checked the row against the official source (or revokes it).
    The software never marks a rule verified on its own."""
    require_platform_admin(actor)
    if data.get("revoke"):
        row.verification, row.verification_note = "unverified", f"Revoked: {data.get('note') or ''}".strip()
        row.verified_by, row.verified_on = "", None
        row.verification_recorded_by = actor.label
        record(db, actor, "compliance.verification_revoked", type(row).__tablename__[:-1], str(row.id), label,
               f"Verification of {label} revoked")
        return
    if not (data.get("verified_by") or "").strip() or not data.get("verified_on"):
        raise err(422, "verifier_required", "Give the name of the professional who checked it and the date")
    if not (data.get("source_checked") or "").strip():
        raise err(422, "source_required", "Say which official source was checked")
    row.verification, row.verified_by, row.verified_on = "verified", data["verified_by"].strip(), data["verified_on"]
    row.verification_note = f"Source checked: {data['source_checked'].strip()}" + (f". {data['note'].strip()}" if data.get("note") else "")
    row.verification_recorded_by = actor.label
    record(db, actor, "compliance.verified", type(row).__tablename__[:-1], str(row.id), label,
           f"{label} verified by {row.verified_by} on {row.verified_on}")


# ---------------- extensions ----------------
def get_extension(db: Session, xid: str) -> ComplianceExtension:
    try:
        u = uuid.UUID(str(xid))
    except ValueError:
        raise err(404, "not_found", "Extension not found") from None
    x = db.get(ComplianceExtension, u)
    if x is None:
        raise err(404, "not_found", "Extension not found")
    return x


def create_extension(db: Session, actor: Actor, data: dict) -> ComplianceExtension:
    require_platform_admin(actor)
    codes = [c.strip().upper() for c in data["rule_codes"]]
    engine = Engine.load(db, codes)
    for c in codes:
        vs = engine.versions.get(c)
        if not vs:
            raise err(422, "unknown_rule", f"No published rule {c}")
        for p in data["periods"]:
            try:
                CR.period_bounds(p, vs[-1].frequency)
            except CR.PeriodError as e:
                raise err(422, "invalid_period", f"{c}: {e}") from None
    if not (data.get("reference") or "").strip():
        raise err(422, "reference_required", "Give the circular or notification number and date")
    x = ComplianceExtension(reference=data["reference"].strip(), authority=data.get("authority") or "", title=data["title"].strip(),
                            rule_codes=codes, periods=list(dict.fromkeys(data["periods"])), new_due_date=data["new_due_date"],
                            states=sorted(set(data.get("states") or [])), citation=data.get("citation") or "",
                            source_url=data.get("source_url") or "", state="draft", verification="unverified",
                            created_by=actor.label)
    db.add(x)
    db.flush()
    record(db, actor, "compliance.extension_drafted", "compliance_extension", str(x.id), x.reference,
           f"Drafted extension {x.reference}: {', '.join(codes)} {', '.join(x.periods)} to {x.new_due_date}")
    return x


def impact_extension(db: Session, tenant_id: str, x: ComplianceExtension, present: bool) -> dict:
    """What changes in this firm if the extension is applied (present=True) or withdrawn (present=False)."""
    before = Engine.load(db)
    after = before.with_extension(x, present)
    return _impact(db, tenant_id, list(x.rule_codes or []), list(x.periods or []), before, after)


def impact_version(db: Session, tenant_id: str, r: ComplianceRule, fys: list[str]) -> dict:
    before = Engine.load(db)
    after = before.with_version(r)
    periods = [p for fy in fys for p in CR.periods_for_fy(fy, r.frequency)]
    return _impact(db, tenant_id, [r.code], periods, before, after)


def _impact(db: Session, tenant_id: str, codes: list[str], periods: list[str], before: Engine, after: Engine) -> dict:
    parties_out: list[dict] = []
    party_rows = db.scalars(select(Party).join(CompliancePartyProfile, CompliancePartyProfile.party_id == Party.id)
                            .where(CompliancePartyProfile.tenant_id == tenant_id, Party.status != "merged")).all()
    links = db.scalars(select(ComplianceObligationLink).where(ComplianceObligationLink.tenant_id == tenant_id,
                                                              ComplianceObligationLink.rule_code.in_(codes),
                                                              ComplianceObligationLink.period.in_(periods))).all()
    linked_party_ids = {link.party_id for link in links}
    for p in db.scalars(select(Party).where(Party.id.in_(linked_party_ids))).all():
        if p not in party_rows:
            party_rows.append(p)
    facts_of: dict[uuid.UUID, dict] = {}
    for p in party_rows:
        facts, _ = party_facts(db, p)
        facts_of[p.id] = facts
        changes = []
        for code in codes:
            vs = after.versions.get(code) or before.versions.get(code)
            if not vs:
                continue
            rule = vs[-1]
            verdict, _, _ = CR.evaluate(rule.applicability or {}, facts)
            if verdict is not True and p.id not in linked_party_ids:
                continue
            for period in periods:
                try:
                    old = before.due(code, period, state=facts.get("gst_state"), context=facts)
                    new = after.due(code, period, state=facts.get("gst_state"), context=facts)
                except CR.PeriodError:
                    continue
                o, n = (old or {}).get("due_date"), (new or {}).get("due_date")
                if o != n:
                    changes.append({"rule_code": code, "period": period, "old_due_date": o, "new_due_date": n})
        if changes:
            parties_out.append({"party_id": str(p.id), "display_name": p.display_name, "changes": changes})
    links_out = []
    for link in links:
        facts = facts_of.get(link.party_id, {})
        o = (before.due(link.rule_code, link.period, state=facts.get("gst_state"), context=facts) or {}).get("due_date")
        n = (after.due(link.rule_code, link.period, state=facts.get("gst_state"), context=facts) or {}).get("due_date")
        if o != n:
            links_out.append({**link_dict(link), "old_due_date": o, "new_due_date": n,
                              "party_name": next((pp.display_name for pp in party_rows if pp.id == link.party_id), "")})
    return {"rule_codes": codes, "periods": periods, "parties": parties_out, "links": links_out,
            "summary": f"{len(parties_out)} part{'y' if len(parties_out) == 1 else 'ies'} and {len(links_out)} linked "
                       f"record{'' if len(links_out) == 1 else 's'} change date"}


def apply_extension(db: Session, actor: Actor, x: ComplianceExtension) -> dict:
    require_platform_admin(actor)
    if x.state == "applied":
        raise err(409, "already_applied", "This extension is already applied")
    before = Engine.load(db)
    x.state, x.applied_by, x.applied_at = "applied", actor.label, utcnow()
    x.withdrawn_by, x.withdrawn_at = "", None
    after = before.with_extension(x, True)
    reason = f"Extension {x.reference}: {x.title}"
    changed = _redate(db, actor, list(x.rule_codes), before, after, reason=reason, reference=x.reference,
                      periods=list(x.periods))
    record(db, actor, "compliance.extension_applied", "compliance_extension", str(x.id), x.reference,
           f"Applied extension {x.reference}; {len(changed)} linked record(s) re-dated", metadata={"redated": len(changed)})
    return {"extension": extension_dict(x), "redated": changed}


def withdraw_extension(db: Session, actor: Actor, x: ComplianceExtension, note: str) -> dict:
    require_platform_admin(actor)
    if x.state != "applied":
        raise err(409, "not_applied", "Only an applied extension can be withdrawn")
    before = Engine.load(db)
    after = before.with_extension(x, False)
    reason = f"Extension {x.reference} withdrawn" + (f": {note}" if note else "")
    changed = _redate(db, actor, list(x.rule_codes), before, after, reason=reason, reference=x.reference,
                      periods=list(x.periods))  # before the state change: `before` holds the live row
    x.state, x.withdrawn_by, x.withdrawn_at = "withdrawn", actor.label, utcnow()
    record(db, actor, "compliance.extension_withdrawn", "compliance_extension", str(x.id), x.reference,
           f"Withdrew extension {x.reference}; {len(changed)} linked record(s) re-dated", metadata={"redated": len(changed)})
    return {"extension": extension_dict(x), "redated": changed}


def _redate(db: Session, actor: Actor, codes: list[str], before: Engine, after: Engine, *, reason: str, reference: str,
            periods: list[str] | None = None) -> list[dict]:
    """Every obligation link (all firms) for these rules whose date changes gets the new date, a note and one
    `compliance.due_date_changed` event in its own firm, for its app to re-date the record (never silently)."""
    stmt = select(ComplianceObligationLink).where(ComplianceObligationLink.rule_code.in_(codes))
    if periods:
        stmt = stmt.where(ComplianceObligationLink.period.in_(periods))
    out = []
    for link in db.scalars(stmt).all():
        party = db.get(Party, link.party_id)
        facts = party_facts(db, party)[0] if party else {}
        o = (before.due(link.rule_code, link.period, state=facts.get("gst_state"), context=facts) or {}).get("due_date")
        n = (after.due(link.rule_code, link.period, state=facts.get("gst_state"), context=facts) or {}).get("due_date")
        if o == n or n is None:
            continue
        old_link = _d(link.due_date) or o
        note = f"Due date moved from {old_link} to {n} for {link.rule_code} {link.period}. {reason}. Source: {reference}."
        if not after.due(link.rule_code, link.period, state=facts.get("gst_state"), context=facts)["verified"]:
            note += " Not yet verified by a professional."
        link.due_date, link.note = date.fromisoformat(n), note
        meta = {"link_id": str(link.id), "app_key": link.app_key, "record_type": link.record_type,
                "record_id": link.record_id, "rule_code": link.rule_code, "period": link.period,
                "old_due_date": old_link, "new_due_date": n, "reason": reason, "reference": reference, "note": note}
        audit.record(db, actor=_actor_audit(actor), action="compliance.due_date_changed", entity_type="compliance_obligation",
                     entity_id=str(link.id), label=link.label or f"{link.rule_code} {link.period}",
                     party_id=str(link.party_id), summary=note, metadata=meta, tenant_id=link.tenant_id)
        out.append(meta)
    return out


# ---------------- obligation links ----------------
def register_link(db: Session, actor: Actor, data: dict) -> tuple[ComplianceObligationLink, bool]:
    if actor.kind == "service" and actor.service is not None and data["app_key"] != actor.service.app_key:
        raise err(403, "app_key_mismatch", "A service key registers records of its own app only")
    party = P.resolve_final(db, P.get_party(db, actor.tenant_id, data["party_id"]))
    code = data["rule_code"].strip().upper()
    engine = Engine.load(db, [code])
    vs = engine.versions.get(code)
    if not vs:
        raise err(422, "unknown_rule", f"No published rule {code}")
    try:
        CR.period_bounds(data["period"], vs[-1].frequency)
    except CR.PeriodError as e:
        raise err(422, "invalid_period", str(e)) from None
    facts, _ = party_facts(db, party)
    d = engine.due(code, data["period"], state=facts.get("gst_state"), context=facts)
    link = db.scalar(select(ComplianceObligationLink).where(
        ComplianceObligationLink.tenant_id == actor.tenant_id, ComplianceObligationLink.app_key == data["app_key"],
        ComplianceObligationLink.record_type == data["record_type"], ComplianceObligationLink.record_id == data["record_id"]))
    created = link is None
    if created:
        link = ComplianceObligationLink(tenant_id=actor.tenant_id, app_key=data["app_key"], record_type=data["record_type"],
                                        record_id=data["record_id"], registered_by=actor.label)
        db.add(link)
    link.party_id, link.rule_code, link.period = party.id, code, data["period"]
    link.label, link.url = data.get("label") or "", data.get("url") or ""
    link.due_date = date.fromisoformat(d["due_date"]) if d and d["due_date"] else None
    db.flush()
    record(db, actor, "compliance.link_registered" if created else "compliance.link_updated", "compliance_obligation",
           str(link.id), link.label or f"{code} {link.period}",
           f"{link.app_key} {link.record_type} linked to {code} {link.period} (due {_d(link.due_date)})", party_id=str(party.id))
    return link, created


def get_link(db: Session, tenant_id: str, lid: str) -> ComplianceObligationLink:
    try:
        u = uuid.UUID(str(lid))
    except ValueError:
        raise err(404, "not_found", "Link not found") from None
    link = db.scalar(select(ComplianceObligationLink).where(ComplianceObligationLink.id == u,
                                                            ComplianceObligationLink.tenant_id == tenant_id))
    if link is None:
        raise err(404, "not_found", "Link not found")
    return link


def counts(db: Session) -> dict:
    rows = db.execute(select(ComplianceRule.verification, func.count()).where(ComplianceRule.state == "published")
                      .group_by(ComplianceRule.verification)).all()
    return dict(rows)
