from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend" / "app"


def test_pr056_audit_runner_exists():
    path = ROOT / "scripts" / "audit" / "security_auth_audit.py"

    assert path.exists()

    text = path.read_text(encoding="utf-8")

    assert "scan_auth_files" in text
    assert "scan_route_guards" in text
    assert "scan_security_patterns" in text
    assert "scan_token_expiry" in text


def test_security_and_rbac_modules_exist():
    api = APP / "api" / "v1"

    for name in [
        "rbac.py",
        "security.py",
    ]:
        assert (api / name).exists(), name


def test_hardening_modules_have_tenant_context():
    api = APP / "api" / "v1"

    for name in [
        "rbac.py",
        "security.py",
        "observability.py",
        "production_readiness.py",
        "release_acceptance.py",
    ]:
        text = (api / name).read_text(encoding="utf-8-sig")

        assert "get_tenant_context" in text, name
        assert "context.tenant.id" in text, name
