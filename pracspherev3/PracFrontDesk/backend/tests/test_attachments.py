"""Bill evidence attachments: type sniffing, size cap, who may download (AC-21, NFR-03)."""
from __future__ import annotations

from .helpers import EXE, PNG, code, decide, expense, ok


def test_upload_and_download(http, staff, settings):
    e = ok(expense(http, staff["a"]), 201)
    url = f"/api/entries/{e['id']}/attachments"
    att = ok(http.post(url, headers=staff["a"], files={"file": ("bill.png", PNG, "image/png")}), 201)
    assert att["content_type"] == "image/png" and att["size"] == len(PNG) and len(att["sha256"]) == 64
    # sniffed, not trusted: an .exe renamed to .png is refused
    r = http.post(url, headers=staff["a"], files={"file": ("bill.png", EXE, "image/png")})
    assert r.status_code == 422 and code(r) == "file_type_not_allowed"
    settings(max_upload_bytes=2048)
    r = http.post(url, headers=staff["a"], files={"file": ("big.png", PNG + b"\x00" * 2000, "image/png")})
    assert r.status_code == 422 and code(r) == "file_too_large"
    # only the maker uploads
    assert http.post(url, headers=staff["m"], files={"file": ("b.png", PNG, "image/png")}).status_code == 403
    # download: maker and managers yes, another member 404
    dl = http.get(f"{url}/{att['id']}", headers=staff["a"])
    assert dl.status_code == 200 and dl.content == PNG
    assert dl.headers["content-disposition"].startswith("attachment")
    assert http.get(f"{url}/{att['id']}", headers=staff["m"]).status_code == 200
    assert http.get(f"{url}/{att['id']}", headers=staff["b"]).status_code == 404
    detail = ok(http.get(f"/api/entries/{e['id']}", headers=staff["a"]))
    assert detail["attachment_count"] == 1 and detail["attachments"][0]["id"] == att["id"]
    # approved entries take no more files
    ok(decide(http, staff["m"], detail))
    r = http.post(url, headers=staff["a"], files={"file": ("bill2.png", PNG, "image/png")})
    assert r.status_code == 409 and code(r) == "entry_locked"


def test_over_ten_mb_refused(http, staff):
    e = ok(expense(http, staff["a"]), 201)
    big = PNG + b"\x00" * (10 * 1024 * 1024)
    r = http.post(f"/api/entries/{e['id']}/attachments", headers=staff["a"], files={"file": ("big.png", big, "image/png")})
    assert r.status_code == 422 and code(r) == "file_too_large"
