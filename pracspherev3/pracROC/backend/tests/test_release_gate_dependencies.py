from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_latest_release_models_exist():
    models = ROOT / "backend" / "app" / "models"

    for name in [
        "production_readiness_assessment.py",
        "release_acceptance.py",
    ]:
        assert (models / name).exists(), name


def test_latest_release_migration_exists():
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
