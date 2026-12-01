import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "scripts" / "audit"
API = ROOT / "backend" / "app" / "api" / "v1"
MIGRATIONS = ROOT / "backend" / "migrations" / "versions"

if str(AUDIT) not in sys.path:
    sys.path.insert(0, str(AUDIT))

import audit_rules  # noqa: E402


def read(path):
    return path.read_text(encoding="utf-8-sig")


# --- tenant-context exemptions -------------------------------------------


def test_only_pre_tenant_and_service_modules_are_exempt():
    assert set(audit_rules.TENANT_CONTEXT_EXEMPTIONS) == {
        "health.py",
        "auth.py",
        "tenants.py",
        "integration_api.py",
    }

    for exemption in audit_rules.TENANT_CONTEXT_EXEMPTIONS.values():
        assert exemption["reason"]
        assert exemption["control"] in {"NO_TENANT_DATA", "USER_SCOPED", "SERVICE_SCOPED"}

    assert audit_rules.TENANT_CONTEXT_EXEMPTIONS["integration_api.py"]["control"] == "SERVICE_SCOPED"
    assert audit_rules.TENANT_CONTEXT_EXEMPTIONS["integration_api.py"]["public_routes"] == {"token"}


def test_tenant_data_modules_have_no_exemption():
    for name in ["clients.py", "filings.py", "rbac.py", "documents.py"]:
        assert audit_rules.tenant_context_exemption(name) is None


def test_exempt_modules_meet_their_replacement_control():
    for name in audit_rules.TENANT_CONTEXT_EXEMPTIONS:
        violations = audit_rules.tenant_context_violations(
            name,
            read(API / name),
        )

        assert violations == [], (name, violations)


def test_every_other_route_module_resolves_tenant_context():
    for path in sorted(API.glob("*.py")):
        text = read(path)

        if "@router." not in text:
            continue

        if audit_rules.tenant_context_exemption(path.name):
            continue

        assert "get_tenant_context" in text, path.name


def test_health_exemption_allows_a_database_connectivity_probe():
    text = '''
from fastapi import APIRouter, Depends
from sqlalchemy import text
from app.api.deps import get_db

router = APIRouter()


@router.get("/health/ready")
def readiness(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready"}
'''

    assert audit_rules.tenant_context_violations("health.py", text) == []


def test_health_exemption_fails_when_module_can_reach_tenant_data():
    text = '''
from fastapi import APIRouter, Depends
from sqlalchemy import select
from app.api.deps import get_db
from app.models.tenant import Tenant

router = APIRouter()


@router.get("/health")
def health(db=Depends(get_db)):
    return {"tenants": len(db.execute(select(Tenant)).scalars().all())}
'''

    violations = audit_rules.tenant_context_violations("health.py", text)

    assert any("app.models.tenant" in item for item in violations)
    assert any("select(" in item for item in violations)


def test_exemption_controls_cover_routes_on_secondary_routers():
    text = '''
from fastapi import APIRouter, Depends

router = APIRouter()
admin_router = APIRouter()


@admin_router.get("/all")
def list_every_tenant(db=Depends(get_db)):
    return []
'''

    violations = audit_rules.tenant_context_violations("tenants.py", text)

    assert len(violations) == 1
    assert "list_every_tenant" in violations[0]


def test_auth_exemption_fails_for_undeclared_unauthenticated_route():
    text = '''
from fastapi import APIRouter, Depends

router = APIRouter()


@router.post("/login")
def login(db=Depends(get_db)):
    return {}


@router.get("/sessions")
def list_sessions(db=Depends(get_db)):
    return []


@router.get("/me")
def me(current_user=Depends(get_current_user)):
    return current_user
'''

    violations = audit_rules.tenant_context_violations("auth.py", text)

    assert len(violations) == 1
    assert "list_sessions" in violations[0]


def test_tenants_exemption_fails_without_authentication():
    text = '''
from fastapi import APIRouter, Depends

router = APIRouter()


@router.get("")
def list_tenants(db=Depends(get_db)):
    return []
'''

    violations = audit_rules.tenant_context_violations("tenants.py", text)

    assert len(violations) == 1
    assert "get_current_user" in violations[0]


def test_tenants_exemption_fails_without_membership_check():
    text = '''
from fastapi import APIRouter, Depends

router = APIRouter()


@router.get("/{tenant_id}/members")
def list_members(
    tenant_id,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    return db.execute(select(TenantMembership)).scalars().all()
'''

    violations = audit_rules.tenant_context_violations("tenants.py", text)

    assert len(violations) == 1
    assert "get_membership" in violations[0]


SERVICE_MODULE = '''
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/integration")


@router.post("/oauth/token")
async def token(request, db=Depends(get_db)):
    return {}


@router.get("/records/{record_type}/{record_id}")
def get_record(record_type, record_id, db=Depends(get_db), context=Depends(get_service_context)):
    require_scope(context, "integration.read")
    return {}
'''


def test_service_exemption_accepts_scoped_service_routes():
    assert audit_rules.tenant_context_violations("integration_api.py", SERVICE_MODULE) == []


def test_service_exemption_fails_without_service_context():
    text = SERVICE_MODULE + '''

@router.get("/changes")
def list_changes(db=Depends(get_db)):
    return {}
'''

    violations = audit_rules.tenant_context_violations("integration_api.py", text)

    assert any("list_changes" in item and "get_service_context" in item for item in violations)
    assert any("list_changes" in item and "require_scope" in item for item in violations)


def test_service_exemption_fails_without_scope_check():
    text = SERVICE_MODULE + '''

@router.get("/changes")
def list_changes(db=Depends(get_db), context=Depends(get_service_context)):
    return {}
'''

    violations = audit_rules.tenant_context_violations("integration_api.py", text)

    assert len(violations) == 1
    assert "require_scope" in violations[0]


def test_service_exemption_rejects_tenant_from_request_and_user_auth():
    text = SERVICE_MODULE + '''

@router.get("/changes")
def list_changes(
    tenant_id,
    context=Depends(get_service_context),
    current_user=Depends(get_current_user),
):
    require_scope(context, "integration.read")
    return {}
'''

    violations = audit_rules.tenant_context_violations("integration_api.py", text)

    assert any("tenant_id" in item for item in violations)
    assert any("authenticates a user" in item for item in violations)


# --- owner-scoped (self-service) modules --------------------------------------


OWNED = """
from fastapi import APIRouter, Depends
router = APIRouter()

def own_rows(context):
    return (Row.tenant_id == context.tenant.id, Row.user_id == context.user.id)

@router.post("/{row_id}/done")
def mark(row_id, db=Depends(get_db), context=Depends(get_tenant_context)):
    return db.execute(select(Row).where(*own_rows(context), Row.id == row_id))
"""


def test_owner_scoped_modules_are_the_self_service_ones():
    assert set(audit_rules.OWNER_SCOPED_MODULES) == {"notifications.py", "preferences.py"}


def test_owner_scoped_modules_meet_their_control():
    for name in audit_rules.OWNER_SCOPED_MODULES:
        assert audit_rules.owner_scope_violations(name, read(API / name)) == [], name


def _with_helper(text, monkeypatch):
    monkeypatch.setitem(
        audit_rules.OWNER_SCOPED_MODULES,
        "x.py",
        {"control": "OWNER_SCOPED", "reason": "t", "scope_helper": "own_rows", "owner_fields": ("tenant_id", "user_id")},
    )
    return audit_rules.owner_scope_violations("x.py", text)


def test_owner_scope_accepts_a_route_through_the_helper(monkeypatch):
    assert _with_helper(OWNED, monkeypatch) == []


def test_owner_scope_rejects_a_route_that_skips_the_helper(monkeypatch):
    text = OWNED + """
@router.delete("/{row_id}")
def remove(row_id, db=Depends(get_db), context=Depends(get_tenant_context)):
    return db.execute(delete(Row).where(Row.id == row_id))
"""
    assert any("remove does not scope" in v for v in _with_helper(text, monkeypatch))


def test_owner_scope_rejects_an_owner_id_from_the_request(monkeypatch):
    text = OWNED + """
@router.post("/for/{user_id}")
def for_user(user_id, db=Depends(get_db), context=Depends(get_tenant_context)):
    return db.execute(select(Row).where(*own_rows(context)))
"""
    assert any("for_user takes user_id" in v for v in _with_helper(text, monkeypatch))


def test_owner_scope_rejects_a_helper_missing_an_owner_field(monkeypatch):
    text = OWNED.replace(", Row.user_id == context.user.id", "")
    assert "Scope helper own_rows does not filter on user_id" in _with_helper(text, monkeypatch)


# --- loop queries ---------------------------------------------------------


def test_query_inside_for_body_is_reported():
    text = '''
def list_roles(db):
    roles = db.execute(select(Role)).scalars().all()

    for role in roles:
        codes = db.execute(select(Permission.code)).scalars().all()
'''

    assert audit_rules.loop_queries(text) == [(6, "db.execute(")]


def test_query_inside_comprehension_element_is_reported():
    text = '''
def load(db, ids):
    return [db.get(Role, role_id) for role_id in ids]
'''

    assert audit_rules.loop_queries(text) == [(3, "db.get(")]


def test_query_used_as_the_iterable_is_not_reported():
    text = '''
def effective(db, stmt):
    for row in db.execute(stmt).all():
        print(row)

    return [row.code for row in db.execute(stmt).all()]
'''

    assert audit_rules.loop_queries(text) == []


def test_query_after_a_loop_is_not_reported():
    # The old text rule matched from a setattr loop through to the next
    # function's db.execute and reported it as a query in a loop.
    text = '''
def update(db, row, payload):
    for key, value in payload.items():
        setattr(row, key, value)

    db.commit()
    db.refresh(row)
    return row


def read(db, stmt):
    return db.execute(stmt).scalar_one_or_none()
'''

    assert audit_rules.loop_queries(text) == []


def test_api_modules_issue_no_query_per_loop_iteration():
    for path in sorted(API.glob("*.py")):
        assert audit_rules.loop_queries(read(path)) == [], path.name


# --- migration safety -----------------------------------------------------


def test_drop_column_is_scoped_to_the_migration_function():
    text = '''
def upgrade():
    op.add_column("tenant_memberships", sa.Column("role_id", sa.String()))


def downgrade():
    op.drop_column("tenant_memberships", "role_id")
'''

    assert audit_rules.migration_operations(text, "drop_column", "upgrade") == []
    assert audit_rules.migration_operations(text, "drop_column", "downgrade") == [7]


def test_drop_column_on_upgrade_is_reported():
    text = '''
def upgrade():
    op.drop_column("filings", "srn")


def downgrade():
    op.add_column("filings", sa.Column("srn", sa.String()))
'''

    assert audit_rules.migration_operations(text, "drop_column", "upgrade") == [3]


def test_no_migration_drops_a_column_on_upgrade():
    for path in sorted(MIGRATIONS.glob("*.py")):
        lines = audit_rules.migration_operations(
            read(path),
            "drop_column",
            "upgrade",
        )

        assert lines == [], path.name
