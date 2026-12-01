from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "backend" / "app" / "api" / "v1"


def test_critical_backend_modules_exist():
    required = [
        "clients.py",
        "entities.py",
        "compliance.py",
        "filings.py",
        "documents.py",
        "billing.py",
        "reports.py",
        "automation.py",
        "integrations.py",
        "rbac.py",
        "security.py",
        "observability.py",
        "production_readiness.py",
        "release_acceptance.py",
    ]

    for name in required:
        assert (API / name).exists(), name


def test_latest_release_migration_chain():
    path = (
        ROOT
        / "backend"
        / "migrations"
        / "versions"
        / "0051_release_acceptance.py"
    )

    assert path.exists()

    text = path.read_text(encoding="utf-8-sig")

    assert 'revision = "0051_release_acceptance"' in text
    assert 'down_revision = "0050_prod_readiness"' in text


def test_hardening_apis_are_tenant_scoped():
    for name in [
        "rbac.py",
        "security.py",
        "observability.py",
        "production_readiness.py",
        "release_acceptance.py",
    ]:
        text = (API / name).read_text(encoding="utf-8-sig")

        assert "get_tenant_context" in text
        assert "context.tenant.id" in text
