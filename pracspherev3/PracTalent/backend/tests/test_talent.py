"""Talent pool: candidates, resume reading, duplicates, files, contact log, openings, matching and the shortlist checklist."""
from __future__ import annotations

import io

from app.models import AuditLog, OutboxEvent
from app.database import SessionLocal

MAHESH = {
    "full_name": "Ravi Teja Kondapalli", "headline": "Cost and Management Accountant", "email": "Ravi.Teja@example.test",
    "phone": "07671800001", "qualification": "CMA", "qualification_status": "CMA Final, exemption in 5 of 8 papers",
    "skills": ["GST returns", "GST audit (GSTR-9 / 9C)", "Income tax returns (ITR)", "Statutory audit"], "tools": "Tally, MS Excel",
    "languages": ["English", "Telugu"], "city": "Hyderabad", "state_code": "36", "pincode": "500081",
    "education": [{"course": "CMA Final", "institution": "ICMAI", "year": "Jun 2026", "score": "460/800 (58%)"}, {"course": ""}],
    "experience": [{"role": "Paid Assistant", "employer": "Example & Associates", "city": "Hyderabad", "from_month": "2024-06", "to_month": "2024-11"},
                   {"role": "Article Assistant", "employer": "Example Industries", "from_month": "2021-10", "to_month": "2023-01"}],
}

RESUME_TXT = b"""RAVI TEJA KONDAPALLI
COST AND MANAGEMENT ACCOUNTANT
+91 7671800002 | ravi2@example.test
CMA Final   June 2026   460/800 (58%)   Exemption in 5 out of 8 papers.
B.Com (Computers)   Mar 2023   Example Degree College   70.00%
Paid Assistant, Example & Associates., Hyderabad   June 2024 - Nov 2024
Prepared and filed GST returns, TDS & TCS returns; GSTR-9 and GSTR-9C audits; 50+ ITRs. Tally, MS Excel.
Languages known: English, Telugu, Hindi.
"""


def test_create_normalises_and_codes(http, login):
    h = login("member")
    r = http.post("/api/candidates", json=MAHESH, headers=h)
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["code"] == "TAL-0001"
    assert c["email"] == "ravi.teja@example.test" and c["phone"] == "+91 7671800001"
    assert c["tools"] == ["Tally", "MS Excel"] and c["state"] == "Telangana"
    assert len(c["education"]) == 1 and len(c["experience"]) == 2
    assert c["experience_months"] == 6 + 16  # worked out from the rows
    assert c["status"] == "pool" and c["received_on"]
    assert c["address"] == "Hyderabad, Telangana - 500081"
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="candidate.created").count() == 1
        assert sum(1 for e in db.query(OutboxEvent) if e.payload["action"] == "candidate.created") == 1
    r2 = http.post("/api/candidates", json={**MAHESH, "full_name": "Someone Else", "email": ""}, headers=h)
    assert r2.status_code == 409 and r2.json()["detail"]["code"] == "duplicate"


def test_levels(http, login):
    assert http.post("/api/candidates", json=MAHESH, headers=login("viewer")).status_code == 403
    assert http.get("/api/candidates", headers=login("viewer")).status_code == 200
    cid = http.post("/api/candidates", json=MAHESH, headers=login("member")).json()["id"]
    assert http.delete(f"/api/candidates/{cid}", headers=login("manager")).status_code == 403
    assert http.delete(f"/api/candidates/{cid}", headers=login("admin")).status_code == 204
    assert http.get(f"/api/candidates/{cid}", headers=login("viewer")).status_code == 404


def test_validation(http, login):
    h = login("member")
    for bad in ({"full_name": ""}, {**MAHESH, "pincode": "123"}, {**MAHESH, "email": "nope"}, {**MAHESH, "status": "x"},
                {**MAHESH, "rating": 9}, {**MAHESH, "experience": [{"role": "A", "from_month": "2024-13"}]}):
        r = http.post("/api/candidates", json=bad, headers=h)
        assert r.status_code == 422, bad


def test_add_from_resume_and_search(http, login):
    h = login("member")
    r = http.post("/api/resumes/read", files={"file": ("ravi.txt", io.BytesIO(RESUME_TXT), "text/plain")}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    d = body["draft"]
    assert body["read"] and d["full_name"] == "Ravi Teja Kondapalli" and d["email"] == "ravi2@example.test"
    assert d["qualification"] == "CMA" and "GST audit (GSTR-9 / 9C)" in d["skills"] and "Tally" in d["tools"]
    assert d["experience"][0]["employer"] == "Example & Associates" and d["experience_months"] == 6
    assert d["education"][0]["course"] == "CMA Final"
    c = http.post("/api/candidates", json={**d, "resume_file_id": body["file"]["id"]}, headers=h).json()
    assert c["files"][0]["filename"] == "ravi.txt"
    # resume text is searchable; every word must match
    assert [x["code"] for x in http.get("/api/candidates", params={"q": "50+ itrs"}, headers=h).json()] == [c["code"]]
    assert http.get("/api/candidates", params={"q": "itrs zoho"}, headers=h).json() == []
    assert len(http.get("/api/candidates", params={"skill": "tally"}, headers=h).json()) == 1
    # the same file again is flagged as a duplicate
    again = http.post("/api/resumes/read", files={"file": ("copy.txt", io.BytesIO(RESUME_TXT), "text/plain")}, headers=h).json()
    assert {x["why"] for x in again["duplicates"]} == {"same resume file"}
    # opening a file is audited
    fid = c["files"][0]["id"]
    got = http.get(f"/api/files/{fid}", headers=login("viewer"))
    assert got.status_code == 200 and got.content == RESUME_TXT
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="candidate.file_opened").count() == 1


def test_upload_rules(http, login):
    h = login("member")
    cid = http.post("/api/candidates", json=MAHESH, headers=h).json()["id"]
    bad = http.post(f"/api/candidates/{cid}/files", files={"file": ("x.exe", io.BytesIO(b"MZ"), "application/octet-stream")}, headers=h)
    assert bad.status_code == 415
    ok = http.post(f"/api/candidates/{cid}/files", data={"kind": "certificate"},
                   files={"file": ("cert.png", io.BytesIO(b"\x89PNG"), "image/png")}, headers=h)
    assert ok.status_code == 201 and ok.json()["kind"] == "certificate"
    assert http.delete(f"/api/files/{ok.json()['id']}", headers=h).status_code == 403
    assert http.delete(f"/api/files/{ok.json()['id']}", headers=login("manager")).status_code == 204


def test_contact_log_moves_status_and_follow_up(http, login):
    h = login("member")
    cid = http.post("/api/candidates", json=MAHESH, headers=h).json()["id"]
    a = http.post(f"/api/candidates/{cid}/activities", json={"kind": "call", "summary": "Interested; free after June exams",
                                                              "next_contact_on": "2026-12-01"}, headers=h)
    assert a.status_code == 201
    c = http.get(f"/api/candidates/{cid}", headers=h).json()
    assert c["status"] == "contacted" and c["next_contact_on"] == "2026-12-01" and len(c["activities"]) == 1
    assert http.post(f"/api/candidates/{cid}/activities", json={"kind": "call", "summary": ""}, headers=h).status_code == 422
    dash = http.get("/api/dashboard", headers=h).json()
    assert dash["total"] == 1 and {s["status"]: s["count"] for s in dash["by_status"]}["contacted"] == 1


def test_openings_match_and_checklist(http, login):
    h, m = login("member"), login("manager")
    cid = http.post("/api/candidates", json=MAHESH, headers=h).json()["id"]
    http.post("/api/candidates", json={"full_name": "Other Person", "qualification": "B.Com", "skills": ["Payroll"]}, headers=h)
    assert http.post("/api/openings", json={"title": "GST Executive"}, headers=h).status_code == 403
    o = http.post("/api/openings", json={"title": "GST Executive", "qualifications": ["CMA", "CA Inter"], "skills": "GST returns, GSTR-9, Tally",
                                         "min_experience_months": 12}, headers=m)
    assert o.status_code == 201 and o.json()["code"] == "OPN-001"
    oid = o.json()["id"]
    matches = http.get(f"/api/openings/{oid}/matches", headers=h).json()
    assert matches[0]["id"] == cid and matches[0]["score"] == 100 and matches[1]["score"] < 50
    sl = http.post(f"/api/openings/{oid}/shortlist", json={"candidate_id": cid}, headers=h)
    assert sl.status_code == 201 and sl.json()["done"] == 0
    assert http.post(f"/api/openings/{oid}/shortlist", json={"candidate_id": cid}, headers=h).status_code == 409
    sid = sl.json()["id"]
    # any step in any order (Hard Rule 3): "interviewed" before "called"
    r = http.patch(f"/api/shortlists/{sid}", json={"step": "interviewed", "done": True}, headers=h).json()
    assert r["done"] == 1 and r["checklist"][2]["done_on"]
    assert http.get(f"/api/candidates/{cid}", headers=h).json()["status"] == "interviewing"
    r = http.patch(f"/api/shortlists/{sid}", json={"outcome": "selected"}, headers=h).json()
    assert http.get(f"/api/candidates/{cid}", headers=h).json()["status"] == "offered"
    http.patch(f"/api/shortlists/{sid}", json={"step": "joined"}, headers=h)
    assert http.get(f"/api/candidates/{cid}", headers=h).json()["status"] == "hired"
    detail = http.get(f"/api/openings/{oid}", headers=h).json()
    assert detail["shortlist"][0]["done"] == 2 and detail["shortlisted"] == 1
    # hired candidates leave the matches
    assert all(x["id"] != cid for x in http.get(f"/api/openings/{oid}/matches", headers=h).json())


def test_other_firm_cannot_see(http, login, fake_auth):
    cid = http.post("/api/candidates", json=MAHESH, headers=login("member")).json()["id"]
    # a user of another PracAuth tenant (tenant_id differs) sees nothing
    from app.models import Candidate
    with SessionLocal() as db:
        c = db.get(Candidate, __import__("uuid").UUID(cid))
        c.tenant_id = "other-firm"
        db.commit()
    assert http.get(f"/api/candidates/{cid}", headers=login("admin")).status_code == 404
    assert http.get("/api/candidates", headers=login("admin")).json() == []


def test_mcp_tools(http, login):
    h = login("viewer")
    http.post("/api/candidates", json=MAHESH, headers=login("member"))
    r = http.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                    "params": {"name": "candidates_search", "arguments": {"skill": "tally"}}}, headers=h)
    assert r.status_code == 200, r.text
    assert "Ravi Teja" in r.text
    lst = http.post("/api/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, headers=h).json()
    names = {t["name"] for t in lst["result"]["tools"]}
    assert names == {"candidates_search", "candidate_get", "talent_summary"}


def test_import_tool(tmp_path, http, login, fake_auth):
    """tools/import_resumes.py loads files straight into the pool, record overrides win, a second run skips."""
    import json as _json
    import os as _os

    from tools import import_resumes

    cv = tmp_path / "ravi.txt"
    cv.write_bytes(RESUME_TXT)
    rec = tmp_path / "ravi.json"  # next to the resume, so the folder run picks it up too
    rec.write_text(_json.dumps({"format": "pracsphere.json", "version": 1, "kind": "candidate",
                                "record": {"city": "Hyderabad", "notes": "Keep for GST work"}}))
    url, firm = _os.environ["DATABASE_URL"], fake_auth.tenant_id  # the firm the signed-in test users belong to
    assert import_resumes.main([str(cv), "--record", str(rec), "--database-url", url, "--tenant", firm]) == 0
    assert import_resumes.main([str(tmp_path), "--database-url", url, "--tenant", firm]) == 0  # same file again: skipped
    rows = http.get("/api/candidates", headers=login("viewer")).json()
    assert len(rows) == 1 and rows[0]["city"] == "Hyderabad" and rows[0]["qualification"] == "CMA"
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="candidate.created").count() == 1
