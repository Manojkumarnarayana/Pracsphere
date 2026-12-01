"""Load resumes into the talent pool from files on this PC (one file, several, or whole folders).

    cd D:\\pracspherev3\\PracTalent\\backend
    .\\.venv\\Scripts\\python tools\\import_resumes.py D:\\Resumes\\                      # every PDF / DOCX / TXT in the folder
    .\\.venv\\Scripts\\python tools\\import_resumes.py cv.pdf --record cv.json            # the reviewed record wins over what is read
    .\\.venv\\Scripts\\python tools\\import_resumes.py D:\\Resumes\\ --dry-run            # show what would be added, save nothing

Each file is read like "Add from resume" (services/resume.py). A reviewed record (a pracsphere.json `candidate` file or a
bare object) overrides the draft field by field: `--record` for a single file, or a `<same name>.json` next to each resume. A candidate whose e-mail, phone or very same file is
already in the pool is skipped. Each add writes the audit row and activity event, as the API does.

Database and firm: `--database-url` and `--tenant`, else DATABASE_URL / PRACAUTH_TENANT_ID from the environment, else
`../.env.docker` (the Docker stack: 127.0.0.1:6561 with PRACTALENT_DB_PASSWORD, tenant PRACAUTH_TENANT_ID).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

READABLE = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".txt": "text/plain"}


def docker_env() -> dict[str, str]:
    env: dict[str, str] = {}
    f = ROOT.parent / ".env.docker"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def files_from(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            out += sorted(f for f in p.iterdir() if f.suffix.lower() in READABLE)
        elif p.suffix.lower() in READABLE:
            out.append(p)
        else:
            print(f"  skip {p}: not a PDF, DOCX or TXT file")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--record", help="JSON record whose fields override the draft (one file only)")
    ap.add_argument("--database-url")
    ap.add_argument("--tenant")
    ap.add_argument("--by", default="Resume import", help="who the audit log names")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    denv = docker_env()
    url = a.database_url or os.environ.get("DATABASE_URL") or (
        f"postgresql+psycopg://practalent:{denv['PRACTALENT_DB_PASSWORD']}@127.0.0.1:{denv.get('PRACTALENT_DB_PORT', '6561')}/practalent"
        if denv.get("PRACTALENT_DB_PASSWORD") else "")
    tenant = a.tenant or os.environ.get("PRACAUTH_TENANT_ID") or denv.get("PRACAUTH_TENANT_ID", "")
    if not url or not tenant or tenant.startswith("<"):
        print("Need the database and the firm: pass --database-url and --tenant, or fill PracTalent\\.env.docker.")
        return 2
    os.environ["DATABASE_URL"] = url  # before the app modules read their settings

    from app import audit
    from app.audit import SystemActor
    from app.database import SessionLocal, utcnow
    from app.models import Candidate, CandidateFile
    from app.services import resume as rs
    from app.services import talent as svc
    from fastapi import HTTPException
    from sqlalchemy import select

    files = files_from(a.paths)
    if a.record and len(files) != 1:
        print("--record goes with exactly one resume file.")
        return 2

    def record_for(f: Path) -> dict:
        src = Path(a.record) if a.record else f.with_suffix(".json")
        if not src.exists():
            return {}
        data = json.loads(src.read_text(encoding="utf-8"))
        return data.get("record", data) if isinstance(data, dict) else {}
    added = skipped = 0
    actor = SystemActor(a.by, "system")
    with SessionLocal() as db:
        for f in files:
            body = f.read_bytes()
            digest = hashlib.sha256(body).hexdigest()
            ctype = READABLE[f.suffix.lower()]
            text = rs.extract_text(body, f.name, ctype)
            draft = rs.draft_from_text(text, date.today().strftime("%Y-%m")) if text.strip() else {}
            record = record_for(f)
            data = {**draft, **{k: v for k, v in record.items() if k not in ("id", "code", "files", "address", "status_label",
                                                                          "created_at", "updated_at", "created_by", "activities", "shortlists")}}
            if not data.get("full_name"):
                data["full_name"] = f.stem.replace("_", " ")[:200]
            c = Candidate(tenant_id=tenant, code="", full_name="", status="pool", source="email", created_by=a.by,
                          skills=[], tools=[], languages=[], tags=[])
            try:
                svc.apply_fields(c, data)
            except HTTPException as e:
                print(f"  FAIL {f.name}: {e.detail}")
                continue
            same = db.scalars(select(CandidateFile).where(CandidateFile.tenant_id == tenant, CandidateFile.sha256 == digest,
                                                          CandidateFile.candidate_id.is_not(None))).first()
            dup = svc.find_duplicate(db, tenant, c.email, c.phone)
            if same or dup:
                who = dup or db.get(Candidate, same.candidate_id)  # type: ignore[union-attr]
                print(f"  skip {f.name}: already in the pool as {who.code} {who.full_name}")
                skipped += 1
                continue
            c.received_on = c.received_on or date.today()
            if not c.experience_months and c.experience:
                c.experience_months = svc.experience_from_rows(c)
            c.code = svc.next_code(db, tenant, Candidate, "TAL", 4)
            c.resume_text = text
            if a.dry_run:
                print(f"  would add {c.code} {c.full_name} | {c.qualification} {c.qualification_status} | {c.email} {c.phone} | "
                      f"{len(c.skills)} skills, {len(c.education)} education, {len(c.experience)} experience")
                db.expunge(c) if c in db else None
                continue
            db.add(c)
            db.flush()
            db.add(CandidateFile(tenant_id=tenant, candidate_id=c.id, kind="resume", filename=f.name, content_type=ctype, size=len(body),
                                 sha256=digest, data=body, text=text, uploaded_by=a.by, uploaded_at=utcnow()))
            audit.record(db, actor=actor, action="candidate.created", entity_type="candidate", entity_id=str(c.id),
                         label=f"{c.code} {c.full_name}", summary=f"Added {c.full_name} from {f.name} (import)", tenant_id=tenant)
            db.commit()
            added += 1
            print(f"  added {c.code} {c.full_name} | {c.qualification} | {c.email} {c.phone}")
    print(f"{added} added, {skipped} already in the pool{' (dry run: nothing saved)' if a.dry_run else ''}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
