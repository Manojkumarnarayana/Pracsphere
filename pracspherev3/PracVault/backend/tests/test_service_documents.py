"""Documents filed by other apps through /api/service (PLATFORM-CONTRACTS.md contract 6)."""
import uuid

from sqlalchemy import select

from app.database import SessionLocal
from app.models import AuditLog, Document, Folder, OutboxEvent

from .conftest import PDF

DD = {"X-Prac-Service-Key": "psk-draftdesk-docs", "X-Prac-Tenant": "firm-tenant"}
AUD = {"X-Prac-Service-Key": "psk-audit-docs", "X-Prac-Tenant": "firm-tenant"}
PARTY = str(uuid.uuid4())


def _client(http, auth, party=PARTY):
    r = http.post("/api/clients", headers=auth, json={"name": "Willfine Innovations", "party_id": party})
    assert r.status_code == 201, r.text
    return r.json()


def _file(http, headers=DD, party=PARTY, content=PDF + b"deed-1", key=None, **fields):
    data = {"title": "Lease deed (executed)", "doc_type": "Deed", "financial_year": "2026-27", "folder": "Deeds/2026-27",
            "source_ref": "draft-42", **fields}
    return http.post(f"/api/service/parties/{party}/documents", data=data,
                     headers={**headers, "Idempotency-Key": key or str(uuid.uuid4())},
                     files={"file": ("lease-deed.pdf", content, "application/pdf")})


def test_file_document_into_folder_path(http, auth):
    c = _client(http, auth)
    r = _file(http)
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["client_id"] == c["id"] and out["source_app"] == "pracdraftdesk" and out["source_ref"] == "draft-42"
    assert out["client_visible"] is False and out["version_no"] == 1 and out["duplicate"] is False
    with SessionLocal() as db:
        d = db.get(Document, int(out["vault_document_id"]))
        sub = db.get(Folder, d.folder_id)
        top = db.get(Folder, sub.parent_id)
        assert (top.name, sub.name, top.parent_id) == ("Deeds", "2026-27", None)
        assert db.scalar(select(AuditLog).where(AuditLog.action == "service.document_filed")).username == "service:pracdraftdesk"
    # staff see it in the client's documents like any other
    assert any(x["id"] == int(out["vault_document_id"]) for x in http.get("/api/documents", headers=auth, params={"client_id": c["id"]}).json()["items"])


def test_retries_and_duplicates_never_store_twice(http, auth):
    _client(http, auth)
    k = str(uuid.uuid4())
    a, b = _file(http, key=k).json(), _file(http, key=k).json()
    assert a == b  # same Idempotency-Key: same answer, nothing new
    c = _file(http).json()  # new key, identical file: the existing document comes back
    assert c["vault_document_id"] == a["vault_document_id"] and c["duplicate"] is True
    with SessionLocal() as db:
        assert len(db.scalars(select(Document)).all()) == 1
    assert _file(http, key=k, party=str(uuid.uuid4())).status_code == 409  # key reused for another call


def test_client_visible_raises_document_shared(http, auth):
    _client(http, auth)
    out = _file(http, client_visible="true", content=PDF + b"shared").json()
    assert out["client_visible"] is True
    with SessionLocal() as db:
        ev = [e.payload for e in db.scalars(select(OutboxEvent))]
    assert [e["action"] for e in ev] == ["document.shared"] and ev[0]["party_id"] == PARTY


def test_versions_and_reads_only_for_the_filing_app(http, auth):
    _client(http, auth)
    out = _file(http).json()
    did = out["vault_document_id"]
    r = http.post(f"/api/service/documents/{did}/versions", headers={**DD, "Idempotency-Key": str(uuid.uuid4())},
                  data={"comment": "re-signed"}, files={"file": ("lease-deed.pdf", PDF + b"deed-2", "application/pdf")})
    assert r.status_code == 201 and r.json()["version_no"] == 2
    assert http.get(f"/api/service/documents/{did}", headers=DD).json()["version_no"] == 2
    assert http.get(f"/api/service/documents/{did}", headers=AUD).status_code == 404  # another app's document
    r = http.post(f"/api/service/documents/{did}/versions", headers={**AUD, "Idempotency-Key": str(uuid.uuid4())},
                  files={"file": ("x.pdf", PDF + b"x", "application/pdf")})
    assert r.status_code == 404
    staff_doc = http.post("/api/documents", headers=auth, data={"client_id": str(out["client_id"])},
                          files={"file": ("own.pdf", PDF + b"staff", "application/pdf")}).json()
    assert http.get(f"/api/service/documents/{staff_doc['id']}", headers=DD).status_code == 404  # staff uploads too


def test_guards(http, auth):
    _client(http, auth)
    assert _file(http, headers={"X-Prac-Tenant": "firm-tenant"}).status_code == 401
    assert _file(http, headers={"X-Prac-Service-Key": "psk-portal-test", "X-Prac-Tenant": "firm-tenant"}).status_code == 403  # no documents scope
    assert _file(http, headers={**DD, "X-Prac-Tenant": "other-firm"}).status_code == 403
    assert _file(http, headers={"X-Prac-Service-Key": "psk-draftdesk-docs"}).status_code == 400
    r = http.post(f"/api/service/parties/{PARTY}/documents", headers=DD, files={"file": ("a.pdf", PDF, "application/pdf")})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "idempotency_key_required"
    r = _file(http, party=str(uuid.uuid4()))
    assert r.status_code == 404 and r.json()["detail"]["code"] == "no_client"
    assert _file(http, folder="a/b/c/d").status_code == 422
    assert _file(http, folder="../x").status_code == 422
    r = http.post(f"/api/service/parties/{PARTY}/documents", headers={**DD, "Idempotency-Key": "k-exe"},
                  files={"file": ("tool.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 415
