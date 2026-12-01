"""gap1 P1-02: a won deal is handed to PracHub as a draft engagement (contract 10, Lifecycle).

Throw-away SQLite file per test; PracHub is an in-process fake (httpx.MockTransport) that is idempotent on the deal
(source_id) like the real POST /api/lifecycle/deal-won. Nothing leaves the process. All names are fictional."""
from __future__ import annotations

import asyncio
import json
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

import app.main  # noqa: F401  (registers every model)
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.core.config import settings
from app.crm.leads.models import Lead, LeadSource
from app.crm.organizations.models import Organization
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.platform import hub_client, lifecycle
from app.platform.models import EngagementHandoff, PlatformAuditEvent, PlatformOutboxEvent
from app.rbac.models import Permission, Role
from app.sales.pipeline.models import Opportunity, SalesPipeline, SalesPipelineStage

P1, P2, P3 = (str(uuid.uuid4()) for _ in range(3))
GSTIN_B = "36AABCU9999Q1Z5"


class FakeHub:
    """PracHub party master + lifecycle. deal-won is idempotent on (source_app, source_type, source_id)."""

    def __init__(self) -> None:
        self.parties = {
            P1: {"id": P1, "display_name": "UAT Alpha Traders", "entity_type": "company", "status": "active"},
            P2: {"id": P2, "display_name": "UAT Beta Services", "entity_type": "company", "status": "active",
                 "gstin": GSTIN_B},
            P3: {"id": P3, "display_name": "UAT Alpha (old)", "entity_type": "company", "status": "merged",
                 "merged_into_id": P1},
        }
        self.engagements: dict[tuple, dict] = {}
        self.deal_bodies: list[dict] = []
        self.requests: list[httpx.Request] = []
        self.down = False
        self.reject = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.down:
            raise httpx.ConnectError("hub down")
        if request.headers.get("X-Prac-Tenant") != "firm-1" or request.headers.get("X-Prac-Service-Key") != "hub-key":
            return httpx.Response(401, json={"detail": {"code": "unauthorized", "message": "bad key"}})
        path = request.url.path
        if path == "/api/lifecycle/deal-won" and request.method == "POST":
            body = json.loads(request.content)
            self.deal_bodies.append(body)
            if self.reject:
                return httpx.Response(422, json={"detail": {"code": "unknown_party", "message": "Party not found"}})
            key = (body["source_app"], body["source_type"], body["source_id"])
            if key in self.engagements:
                return httpx.Response(200, json={**self.engagements[key], "created": False})
            n = len(self.engagements) + 1
            eid = str(uuid.uuid4())
            self.engagements[key] = {"engagement_id": eid, "reference": f"ENG-2026-{n:04d}", "status": "draft",
                                     "link_id": str(uuid.uuid4()), "engagement_url": f"http://hub.test/engagements/{eid}",
                                     "unmatched_services": []}
            return httpx.Response(201, json={**self.engagements[key], "created": True})
        if path == "/api/parties/lookup":
            t, v = request.url.params.get("id_type"), request.url.params.get("value")
            for p in self.parties.values():
                if t == "GSTIN" and v == p.get("gstin"):
                    return httpx.Response(200, json=p)
            return httpx.Response(404, json={"detail": {"code": "not_found"}})
        if path.startswith("/api/parties/"):
            p = self.parties.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=p) if p else httpx.Response(404, json={"detail": {"code": "not_found"}})
        return httpx.Response(500)


@pytest.fixture(scope="module")
def schema_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("schema") / "empty.db"
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    engine.dispose()
    return path


@pytest.fixture()
def env(tmp_path, monkeypatch, schema_file):
    path = tmp_path / "praclead.db"
    shutil.copyfile(schema_file, path)
    engine = create_engine(f"sqlite:///{path}")
    async_engine = create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool)
    sessions = async_sessionmaker(async_engine, expire_on_commit=False, autoflush=False)
    with Session(engine) as db:
        user = User(email="uat.sales@example.test", full_name="UAT Sales", password_hash="!", is_active=True,
                    is_superuser=True)
        db.add(user)
        db.add(LeadSource(code="referral", name="Referral", category="other", is_system=False, is_active=True))
        pipe = SalesPipeline(code="default", name="Default", is_default=True, is_active=True)
        db.add(pipe)
        db.flush()
        stages = {
            "open": SalesPipelineStage(pipeline_id=pipe.id, code="proposal", name="Proposal", position=1, probability=50),
            "won": SalesPipelineStage(pipeline_id=pipe.id, code="won", name="Won", position=2, probability=100,
                                      is_closed=True, is_won=True),
            "lost": SalesPipelineStage(pipeline_id=pipe.id, code="lost", name="Lost", position=3, probability=0,
                                       is_closed=True, is_lost=True),
        }
        db.add_all(stages.values())
        db.commit()
        db.refresh(user)
        db.expunge(user)
        ids = {"pipeline": str(pipe.id), **{k: str(s.id) for k, s in stages.items()}}

    async def override_db():
        async with sessions() as session:
            yield session

    hub = FakeHub()
    hub_client.set_transport(httpx.MockTransport(hub))
    for k, v in {"hub_url": "http://hub.test", "hub_service_key": "hub-key", "pracauth_tenant_id": "firm-1",
                 "web_url": "http://lead.test", "auth_mode": "local"}.items():
        monkeypatch.setattr(settings, k, v)
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as http:
        yield http, hub, engine, sessions, ids
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
    hub_client.set_transport(None)
    engine.dispose()


def _lead(engine, *, party_id=None, org_id=None, service="GST registration"):
    with Session(engine) as db:
        src = db.scalars(select(LeadSource).where(LeadSource.code == "referral")).one()
        lead = Lead(first_name="Uat", last_name="Lead", company_name="UAT Company", source_id=src.id,
                    service_interest=service, party_id=party_id,
                    converted_organization_id=uuid.UUID(org_id) if org_id else None)
        db.add(lead)
        db.commit()
        return str(lead.id)


def _org(engine, **kw):
    with Session(engine) as db:
        org = Organization(name="UAT Org", **kw)
        db.add(org)
        db.commit()
        return str(org.id)


def _deal(http, ids, *, lead_id=None, org_id=None, stage="open", revenue=25000):
    r = http.post("/api/v1/sales/opportunities", json={
        "name": "UAT-GAP1-P1-02 Deal", "pipeline_id": ids["pipeline"], "stage_id": ids[stage],
        "lead_id": lead_id, "organization_id": org_id, "expected_revenue": revenue})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _move(http, deal_id, stage_id, **kw):
    r = http.post(f"/api/v1/sales/opportunities/{deal_id}/move-stage", json={"stage_id": stage_id, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def _handoff(http, deal_id):
    r = http.get(f"/api/v1/sales/opportunities/{deal_id}/engagement")
    assert r.status_code == 200, r.text
    return r.json()


def test_won_deal_is_handed_off_with_party_service_and_fee(env):
    http, hub, engine, _, ids = env
    deal = _deal(http, ids, lead_id=_lead(engine, party_id=P1))
    assert _handoff(http, deal)["status"] == "none"
    assert _move(http, deal, ids["won"])["status"] == "won"
    h = _handoff(http, deal)
    eng = next(iter(hub.engagements.values()))
    assert h["status"] == "sent" and h["engagement_id"] == eng["engagement_id"]
    assert h["engagement_reference"] == "ENG-2026-0001" and h["engagement_url"] == eng["engagement_url"]
    assert h["party_id"] == P1 and h["attempts"] == 1 and h["last_error"] is None and h["deal_status"] == "won"
    assert len(hub.deal_bodies) == 1
    body = hub.deal_bodies[0]
    assert body["source_app"] == "praclead" and body["source_type"] == "opportunity" and body["source_id"] == deal
    assert body["party_id"] == P1 and body["service_hint"] == "GST registration"
    assert Decimal(body["fee_amount"]) == Decimal("25000") and body["title"] == body["label"] == "UAT-GAP1-P1-02 Deal"
    assert body["url"] == f"http://lead.test/sales/opportunities/{deal}"
    with Session(engine) as db:
        acts = [a.action for a in db.scalars(select(PlatformAuditEvent)).all()]
        assert "opportunity.won" in acts and "opportunity.engagement_handed_off" in acts


def test_replay_returns_same_engagement_never_a_second_one(env):
    http, hub, engine, _, ids = env
    deal = _deal(http, ids, lead_id=_lead(engine, party_id=P1))
    _move(http, deal, ids["won"])
    first = _handoff(http, deal)["engagement_id"]
    r = http.post(f"/api/v1/sales/opportunities/{deal}/engagement")  # Send again
    assert r.status_code == 200 and r.json()["engagement_id"] == first and r.json()["status"] == "sent"
    _move(http, deal, ids["open"])
    assert http.post(f"/api/v1/sales/opportunities/{deal}/engagement").json()["detail"]["code"] == "deal_not_won"
    _move(http, deal, ids["won"])
    h = _handoff(http, deal)
    assert h["status"] == "sent" and h["engagement_id"] == first
    assert http.post(f"/api/v1/sales/opportunities/{deal}/engagement").json()["engagement_id"] == first
    assert len(hub.engagements) == 1 and len(hub.deal_bodies) == 3
    with Session(engine) as db:
        assert len(db.scalars(select(EngagementHandoff)).all()) == 1


def test_no_party_and_no_identifier_match_needs_party_without_a_call(env):
    http, hub, engine, _, ids = env
    lead = _lead(engine, org_id=_org(engine, gstin="36AAAAA0000A1Z0"))
    deal = _deal(http, ids, lead_id=lead)
    _move(http, deal, ids["won"])
    h = _handoff(http, deal)
    assert h["status"] == "needs_party" and "Link or create the party on the lead" in h["last_error"]
    assert h["next_attempt_at"] is None and hub.deal_bodies == [] and hub.engagements == {}
    assert not [x for x in hub.requests if x.method == "POST"]  # nothing created in PracHub
    with Session(engine) as db:  # the person links the party on the lead, then presses Send again
        db.get(Lead, uuid.UUID(lead)).party_id = P1
        db.commit()
    r = http.post(f"/api/v1/sales/opportunities/{deal}/engagement")
    assert r.status_code == 200 and r.json()["status"] == "sent" and r.json()["party_id"] == P1


def test_identifier_match_links_the_lead_then_sends(env):
    http, hub, engine, _, ids = env
    lead = _lead(engine, org_id=_org(engine, gstin=GSTIN_B))
    deal = _deal(http, ids, lead_id=lead)
    _move(http, deal, ids["won"])
    h = _handoff(http, deal)
    assert h["status"] == "sent" and h["party_id"] == P2 and hub.deal_bodies[0]["party_id"] == P2
    with Session(engine) as db:
        row = db.get(Lead, uuid.UUID(lead))
        assert row.party_id == P2 and row.party_name == "UAT Beta Services" and row.party_linked_at is not None
    # a lead on a merged party is re-pointed to the survivor and the survivor is sent
    lead2 = _lead(engine, party_id=P3)
    deal2 = _deal(http, ids, lead_id=lead2)
    _move(http, deal2, ids["won"])
    assert _handoff(http, deal2)["party_id"] == P1 and hub.deal_bodies[-1]["party_id"] == P1
    with Session(engine) as db:
        assert db.get(Lead, uuid.UUID(lead2)).party_id == P1


def test_hub_down_fails_visibly_then_worker_sends(env):
    http, hub, engine, sessions, ids = env
    deal = _deal(http, ids, lead_id=_lead(engine, party_id=P1))
    hub.down = True
    assert _move(http, deal, ids["won"])["status"] == "won"  # the stage move itself never fails
    h = _handoff(http, deal)
    assert h["status"] == "failed" and h["last_error"].startswith("hub_unavailable:") and h["attempts"] == 1
    assert h["next_attempt_at"] is not None and "hub-key" not in h["last_error"]
    hub.down = False

    async def worker():
        async with sessions() as db:
            return await lifecycle.send_pending(db)

    assert asyncio.run(worker())["sent"] == 0  # not due yet (backoff)
    with Session(engine) as db:
        row = db.scalars(select(EngagementHandoff)).one()
        row.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert asyncio.run(worker())["sent"] == 1
    h = _handoff(http, deal)
    assert h["status"] == "sent" and h["attempts"] == 2 and h["last_error"] is None
    # a rejection is kept with its code and message
    hub.reject = True
    deal2 = _deal(http, ids, lead_id=_lead(engine, party_id=P1))
    _move(http, deal2, ids["won"])
    assert _handoff(http, deal2)["last_error"] == "unknown_party: Party not found"


def test_lost_or_open_deal_has_no_handoff_and_create_in_won_stage_hands_off(env):
    http, hub, engine, _, ids = env
    deal = _deal(http, ids, lead_id=_lead(engine, party_id=P1))
    _move(http, deal, ids["lost"], lost_reason="Budget")
    assert _handoff(http, deal)["status"] == "none" and hub.deal_bodies == []
    with Session(engine) as db:
        assert db.scalars(select(EngagementHandoff)).all() == []
    won = _deal(http, ids, lead_id=_lead(engine, party_id=P1), stage="won")
    assert _handoff(http, won)["status"] == "sent" and len(hub.engagements) == 1
    with Session(engine) as db:
        assert db.get(Opportunity, uuid.UUID(won)).won_at is not None
        evs = [e.payload for e in db.scalars(select(PlatformOutboxEvent)).all()
               if e.payload["action"] == "opportunity.won"]
        assert len(evs) == 1 and evs[0]["entity"]["id"] == won and evs[0]["party_id"] == P1


def test_viewer_can_read_but_not_send(env):
    http, hub, engine, _, ids = env
    deal = _deal(http, ids, lead_id=_lead(engine, party_id=P1), stage="won")
    viewer = User(email="uat.viewer@example.test", full_name="UAT Viewer", password_hash="!", is_active=True,
                  is_superuser=False, roles=[Role(code="v", name="v", permissions=[Permission(code="sales.view",
                                                                                            name="sales.view")])])
    app.dependency_overrides[get_current_user] = lambda: viewer
    assert http.get(f"/api/v1/sales/opportunities/{deal}/engagement").json()["status"] == "sent"
    assert http.post(f"/api/v1/sales/opportunities/{deal}/engagement").status_code == 403
    assert len(hub.deal_bodies) == 1
