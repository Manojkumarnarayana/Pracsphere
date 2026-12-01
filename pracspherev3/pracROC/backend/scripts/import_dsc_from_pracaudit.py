"""Copy PracAudit's DSC register into PracROC, the one DSC register (gap1 P1-05, decision D1).

Input is the JSON file PracAudit writes with `python -m tools.export_dsc_for_pracroc --out <file>` (from
PracAudit/backend): certificate metadata, current custody and renewals. It never holds PAN, e-mail, mobile, PINs or
passwords, so none are copied. Apps talk only over HTTP; this one-off copy moves a file Sai hands over, it does not
open PracAudit's database.

Dry run by default: prints what would be added or skipped (counts and ids only, no names). `--apply` writes.
Idempotent: each copied row carries source_ref "pracaudit:<PracAudit id>" (unique per tenant), so a second run adds
nothing. Rows are written into the PracROC tenant mapped to the PracAuth firm (PRACAUTH_TENANT_ID /
PRACAUTH_DEFAULT_ORG), or --tenant-id.

From pracROC/backend:
    python -m scripts.import_dsc_from_pracaudit --file <export.json>            # dry run
    python -m scripts.import_dsc_from_pracaudit --file <export.json> --apply    # Sai, on live, after a backup
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.dsc_certificate import DscCertificate
from app.models.dsc_history import DscHistory

STATUS = {"active": "ACTIVE", "expired": "EXPIRED", "revoked": "REVOKED"}
CLASS = {"class3_signing": "CLASS_3_SIGNING", "encryption": "CLASS_3_ENCRYPTION", "combo": "CLASS_3_COMBO"}
CUSTODY = {"in_office": "In office", "with_client": "With client", "with_staff": "With staff", "returned": "Returned to holder"}


def _d(v: str | None) -> date | None:
    return date.fromisoformat(v) if v else None


def plan(db: Session, tenant_id: uuid.UUID, items: list[dict]) -> tuple[list[dict], list[dict]]:
    """(to_add, skipped). Skipped: already copied (same source_ref) or missing an expiry date."""
    have = set(db.scalars(select(DscCertificate.source_ref).where(DscCertificate.tenant_id == tenant_id,
                                                                  DscCertificate.source_ref.like("pracaudit:%"))).all())
    add, skip = [], []
    for it in items:
        ref = f"pracaudit:{it['id']}"
        if ref in have:
            skip.append({"id": it["id"], "reason": "already copied"})
        elif not it.get("expiry_date"):
            skip.append({"id": it["id"], "reason": "no expiry date"})
        else:
            add.append(it)
            have.add(ref)
    return add, skip


def row_for(tenant_id: uuid.UUID, it: dict) -> DscCertificate:
    custody = it.get("custody") or ""
    custodian = it.get("custodian_name") or CUSTODY.get(custody, custody) or None
    token = (it.get("token_serial_number") or "").strip() or None
    return DscCertificate(
        tenant_id=tenant_id,
        holder_name=(it.get("holder_name") or "Holder (from PracAudit)")[:240],
        holder_type=(it.get("holder_type") or "individual").upper()[:60],
        holder_reference_type="PRACHUB_PARTY" if it.get("holder_party_id") else None,
        holder_reference_id=it.get("holder_party_id"),
        holder_party_id=it.get("holder_party_id"),
        certificate_serial_number=token or "NOT-RECORDED",
        certificate_class=CLASS.get(it.get("class_type") or "", (it.get("class_type") or "").upper() or None),
        provider_name=(it.get("provider") or None),
        token_serial_number=token,
        custodian_name=(custodian or None) and custodian[:180],
        storage_location=CUSTODY.get(custody) if custody else None,
        issued_on=_d(it.get("issue_date")),
        valid_from=_d(it.get("issue_date")),
        valid_to=_d(it.get("expiry_date")),
        status=STATUS.get((it.get("status") or "active").lower(), (it.get("status") or "ACTIVE").upper()),
        renewal_status="RENEWED" if it.get("renewals") else "NOT_DUE",
        notes=("Copied from PracAudit's DSC register (gap1 P1-05). " + (it.get("notes") or "")).strip(),
        source_ref=f"pracaudit:{it['id']}",
    )


def apply(db: Session, tenant_id: uuid.UUID, items: list[dict]) -> int:
    n = 0
    for it in items:
        row = row_for(tenant_id, it)
        db.add(row)
        db.flush()
        db.add(DscHistory(tenant_id=tenant_id, dsc_id=row.id, event_type="DSC_IMPORTED", to_status=row.status,
                          event_at=datetime.now(timezone.utc), related_reference_type="PRACAUDIT_DSC",
                          related_reference_id=str(it["id"]), notes="Copied from PracAudit (gap1 P1-05)"))
        for r in it.get("renewals") or []:
            db.add(DscHistory(tenant_id=tenant_id, dsc_id=row.id, event_type="RENEWAL_UPDATED",
                              event_at=datetime.fromisoformat(r["renewed_at"]) if r.get("renewed_at") else None,
                              notes=f"Valid to: {r.get('previous_expiry_date') or '-'} -> {r.get('new_expiry_date') or '-'} (PracAudit)"))
        n += 1
    db.commit()
    return n


def run(db: Session, tenant_id: uuid.UUID, data: dict, do_apply: bool) -> dict:
    if data.get("source") != "pracaudit" or not isinstance(data.get("items"), list):
        raise ValueError("not a PracAudit DSC export (source must be 'pracaudit' with an items list)")
    add, skip = plan(db, tenant_id, data["items"])
    written = apply(db, tenant_id, add) if do_apply else 0
    return {"mode": "apply" if do_apply else "dry-run", "in_file": len(data["items"]), "to_add": len(add), "written": written,
            "skipped": skip}


def main(argv: list[str]) -> int:  # pragma: no cover - thin CLI
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--tenant-id", default=None, help="PracROC tenant UUID (default: the tenant mapped to the PracAuth firm)")
    a = ap.parse_args(argv)
    from app.core.database import SessionLocal
    from app.platform.tenancy import platform_tenant

    with open(a.file, encoding="utf-8") as fh:
        data = json.load(fh)
    with SessionLocal() as db:
        if a.tenant_id:
            tenant_id = uuid.UUID(a.tenant_id)
        else:
            t = platform_tenant(db)
            if t is None:
                print("No PracROC tenant mapped to the PracAuth firm; pass --tenant-id", file=sys.stderr)
                return 2
            tenant_id = t.id
        print(json.dumps(run(db, tenant_id, data, a.apply), indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
