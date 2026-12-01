"""Regression tests for the PR-052..059 audit runners' text rules (scripts/audit)."""

import sys
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[2] / "scripts" / "audit"
if str(AUDIT) not in sys.path:
    sys.path.insert(0, str(AUDIT))

import database_integrity_audit  # noqa: E402
import enterprise_audit  # noqa: E402
import resilience_backup_dr_audit  # noqa: E402
import security_auth_audit  # noqa: E402


def _severities(findings, category):
    return [f["severity"] for f in findings if f["category"] == category]


def test_merge_migrations_with_several_parents_form_one_head():
    findings = []
    enterprise_audit.scan_migrations(findings)
    assert [f for f in findings if f["severity"] in ("CRITICAL", "HIGH")] == []


def test_dict_lookup_named_requests_is_not_an_http_call(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("pending_requests.get(key, 0)\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("import requests\nrequests.get(url)\n", encoding="utf-8")
    monkeypatch.setattr(resilience_backup_dr_audit, "APP", tmp_path)
    monkeypatch.setattr(resilience_backup_dr_audit, "ROOT", tmp_path)
    findings = []
    rows = resilience_backup_dr_audit.scan_http_timeouts(findings)
    assert [r["file"] for r in rows] == ["b.py"]
    assert _severities(findings, "TIMEOUT") == ["HIGH"]


def test_string_encode_is_not_token_creation(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("token = hashlib.sha256('x'.encode()).hexdigest()\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("token = jwt.encode({'sub': 1}, key)\n", encoding="utf-8")
    monkeypatch.setattr(security_auth_audit, "APP", tmp_path)
    monkeypatch.setattr(security_auth_audit, "ROOT", tmp_path)
    findings = []
    security_auth_audit.scan_token_expiry(findings)
    assert [str(f["path"]) for f in findings if f["category"] == "TOKEN"] == ["b.py"]


def test_upgrade_raw_sql_is_reported_unless_reviewed():
    findings = []
    database_integrity_audit.scan_migration_safety(findings)
    raw = [f for f in findings if "raw SQL" in f["message"]]
    assert raw == []  # 0060 runs raw SQL only in downgrade(); 0057 / 0064 are reviewed backfills
    assert set(database_integrity_audit.REVIEWED_UPGRADE_SQL) == {
        "0057_validation_result_resolution.py",
        "0064_incorporation_case_name.py",
    }
