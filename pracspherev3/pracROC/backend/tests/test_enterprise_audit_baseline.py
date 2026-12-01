from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_enterprise_audit_runner_exists():
    path = ROOT / "scripts" / "audit" / "enterprise_audit.py"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "scan_migrations" in text
    assert "scan_api" in text
    assert "scan_source" in text
    assert "scan_frontend" in text


def test_latest_hardening_migrations_exist():
    versions = ROOT / "backend" / "migrations" / "versions"

    for name in [
        "0047_enterprise_rbac.py",
        "0048_audit_security.py",
        "0049_observability.py",
        "0050_prod_readiness.py",
        "0051_release_acceptance.py",
    ]:
        assert (versions / name).exists(), name


def test_latest_backend_modules_exist():
    api = ROOT / "backend" / "app" / "api" / "v1"

    for name in [
        "rbac.py",
        "security.py",
        "observability.py",
        "production_readiness.py",
        "release_acceptance.py",
    ]:
        assert (api / name).exists(), name
