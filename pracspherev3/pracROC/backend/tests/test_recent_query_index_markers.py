from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "backend" / "app" / "models"


def test_recent_tenant_models_index_tenant_id():
    names = [
        "rbac_role.py",
        "security_event.py",
        "observability_service.py",
        "production_readiness_assessment.py",
        "release_acceptance.py",
    ]

    for name in names:
        path = MODELS / name

        assert path.exists(), name

        text = path.read_text(encoding="utf-8-sig")

        assert "tenant_id" in text
        assert "index=True" in text
