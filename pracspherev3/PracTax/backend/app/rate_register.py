"""gap1 P0-07 rate-set register: status, citations and professional verification of each rate set.

A rate set is "verified" only while rate_set_verifications holds a non-revoked row for its current RATES_VERSION.
Bumping RATES_VERSION (any rate change) therefore lapses the verification automatically. The code flag
rates.VERIFIED is never used as a bypass. Nothing here marks a set verified on its own: an admin records the
professional's sign-off through POST /api/rate-sets/{key}/verifications.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from .models import RateSetVerification
from .tax import rates as R
from .tax.rate_citations import CITATIONS, UNVERIFIED

WARNING = "Unverified rates - professional review required"


def current_verification(db: Session, rate_set: str) -> RateSetVerification | None:
    version = R.for_fy(rate_set).RATES_VERSION
    return (db.query(RateSetVerification)
            .filter(RateSetVerification.rate_set == rate_set, RateSetVerification.rates_version == version,
                    RateSetVerification.revoked_at.is_(None))
            .order_by(RateSetVerification.recorded_at.desc(), RateSetVerification.id.desc()).first())


def status(db: Session, fy: str | None) -> dict:
    """The `rates` block attached to every output that depends on a rate set."""
    key, exact = R.resolve(fy)
    s = R.for_fy(key)
    v = current_verification(db, key)
    verified = v is not None
    return {"rate_set": key, "rates_exact": exact, "rates_version": s.RATES_VERSION, "verified": verified,
            "verified_by": v.verifier_name if v else None, "verified_on": v.verified_on.isoformat() if v else None,
            "warning": None if verified else WARNING,
            "lock_reason": None if verified else (
                f"The {s.YEAR_LABEL} rate set ({s.RATES_VERSION}) has not been verified by a professional. "
                "An administrator records the verification on the Rate sets screen.")}


def _verification_out(v: RateSetVerification) -> dict:
    return {"id": v.id, "rate_set": v.rate_set, "rates_version": v.rates_version, "verifier_name": v.verifier_name,
            "verified_on": v.verified_on, "source": v.source, "notes": v.notes, "recorded_by_name": v.recorded_by_name,
            "recorded_at": v.recorded_at, "revoked_at": v.revoked_at, "revoked_by_name": v.revoked_by_name,
            "revoke_reason": v.revoke_reason}


def set_summary(db: Session, key: str, with_citations: bool = False) -> dict:
    s = R.for_fy(key)
    st = status(db, key)
    rows = (db.query(RateSetVerification).filter(RateSetVerification.rate_set == key)
            .order_by(RateSetVerification.recorded_at.desc(), RateSetVerification.id.desc()).all())
    out = {"key": key, "label": s.YEAR_LABEL, "act": s.ACT, "rates_version": s.RATES_VERSION,
           "status": "verified" if st["verified"] else "unverified", "verified_by": st["verified_by"],
           "verified_on": st["verified_on"], "citation_count": len(CITATIONS.get(key, {})),
           "citation_note": UNVERIFIED, "history": [_verification_out(v) for v in rows]}
    if with_citations:
        out["citations"] = [{"name": k, "citation": c} for k, c in sorted(CITATIONS.get(key, {}).items())]
    return out
