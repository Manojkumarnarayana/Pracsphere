"""Drop full Aadhaar numbers stored before gap1 P0-09, keeping the last four digits (dry run by default).

    python scripts/purge_full_aadhaar.py           # counts incorporation people whose Aadhaar is stored in full
    python scripts/purge_full_aadhaar.py --apply   # clears the encrypted number, keeps id_proof_last4

Runs with the API's environment (DATABASE_URL, JWT_SECRET / PII_ENCRYPTION_KEY). On the live database this deletes
data that cannot be recovered: Sai runs it after a backup, once he accepts the Aadhaar decision
(spec/07-OPEN-QUESTIONS.md). Numbers are never printed. Does nothing while AADHAAR_FULL_NUMBER_STORAGE=true.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import pii  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.models.incorporation_person import IncorporationPerson  # noqa: E402


def purge(db: Session, apply: bool = False) -> dict[str, int]:
    if settings.aadhaar_full_number_storage:
        return {"found": 0, "cleared": 0, "skipped_flag_on": 1}
    rows = db.execute(
        select(IncorporationPerson).where(
            IncorporationPerson.id_proof_type == "AADHAAR", IncorporationPerson.id_proof_number_encrypted.is_not(None)
        )
    ).scalars().all()
    cleared = 0
    for person in rows:
        if apply:
            person.id_proof_last4 = person.id_proof_last4 or pii.last4(pii.decrypt(person.id_proof_number_encrypted))
            person.id_proof_number_encrypted = None
            cleared += 1
    if apply:
        db.commit()
    return {"found": len(rows), "cleared": cleared, "skipped_flag_on": 0}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apply", action="store_true", help="clear the stored numbers (default: dry run)")
    args = p.parse_args()
    from app.core.database import SessionLocal

    with SessionLocal() as db:
        out = purge(db, apply=args.apply)
    print(f"{out['found']} full Aadhaar number(s) stored, {out['cleared']} cleared"
          + (" (AADHAAR_FULL_NUMBER_STORAGE=true: nothing done)" if out["skipped_flag_on"] else "")
          + ("" if args.apply else " (dry run; add --apply)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
