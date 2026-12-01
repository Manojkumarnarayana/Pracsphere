"""Per-user workspace preferences (/me/preferences), against the real app on in-memory SQLite."""

import uuid

import pytest
from fastapi import Header
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user, get_db
from app.main import app
from app.models.base import Base
from app.models.entity import Entity
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User
from app.models.user_preference import UserPreference


@pytest.fixture
def world():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    ids = {}
    with sessions() as db:
        tenant, other = Tenant(name="Firm", slug="firm"), Tenant(name="Other", slug="other")
        db.add_all([tenant, other])
        db.flush()
        for name, home in (("anita", tenant), ("ravi", tenant), ("outsider", other)):
            user = User(email=f"{name}@example.test", full_name=name.title(), password_hash="x")
            db.add(user)
            db.flush()
            db.add(TenantMembership(tenant_id=home.id, user_id=user.id, role="member", is_active=True))
            ids[name] = user.id
        for code, home, key in (("E1", tenant, "company"), ("E2", tenant, "second"), ("X1", other, "foreign")):
            entity = Entity(tenant_id=home.id, entity_code=code, legal_name=f"{code} Private Limited", entity_type="COMPANY")
            db.add(entity)
            db.flush()
            ids[key] = entity.id
        ids.update(tenant=tenant.id, other_tenant=other.id)
        db.commit()

    def override_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    def override_user(x_test_user: str = Header()):
        with sessions() as db:
            return db.get(User, uuid.UUID(x_test_user))

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    http = TestClient(app, raise_server_exceptions=True)

    def call(method, path, who="anita", **kwargs):
        tenant = ids["other_tenant"] if who == "outsider" else ids["tenant"]
        headers = {"X-Test-User": str(ids[who]), "X-Tenant-ID": str(tenant)}
        return http.request(method, "/api/v1/me/preferences" + path, headers=headers, **kwargs)

    class World:
        pass

    w = World()
    w.ids, w.sessions, w.call = ids, sessions, call
    try:
        yield w
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def company_key(entity_id):
    return f"workspace.company.{entity_id}"


def test_focus_mode_round_trip_and_update(world):
    assert world.call("GET", "").json() == {"items": []}

    saved = world.call("PUT", "/workspace.focus_mode", json={"value": True})
    assert saved.status_code == 200, saved.text
    assert saved.json()["value"] is True

    assert world.call("PUT", "/workspace.focus_mode", json={"value": False}).status_code == 200
    items = world.call("GET", "").json()["items"]
    assert [(item["key"], item["value"]) for item in items] == [("workspace.focus_mode", False)]

    # Updating keeps one row per user and key.
    with world.sessions() as db:
        assert len(db.scalars(select(UserPreference)).all()) == 1


def test_company_state_is_saved_and_filtered_by_prefix(world):
    entity = world.ids["company"]
    state = {
        "last_hash": f"#company/{entity}/meetings",
        "tabs": [
            {"hash": f"#company/{entity}/overview", "title": "Overview"},
            {"hash": f"#company/{entity}/open/meetings/{uuid.uuid4()}", "title": "Meeting"},
        ],
    }
    response = world.call("PUT", f"/{company_key(entity)}", json={"value": state})
    assert response.status_code == 200, response.text
    assert world.call("PUT", "/workspace.focus_mode", json={"value": True}).status_code == 200

    items = world.call("GET", "", params={"prefix": "workspace.company."}).json()["items"]
    assert len(items) == 1
    assert items[0]["value"] == state


def test_preferences_are_private_to_the_user(world):
    assert world.call("PUT", "/workspace.focus_mode", json={"value": True}).status_code == 200
    assert world.call("GET", "", who="ravi").json() == {"items": []}
    assert world.call("GET", "", who="outsider").json() == {"items": []}
    # Deleting "the same key" as someone else only touches their own (absent) row.
    assert world.call("DELETE", "/workspace.focus_mode", who="ravi").status_code == 204
    assert len(world.call("GET", "").json()["items"]) == 1


def test_company_of_another_tenant_is_not_found(world):
    foreign = world.ids["foreign"]
    response = world.call("PUT", f"/{company_key(foreign)}", json={"value": {"last_hash": f"#company/{foreign}"}})
    assert response.status_code == 404


@pytest.mark.parametrize(
    "location",
    [
        "#company/{other}/meetings",  # another company
        "#meetings",  # outside the workspace
        "#company/{entity}/meetings?q=Anita Sharma",  # free text (names) in the address
        "javascript:alert(1)",
    ],
)
def test_workspace_locations_must_stay_in_the_same_company(world, location):
    entity, other = world.ids["company"], world.ids["second"]
    value = {"last_hash": location.format(entity=entity, other=other)}
    assert world.call("PUT", f"/{company_key(entity)}", json={"value": value}).status_code == 422


def test_unknown_keys_and_bad_values_are_rejected(world):
    assert world.call("PUT", "/theme", json={"value": "dark"}).status_code == 404
    assert world.call("PUT", "/workspace.company.not-a-uuid", json={"value": {}}).status_code == 404
    assert world.call("PUT", "/workspace.focus_mode", json={"value": "yes"}).status_code == 422
    assert world.call("PUT", "/workspace.focus_mode", json={"value": None}).status_code == 422

    entity = world.ids["company"]
    too_many = {"tabs": [{"hash": f"#company/{entity}/overview", "title": "Overview"}] * 13}
    assert world.call("PUT", f"/{company_key(entity)}", json={"value": too_many}).status_code == 422


def test_recent_companies_drop_unknown_and_duplicate_ids(world):
    company, second, foreign = world.ids["company"], world.ids["second"], world.ids["foreign"]
    value = {"entity_ids": [str(second), str(foreign), str(company), str(second), str(uuid.uuid4())]}
    response = world.call("PUT", "/workspace.recent_companies", json={"value": value})
    assert response.status_code == 200, response.text
    assert response.json()["value"] == {"entity_ids": [str(second), str(company)]}


def test_delete_clears_a_preference(world):
    assert world.call("PUT", "/workspace.focus_mode", json={"value": True}).status_code == 200
    assert world.call("DELETE", "/workspace.focus_mode").status_code == 204
    assert world.call("GET", "").json() == {"items": []}
