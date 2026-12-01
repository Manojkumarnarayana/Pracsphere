"""Shared SQLite world for the PR-067 (fresher-ready workflow) tests: one tenant, one admin, one company."""

import uuid

from fastapi import Header
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user, get_db
from app.main import app
from app.models.base import Base
from app.models.entity import Entity
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User

DUMMY_NAME = "ZZZ DEMO QA 01NOV2026 PRIVATE LIMITED"


class World:
    pass


def make_world(**entity_values):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    ids = {}
    with sessions() as db:
        tenant = Tenant(name="Firm", slug="firm")
        db.add(tenant)
        db.flush()
        user = User(email="admin@example.test", full_name="Admin", password_hash="x")
        db.add(user)
        db.flush()
        db.add(TenantMembership(tenant_id=tenant.id, user_id=user.id, role="admin", is_active=True))
        values = {"entity_code": "ENT-00010", "legal_name": DUMMY_NAME, "entity_type": "COMPANY"} | entity_values
        entity = Entity(tenant_id=tenant.id, **values)
        db.add(entity)
        db.flush()
        ids.update(tenant=tenant.id, user=user.id, entity=entity.id)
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

    def call(method, path, **kwargs):
        headers = {"X-Test-User": str(ids["user"]), "X-Tenant-ID": str(ids["tenant"])}
        return http.request(method, "/api/v1" + path, headers=headers, **kwargs)

    w = World()
    w.ids, w.sessions, w.call, w.engine = ids, sessions, call, engine
    w.entity_path = f"/entities/{ids['entity']}"
    return w


def close_world():
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
