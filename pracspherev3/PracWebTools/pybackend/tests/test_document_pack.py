"""Tests for the document_pack service and API (board resolutions, name-change packs)."""

from __future__ import annotations

import io
import zipfile

from docx import Document
from fastapi.testclient import TestClient

from app.main import app
from conftest import member_headers
from app.services.document_pack import (
    find_missing_variables,
    find_template_variables,
    render_template,
)

client = TestClient(app, headers=member_headers())  # signed in (gap1 P0-01)


def _sample_board_resolution_payload() -> dict:
    return {
        "company": {
            "company_name": "Acme Widgets Private Limited",
            "cin": "U12345MH2020PTC123456",
            "registered_office": "101 MG Road, Mumbai, Maharashtra 400001",
        },
        "meeting": {
            "meeting_type": "Board Meeting",
            "date": "2026-08-01",
            "time": "11:00 AM",
            "place": "Registered Office",
        },
        "directors": [
            {"name": "Asha Rao", "din": "01234567", "designation": "Managing Director"},
            {"name": "Rohit Shah", "din": "07654321", "designation": "Director"},
        ],
        "authorised_signatories": ["Asha Rao"],
        "resolution_type": "Appointment of Statutory Auditor",
        "clauses": [
            {
                "title": "RESOLVED",
                "text": (
                    "RESOLVED THAT {{auditor_name}}, Chartered Accountants, be and are hereby "
                    "appointed as the Statutory Auditors of the Company for a term of {{term_years}} years."
                ),
            }
        ],
        "variables": {"auditor_name": "R K & Associates", "term_years": "5"},
        "output_format": "docx",
    }


def _sample_name_change_payload() -> dict:
    return {
        "company": {
            "company_name": "Old Name Private Limited",
            "cin": "U12345MH2019PTC111111",
            "registered_office": "22 Park Street, Kolkata, West Bengal 700016",
        },
        "existing_name": "Old Name Private Limited",
        "proposed_names": ["New Name Private Limited", "Alt Name Private Limited"],
        "directors": [{"name": "Priya Nair", "din": "01111111", "designation": "Director"}],
        "board_meeting": {"meeting_type": "Board Meeting", "date": "2026-08-01", "place": "Registered Office"},
        "egm_meeting": {
            "meeting_type": "Extraordinary General Meeting",
            "date": "2026-08-25",
            "time": "3:00 PM",
            "place": "Registered Office",
        },
        "authorised_representative": "Priya Nair",
        "output_format": "zip",
    }


# ── Template substitution unit tests ────────────────────────────────────────


def test_find_template_variables_extracts_unique_names_in_order() -> None:
    text = "Hello {{name}}, your {{item}} is ready. Thanks {{name}}."
    assert find_template_variables(text) == ["name", "item"]


def test_render_template_replaces_known_variables() -> None:
    text = "RESOLVED THAT {{auditor_name}} be appointed for {{term_years}} years."
    rendered = render_template(text, {"auditor_name": "R K & Associates", "term_years": "5"})
    assert rendered == "RESOLVED THAT R K & Associates be appointed for 5 years."


def test_render_template_leaves_unresolved_placeholder() -> None:
    rendered = render_template("Amount: {{amount}}", {})
    assert rendered == "Amount: {{amount}}"


def test_find_missing_variables_reports_blank_and_absent_values() -> None:
    texts = ["{{a}} and {{b}}", "{{c}}"]
    missing = find_missing_variables(texts, {"a": "filled", "b": "  "})
    assert missing == ["b", "c"]


# ── API tests ────────────────────────────────────────────────────────────────


def test_board_resolution_docx_success() -> None:
    response = client.post(
        "/api/tools/document-pack/board-resolution",
        json=_sample_board_resolution_payload(),
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert "board-resolution" in response.headers.get("content-disposition", "")

    document = Document(io.BytesIO(response.content))
    full_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "R K & Associates" in full_text
    assert "5 years" in full_text
    assert "not legal advice" in full_text.lower()


def test_board_resolution_pdf_success() -> None:
    payload = _sample_board_resolution_payload()
    payload["output_format"] = "pdf"
    response = client.post("/api/tools/document-pack/board-resolution", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF")


def test_board_resolution_missing_variables_returns_422() -> None:
    payload = _sample_board_resolution_payload()
    payload["variables"] = {"auditor_name": "R K & Associates"}  # term_years missing
    response = client.post("/api/tools/document-pack/board-resolution", json=payload)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "term_years" in detail["missing_variables"]


def test_board_resolution_requires_at_least_one_clause() -> None:
    payload = _sample_board_resolution_payload()
    payload["clauses"] = []
    response = client.post("/api/tools/document-pack/board-resolution", json=payload)
    assert response.status_code == 422


def test_board_resolution_requires_company_name() -> None:
    payload = _sample_board_resolution_payload()
    payload["company"]["company_name"] = ""
    response = client.post("/api/tools/document-pack/board-resolution", json=payload)
    assert response.status_code == 422


def test_name_change_pack_zip_contains_expected_documents() -> None:
    response = client.post(
        "/api/tools/document-pack/name-change-pack",
        json=_sample_name_change_payload(),
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/zip")

    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = archive.namelist()
    assert len(names) == 7
    assert any("cover-sheet" in name for name in names)
    assert any("board-resolution" in name for name in names)
    assert any("notice-of-egm" in name for name in names)
    assert any("explanatory-statement" in name for name in names)
    assert any("member-special-resolution" in name for name in names)
    assert any("authorisation-letter" in name for name in names)
    assert any("checklist" in name for name in names)

    board_resolution_name = next(name for name in names if "board-resolution" in name)
    document = Document(io.BytesIO(archive.read(board_resolution_name)))
    full_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "New Name Private Limited" in full_text


def test_name_change_pack_combined_docx_and_pdf() -> None:
    payload = _sample_name_change_payload()
    payload["output_format"] = "docx"
    response = client.post("/api/tools/document-pack/name-change-pack", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    payload["output_format"] = "pdf"
    response = client.post("/api/tools/document-pack/name-change-pack", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")


def test_name_change_pack_requires_proposed_name() -> None:
    payload = _sample_name_change_payload()
    payload["proposed_names"] = []
    response = client.post("/api/tools/document-pack/name-change-pack", json=payload)
    assert response.status_code == 422


def test_name_change_pack_missing_extra_clause_variable_returns_422() -> None:
    payload = _sample_name_change_payload()
    payload["extra_clauses"] = [{"title": "RESOLVED", "text": "Additional fee of {{fee_amount}} approved."}]
    response = client.post("/api/tools/document-pack/name-change-pack", json=payload)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "fee_amount" in detail["missing_variables"]
