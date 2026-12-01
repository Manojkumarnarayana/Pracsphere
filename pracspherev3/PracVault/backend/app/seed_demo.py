"""Optional demo data: python -m app.seed_demo"""
import io
from datetime import date, timedelta

from sqlalchemy import select

from .database import SessionLocal
from .main import bootstrap
from .models import Client, Folder, RequestItem, RequestList, User
from .routers.clients import DEFAULT_TEMPLATE
from .services.documents import create_document
from .services.files import inspect_stream

PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 120]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
       b"4 0 obj<</Length 56>>stream\nBT /F1 14 Tf 20 60 Td (@@T@@) Tj ET\nendstream\nendobj\n"
       b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%EOF\n")


def pdf(text: str) -> bytes:
    safe = "".join(ch for ch in text if ch.isalnum() or ch in " -")[:40]
    return PDF.replace(b"@@T@@", safe.encode())


def main() -> None:
    bootstrap()
    with SessionLocal() as db:
        admin = db.scalars(select(User).where(User.role == "admin")).first()
        if db.scalars(select(Client).limit(1)).first():
            print("Clients already exist; demo seed skipped.")
            return
        specs = [("Sharma Traders Pvt Ltd", "AABCS1234F"), ("Anita Verma", "BHKPV5678Q"), ("Kiran Textiles LLP", "AAFFK9012D")]
        for name, pan in specs:
            c = Client(name=name, pan=pan)
            db.add(c)
            db.flush()
            folders: dict[str, Folder] = {}
            for top, kids in DEFAULT_TEMPLATE:
                p = Folder(client_id=c.id, name=top)
                db.add(p)
                db.flush()
                folders[top] = p
                for k in kids:
                    f = Folder(client_id=c.id, parent_id=p.id, name=k)
                    db.add(f)
                    db.flush()
                    folders[f"{top}/{k}"] = f
            samples = [
                ("Income Tax/ITR", "ITR-V AY 2024-25", "Income Tax Return", "2023-24", "itr,filed"),
                ("GST/Returns", "GSTR-3B March 2024", "GST Return", "2023-24", "gstr3b"),
                ("KYC", "PAN card copy", "KYC", "", "kyc,pan"),
                ("Audit", "Tax audit report 3CD", "Audit Report", "2015-16", "audit"),
            ]
            for path, title, dtype, fy, tags in samples:
                data = pdf(f"{title} - {name}")
                info = inspect_stream(title.replace(" ", "_") + ".pdf", io.BytesIO(data), "application/pdf")
                create_document(db, admin, c, folders[path].id, info, io.BytesIO(data), title=title, doc_type=dtype,
                                financial_year=fy, tags=tags, notes="Demo document")
            rl = RequestList(client_id=c.id, title="Year-end document checklist", created_by_id=admin.id if admin else None)
            rl.items = [RequestItem(title="Form 16", due_date=date.today() + timedelta(days=5)),
                        RequestItem(title="Bank statements (Apr-Mar)", due_date=date.today() - timedelta(days=2)),
                        RequestItem(title="Rent receipts", due_date=date.today() + timedelta(days=20))]
            db.add(rl)
        db.commit()
        print("Demo data created: 3 clients, 12 documents, 3 request lists.")


if __name__ == "__main__":
    main()
