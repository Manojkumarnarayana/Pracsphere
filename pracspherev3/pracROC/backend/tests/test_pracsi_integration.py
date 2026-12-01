"""pracSI integration (docs/integration/pracsi-integration.md): fill-data read endpoints with PII as pracAI vault
tokens, and the results webhook POST /api/events/pracsi.

Real app on in-memory SQLite (like test_platform_contracts.py). pracAI is an in-process fake behind
httpx.MockTransport; nothing leaves the process. All data is fictional.
"""

import json
import uuid
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core.config import settings
from app.core.security import create_service_token
from app.main import app
from app.models.base import Base
from app.models.company_office_history import CompanyOfficeHistory
from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_person import DirectorKmpPerson
from app.models.entity import Entity
from app.models.filing_record import FilingRecord
from app.models.filing_reference import FilingReference
from app.models.filing_reference_history import FilingReferenceHistory
from app.models.integration_outbox_event import IntegrationOutboxEvent
from app.models.integration_service_client import IntegrationServiceClient
from app.models.pracsi_inbound_event import PracsiInboundEvent
from app.models.security_audit_event import SecurityAuditEvent
from app.models.tenant import Tenant
from app.platform.service_keys import hash_key
from app.services.fill_data import vault

API = "/api/v1/integration"
FIRM = "pa-firm-1"
CIN = "U72900TG2020PTC123456"
PAN, PAN_OTHER, DOB, MOBILE, EMAIL = "AAAPZ0001Z", "AAEPY4321K", date(1980, 4, 12), "9000000101", "asha.demo@example.test"
AGENT_KEY, BROWSER_KEY, OCR_KEY, HUB_KEY, NOSCOPE_KEY = (
    "psk_test_agent", "psk_test_browser", "psk_test_ocr", "psk_test_hub", "psk_test_noscope")
PRACAI_KEY = "svc-pracroc-to-pracai"


class FakePracAI:
    """POST /api/vault/tokens as pracAI answers it: same tenant + kind + value -> same token."""

    def __init__(self):
        self.tokens, self.calls, self.down, self.reject_kinds = {}, [], False, set()

    def handle(self, req: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("down", request=req)
        assert req.url.path == "/api/vault/tokens" and req.method == "POST"
        if req.headers.get("x-prac-service-key") != PRACAI_KEY:
            return httpx.Response(401, json={"detail": {"code": "invalid_service_key"}})
        tenant = req.headers.get("x-prac-tenant")
        body = json.loads(req.content)
        self.calls.append({"tenant": tenant, "items": body["items"]})
        out = []
        for it in body["items"]:
            assert it["purpose"] == "roc_filing"
            if it["kind"] in self.reject_kinds:
                return httpx.Response(422, json={"detail": {"code": "invalid_identifier"}})
            key = (tenant, it["kind"], it["value"])
            created = key not in self.tokens
            self.tokens.setdefault(key, f"pii:{uuid.uuid4()}")
            out.append({"token": self.tokens[key], "kind": it["kind"], "mask": "XXXXXX" + it["value"][-4:],
                        "masked": False, "created": created})
        return httpx.Response(200, json={"items": out})


@pytest.fixture
def world(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    ids = {}
    with sessions() as db:
        firm, other = Tenant(name="Firm", slug="firm"), Tenant(name="Other", slug="other")
        db.add_all([firm, other])
        db.flush()
        for key, home in (("company", firm), ("foreign", other)):
            e = Entity(tenant_id=home.id, entity_code=key.upper(), legal_name=f"{key.title()} Widgets Private Limited",
                       entity_type="COMPANY", cin=CIN, email="office@widgets.example.test", pan="AABCW1234A",
                       party_id="party-1" if key == "company" else None)
            db.add(e)
            db.flush()
            ids[key] = e.id
        db.add(CompanyOfficeHistory(tenant_id=firm.id, entity_id=ids["company"], office_type="REGISTERED",
                                    line1="3 Mock Lane", city="Hyderabad", state="Telangana", postal_code="500081",
                                    effective_from=date(2024, 1, 1)))
        for key, home, ent, pan in (("director", firm, ids["company"], PAN), ("foreign_director", other, ids["foreign"], PAN_OTHER)):
            p = DirectorKmpPerson(tenant_id=home.id, din="00000101", name="Asha Demo Rao", father_name="Ravi Demo Rao",
                                  date_of_birth=DOB, pan=pan, phone=MOBILE, email=EMAIL, nationality="Indian",
                                  address_line1="1 Sample Street", city="Hyderabad", state="Telangana", postal_code="500001")
            db.add(p)
            db.flush()
            db.add(DirectorKmpAppointment(tenant_id=home.id, person_id=p.id, entity_id=ent, designation="Director",
                                          appointment_date=date(2024, 1, 1)))
            ids[key] = p.id
        for key, home, ent, form in (("filing", firm, ids["company"], "INC-22"), ("dir12", firm, ids["company"], "DIR-12"),
                                     ("foreign_filing", other, ids["foreign"], "INC-22")):
            f = FilingRecord(tenant_id=home.id, entity_id=ent, filing_category="EVENT", form_code=form,
                             filing_status="DRAFT", event_date=date(2026, 10, 1))
            db.add(f)
            db.flush()
            ids[key] = f.id
        for key, home, scopes in (("client", firm, ["integration.read"]), ("noscope_client", firm, []),
                                  ("other_client", other, ["integration.read"])):
            c = IntegrationServiceClient(tenant_id=home.id, client_id=f"prc_{key}", name=key, secret_hash="x",
                                         scopes_json=json.dumps(scopes))
            db.add(c)
            ids[key] = c
        ids.update(tenant=firm.id, other_tenant=other.id)
        db.commit()

    def override_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    keys = ";".join([f"pracagent:{hash_key(AGENT_KEY)}:events", f"pracbrowser:{hash_key(BROWSER_KEY)}:events",
                     f"pracmdocr:{hash_key(OCR_KEY)}:events", f"prachub:{hash_key(HUB_KEY)}:events",
                     f"pracagent2:{hash_key(NOSCOPE_KEY)}:portal"])
    for k, v in {"hub_url": "", "pracauth_tenant_id": FIRM, "pracauth_tenant": "", "pracauth_default_org": "firm",
                 "service_keys": keys, "pracai_url": "http://pracai.test", "pracai_service_key": PRACAI_KEY}.items():
        monkeypatch.setattr(settings, k, v)
    fake = FakePracAI()
    vault.set_transport(httpx.MockTransport(fake.handle))
    http = TestClient(app, raise_server_exceptions=True)

    def token(client="client", scopes=("integration.read",)):
        c = ids[client]
        return create_service_token(c.client_id, c.tenant_id, list(scopes), 300)

    def get(path, client="client", **kw):
        return http.get(API + path, headers={"Authorization": f"Bearer {token(client)}"}, **kw)

    def post_event(body, key=AGENT_KEY, tenant=FIRM):
        h = {"X-Prac-Service-Key": key} if key else {}
        if tenant:
            h["X-Prac-Tenant"] = tenant
        return http.post("/api/events/pracsi", json=body, headers=h)

    class W:
        pass

    w = W()
    w.ids, w.sessions, w.get, w.post_event, w.vault, w.token, w.http = ids, sessions, get, post_event, fake, token, http
    try:
        yield w
    finally:
        vault.set_transport(None)
        app.dependency_overrides.pop(get_db, None)


def raw_values_absent(response):
    text = response.text
    for raw in (PAN, PAN_OTHER, "AABCW1234A", MOBILE, EMAIL, DOB.isoformat()):
        assert raw not in text, f"raw personal value leaked: {raw[:2]}..."


# ---- fill-data ---------------------------------------------------------------------------------------------------

def test_filing_fill_data_happy_path(world):
    r = world.get(f"/filings/{world.ids['filing']}/fill-data", params={"form_code": "INC-22"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["form_code"] == "INC-22" and body["form_version"] == "2026.1" and body["definition_source"] == "repository"
    f = body["fields"]
    assert f["entities.cin"] == CIN and f["entities.legal_name"] == "Company Widgets Private Limited"
    assert f["entities.email"] == "office@widgets.example.test"
    assert f["company_office_history.line1"] == "3 Mock Lane" and f["company_office_history.postal_code"] == "500081"
    assert f["filing_register.event_date"] == "2026-10-01"
    assert {a["attachment_code"] for a in body["attachments"]} >= {"PROOF_OF_OFFICE", "UTILITY_BILL"}
    assert all(a["present"] is False for a in body["attachments"])
    assert body["subject"]["kind"] == "company" and body["subject"]["filing_id"] == str(world.ids["filing"])
    assert {x["binding_path"] for x in body["unresolved"]} == set()  # INC-22 binds only entity paths
    assert next(x for x in body["form_fields"] if x["field_key"] == "company.cin")["resolved"] is True
    with world.sessions() as db:
        audit = db.scalars(select(SecurityAuditEvent).where(SecurityAuditEvent.event_type == "INTEGRATION_FILL_DATA_READ")).all()
        assert len(audit) == 1 and "U72900" not in (audit[0].after_json or "")


def test_form_code_mismatch_is_409(world):
    r = world.get(f"/filings/{world.ids['filing']}/fill-data", params={"form_code": "AOC-4"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "form_code_mismatch"


def test_director_fill_data_tokenises_pii(world):
    r = world.get(f"/directors/{world.ids['director']}/fill-data", params={"form_code": "DIR-3-KYC"})
    assert r.status_code == 200, r.text
    body = r.json()
    raw_values_absent(r)
    f = body["fields"]
    assert body["data_class"] == "personal_sensitive" and body["form_version"] is None
    assert f["director_kmp_people.din"] == "00000101" and f["director_kmp_people.name"] == "Asha Demo Rao"
    for path, kind in (("director_kmp_people.pan", "pan"), ("director_kmp_people.date_of_birth", "date_of_birth"),
                       ("director_kmp_people.phone", "phone"), ("director_kmp_people.email", "email")):
        assert f[path]["token"].startswith("pii:") and f[path]["kind"] == kind and f[path]["mask"]
    sent = world.vault.calls[0]
    assert sent["tenant"] == FIRM and {i["kind"] for i in sent["items"]} == {"pan", "date_of_birth", "phone", "email"}
    # second read: pracAI is idempotent and PracROC's cache answers without a call
    again = world.get(f"/directors/{world.ids['director']}/fill-data")
    assert again.json()["fields"]["director_kmp_people.pan"]["token"] == f["director_kmp_people.pan"]["token"]
    assert len(world.vault.calls) == 1


def test_filing_with_director_and_full_name_alias(world):
    r = world.get(f"/filings/{world.ids['dir12']}/fill-data", params={"director_id": str(world.ids["director"])})
    assert r.status_code == 200, r.text
    raw_values_absent(r)
    f = r.json()["fields"]
    assert f["director_kmp_people.name"] == "Asha Demo Rao"  # DIR-12 2026.2 binds the real column
    assert f["director_kmp_people.pan"]["token"].startswith("pii:")
    no_director = world.get(f"/filings/{world.ids['dir12']}/fill-data").json()
    assert {"binding_path": "director_kmp_people.din", "reason": "director_not_selected"} in no_director["unresolved"]


def test_vault_down_withholds_never_raw(world):
    world.vault.down = True
    r = world.get(f"/directors/{world.ids['director']}/fill-data")
    assert r.status_code == 200
    raw_values_absent(r)
    f = r.json()["fields"]
    assert f["director_kmp_people.pan"] == {"withheld": "vault_unavailable", "kind": "pan"}
    assert f["director_kmp_people.din"] == "00000101"


def test_vault_not_configured_withholds(world, monkeypatch):
    monkeypatch.setattr(settings, "pracai_url", "")
    r = world.get(f"/directors/{world.ids['director']}/fill-data")
    raw_values_absent(r)
    assert r.json()["fields"]["director_kmp_people.email"]["withheld"] == "vault_unavailable"
    assert world.vault.calls == []


def test_one_invalid_value_withholds_only_that_field(world):
    world.vault.reject_kinds = {"phone"}
    f = world.get(f"/directors/{world.ids['director']}/fill-data").json()["fields"]
    assert f["director_kmp_people.phone"] == {"withheld": "invalid_identifier", "kind": "phone"}
    assert f["director_kmp_people.pan"]["token"].startswith("pii:")


def test_unmapped_tenant_withholds(world, monkeypatch):
    monkeypatch.setattr(settings, "pracauth_tenant_id", "")
    f = world.get(f"/directors/{world.ids['director']}/fill-data").json()["fields"]
    assert f["director_kmp_people.pan"]["withheld"] == "tenant_not_mapped"


def test_tenant_isolation(world):
    for path in (f"/filings/{world.ids['foreign_filing']}/fill-data", f"/directors/{world.ids['foreign_director']}/fill-data",
                 f"/entities/{world.ids['foreign']}/fill-data"):
        assert world.get(path).status_code == 404, path
    # the other tenant's client sees its own rows only, and its tenant is not the mapped firm: PII withheld
    r = world.get(f"/directors/{world.ids['foreign_director']}/fill-data", client="other_client")
    assert r.status_code == 200 and r.json()["fields"]["director_kmp_people.pan"]["withheld"] == "tenant_not_mapped"
    raw_values_absent(r)
    assert world.get(f"/filings/{world.ids['filing']}/fill-data", client="other_client").status_code == 404
    found = world.get("/entities/search", params={"q": "Widgets"}).json()["items"]
    assert [x["id"] for x in found] == [str(world.ids["company"])]


def test_search_by_id_and_kind(world):
    items = world.get("/entities/search", params={"q": str(world.ids["director"]), "kind": "director"}).json()["items"]
    assert items == [{"kind": "director", "id": str(world.ids["director"]), "party_id": None, "name": "Asha Demo Rao",
                      "identifier": "DIN 00000101"}]


def test_fill_data_needs_service_token_and_scope(world):
    assert world.http.get(f"{API}/filings/{world.ids['filing']}/fill-data").status_code == 401
    assert world.get(f"/filings/{world.ids['filing']}/fill-data", client="noscope_client").status_code == 403


def test_entity_fill_data(world):
    r = world.get(f"/entities/{world.ids['company']}/fill-data", params={"form_code": "INC-22"})
    assert r.status_code == 200
    assert r.json()["fields"]["entities.cin"] == CIN and r.json()["data_class"] == "client_confidential"


# ---- results webhook ------------------------------------------------------------------------------------------------

def run_completed(world, event_id=None, srn="AB1234567", **results):
    return {"event_id": event_id or str(uuid.uuid4()), "occurred_at": "2026-10-30T09:12:44Z", "app_key": "pracagent",
            "type": "run.completed", "run": {"id": "11111111-1111-4111-8111-111111111111", "run_no": "PA/2026-27/00017",
                                              "status": "completed_with_manual_steps"},
            "source_ref": {"filing_id": str(world.ids["filing"])}, "form_code": "INC-22", "portal": "mca",
            "results": {"srn": srn, "challan_no": "CH0001", "amount_paid": "600.00", "ack_no": None, **results},
            "files": [{"artifact_id": str(uuid.uuid4()), "kind": "acknowledgement", "sha256": "ab" * 32}]}


def refs(world):
    with world.sessions() as db:
        return list(db.scalars(select(FilingReference).where(FilingReference.filing_id == world.ids["filing"])).all())


def test_receiver_auth(world):
    body = run_completed(world)
    assert world.post_event(body, key=None).status_code == 401
    assert world.post_event(body, key="psk_wrong").status_code == 401
    r = world.post_event(body, key=NOSCOPE_KEY)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "scope_denied"
    r = world.post_event(body, key=HUB_KEY)  # events scope, but PracHub is not a pracSI sender
    assert r.status_code == 403 and r.json()["detail"]["code"] == "sender_not_allowed"
    r = world.post_event(body, tenant="another-firm")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "tenant_mismatch"
    assert world.post_event({"type": "run.completed"}).status_code == 422
    assert refs(world) == []


def test_run_completed_creates_reference_and_is_idempotent(world):
    body = run_completed(world)
    r = world.post_event(body)
    assert r.status_code == 202, r.text
    assert r.json()["outcome"] == "reference_created" and r.json()["duplicate"] is False
    again = world.post_event(body)
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert again.json()["filing_reference_id"] == r.json()["filing_reference_id"]
    rows = refs(world)
    assert len(rows) == 1
    ref = rows[0]
    assert (ref.srn, ref.challan_number, str(ref.amount_paid), ref.payment_status) == ("AB1234567", "CH0001", "600.00", "PAID")
    assert ref.portal_reference == "pracagent:run:11111111-1111-4111-8111-111111111111"
    with world.sessions() as db:
        filing = db.get(FilingRecord, world.ids["filing"])
        assert filing.srn == "AB1234567" and filing.challan_number == "CH0001"
        assert filing.filing_status == "DRAFT"  # HARD RULE 3: evidence only, the filing's own status is untouched
        assert db.scalars(select(PracsiInboundEvent)).all()[0].outcome == "reference_created"
        assert len(db.scalars(select(PracsiInboundEvent)).all()) == 1
        assert db.scalars(select(FilingReferenceHistory)).all()[0].event_type == "PRACSI_REFERENCE_CREATED"
        assert db.scalars(select(SecurityAuditEvent).where(
            SecurityAuditEvent.event_type == "FILING_REFERENCE_RECORDED_BY_SERVICE")).first() is not None
        outbox = db.scalars(select(IntegrationOutboxEvent)).all()
        assert outbox and all(o.tenant_id == world.ids["tenant"] for o in outbox)


def test_upsert_fills_gaps_and_never_overwrites_evidence(world):
    world.post_event(run_completed(world, challan_no=None, amount_paid=None))
    r = world.post_event(run_completed(world, ack_no="ACK-77"))  # same run, later event: adds challan, ack, amount
    assert r.json()["outcome"] == "reference_updated"
    r = world.post_event(run_completed(world, srn="ZZ9999999"))  # same run, different SRN: conflict, kept
    assert r.status_code == 202 and r.json()["outcome"] == "evidence_conflict"
    rows = refs(world)
    assert len(rows) == 1
    assert (rows[0].srn, rows[0].challan_number, rows[0].acknowledgement_number) == ("AB1234567", "CH0001", "ACK-77")


def test_existing_empty_reference_is_filled(world):
    with world.sessions() as db:
        db.add(FilingReference(tenant_id=world.ids["tenant"], filing_id=world.ids["filing"]))
        db.commit()
    assert world.post_event(run_completed(world)).json()["outcome"] == "reference_updated"
    assert len(refs(world)) == 1 and refs(world)[0].srn == "AB1234567"


def test_foreign_filing_is_not_touched(world):
    body = run_completed(world)
    body["source_ref"] = {"filing_id": str(world.ids["foreign_filing"])}
    r = world.post_event(body)
    assert r.status_code == 202 and r.json()["outcome"] == "filing_not_found"
    with world.sessions() as db:
        assert db.scalars(select(FilingReference)).all() == []


def test_pracbrowser_srn_status_updates_reference(world):
    world.post_event(run_completed(world))
    body = {"event_id": str(uuid.uuid4()), "source": "pracbrowser", "type": "job.done", "occurred_at": "2026-10-31T10:00:00Z",
            "job": {"id": str(uuid.uuid4()), "job_no": "BR/2026-27/00042", "job_type": "mca.srn_status",
                    "source_ref": f"filing:{world.ids['filing']}", "status": "done",
                    "result": {"srn": "AB1234567", "status": "Approved", "status_date": "2026-10-28"}}}
    r = world.post_event(body, key=BROWSER_KEY)
    assert r.status_code == 202 and r.json()["outcome"] == "reference_updated"
    ref = refs(world)[0]
    assert (ref.approval_status, ref.filing_status, ref.response_code) == ("APPROVED", "APPROVED", "Approved")
    with world.sessions() as db:
        assert db.get(FilingRecord, world.ids["filing"]).filing_status == "DRAFT"


def test_other_events_are_recorded_with_202(world):
    master = {"event_id": "e-1", "type": "job.done", "job": {"id": "j1", "job_type": "mca.company_master",
                                                             "result": {"cin": CIN, "director_pan": PAN}}}
    assert world.post_event(master, key=BROWSER_KEY).json()["outcome"] == "recorded"
    ocr = {"event_id": "e-2", "event": "ocr.job.completed", "tenant_id": FIRM, "job_id": "o1", "status": "completed",
           "result": {"text": f"PAN {PAN}"}}
    r = world.post_event(ocr, key=OCR_KEY, tenant=None)  # pracMDOCR names the firm in the body
    assert r.status_code == 202 and r.json()["outcome"] == "recorded"
    assert world.post_event({"event_id": "e-3", "type": "something.new"}).status_code == 202
    with world.sessions() as db:
        stored = json.dumps([e.payload_json for e in db.scalars(select(PracsiInboundEvent)).all()])
    assert PAN not in stored  # identity numbers are redacted in stored payloads
    assert refs(world) == []


def test_full_name_alias_still_resolves_for_definitions_imported_as_2026_1():
    from app.services.fill_data.bindings import CATALOGUE

    alias = CATALOGUE["director_kmp_people.full_name"]
    assert alias.get(type("P", (), {"name": "Asha Demo Rao"})()) == "Asha Demo Rao"
