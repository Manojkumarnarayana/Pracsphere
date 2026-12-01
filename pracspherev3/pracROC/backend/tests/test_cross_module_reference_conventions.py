from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "backend" / "app" / "models"


def read(name):
    return (MODELS / name).read_text(encoding="utf-8-sig")


def test_entity_reference_is_present_in_key_models():
    candidates = [
        "billing_invoice.py",
        "ai_extraction_job.py",
        "ai_form_check_job.py",
        "ai_drafting_job.py",
        "security_event.py",
    ]

    for name in candidates:
        path = MODELS / name

        if not path.exists():
            continue

        text = path.read_text(encoding="utf-8-sig")

        assert "entity_id" in text, name


def test_reference_fields_exist_for_loose_module_coupling():
    candidates = [
        "integration_connection.py",
        "automation_rule.py",
        "release_acceptance.py",
    ]

    found_reference_marker = False

    for name in candidates:
        path = MODELS / name

        if not path.exists():
            continue

        text = path.read_text(encoding="utf-8-sig")

        if "reference" in text:
            found_reference_marker = True

    assert found_reference_marker
