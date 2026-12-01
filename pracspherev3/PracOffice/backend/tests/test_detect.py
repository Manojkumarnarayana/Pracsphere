"""Detection: bytes decide the family, the extension refines, mismatches are reported, risky content is flagged."""
from __future__ import annotations

import pytest

from app.services import handlers as H
from app.services.detect import detect, ext_of

from . import samples as S


@pytest.mark.parametrize("name,data,fmt,engine", [
    ("Notice.docx", S.docx(), "docx", "document"),
    ("Balance Sheet.xlsx", S.xlsx(), "xlsx", "spreadsheet"),
    ("Form.pdf", S.pdf(), "pdf", "pdf"),
    ("logo.png", S.png(), "png", "image"),
    ("call.wav", S.wav(), "wav", "media"),
    ("clip.mp4", S.mp4(), "mp4", "media"),
    ("bundle.zip", S.zipped(), "zip", "archive"),
    ("mail.eml", S.eml(), "eml", "email"),
    ("readme.md", b"# Title\n\nbody\n", "md", "text"),
    ("data.json", b'{"a": 1}', "json", "text"),
    ("script.py", b"print('hi')\n", "python", "code"),
    ("query.sql", b"select 1;\n", "sql", "code"),
    ("page.html", b"<!doctype html><html><body>x</body></html>", "html", "text"),
    ("table.csv", b"a,b\n1,2\n", "csv", "spreadsheet"),
    ("drawing.svg", b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>', "svg", "image"),
    ("letter.rtf", b"{\\rtf1\\ansi hello}", "rtf", "document"),
    ("plan.dxf", b"0\nSECTION\n2\nHEADER\n0\nENDSEC\n0\nEOF\n", "dxf", "specialist"),
    ("noext", b"just some words here\n", "txt", "text"),
])
def test_formats(name, data, fmt, engine):
    d = detect(data, name)
    assert (d["format"], d["engine"]) == (fmt, engine), d
    assert "extension_mismatch" not in d["warnings"]


def test_certificates_pem_der_p12():
    pem, der, p12 = S.cert_and_p12()
    assert detect(pem, "dsc.cer")["format"] == "cer"
    assert detect(der, "dsc.der")["format"] == "cer"
    assert detect(der, "unnamed")["format"] == "cer"
    assert detect(p12, "dsc.pfx")["format"] == "p12"


def test_bytes_win_over_a_wrong_extension():
    d = detect(S.pdf(), "Actually a PDF.docx")
    assert d["format"] == "pdf" and "extension_mismatch" in d["warnings"]
    d = detect(S.png(), "photo.pdf")
    assert d["engine"] == "image" and "extension_mismatch" in d["warnings"]


def test_text_named_as_code_is_code_not_a_mismatch():
    d = detect(b"const x = 1;\n", "app.ts")
    assert d["format"] == "typescript" and not d["warnings"]


def test_risky_flags():
    assert detect(S.docm(), "macro.docm")["flags"].get("macros") is True
    assert detect(S.docm(), "renamed.docx")["flags"].get("macros") is True  # by content, not only the name
    d = detect(S.exe(), "invoice.pdf")
    assert d["format"] == "executable" and d["flags"]["executable"]
    assert detect(b"anything", "setup.exe")["flags"]["executable"]
    assert detect(S.pdf(signed=True), "signed.pdf")["flags"].get("signed_pdf") is True


def test_executables_only_get_the_fallback_handler():
    d = detect(S.exe(), "tool.exe")
    hs = H.for_format(d["format"], flags=d["flags"])
    assert [h["key"] for h in hs] == ["fallback"]


def test_unknown_binary_falls_back():
    d = detect(bytes(range(256)) * 4, "blob.qqq")
    assert d["format"] == "unknown" and d["engine"] == "fallback"


def test_ext_of():
    assert ext_of("a/b/Notice.DOCX") == "docx"
    assert ext_of(".bashrc") == "" and ext_of("noext") == ""


def test_handler_order_and_prefs():
    hs = H.for_format("docx")
    assert hs[0]["key"] == "docx-viewer" and hs[-1]["key"] == "fallback"
    hs = H.for_format("docx", prefs={"docx": "doc-editor"})
    assert hs[0]["key"] == "doc-editor"
    assert H.for_format("eml")[0]["key"] == "email-viewer" and H.for_format("dxf")[0]["engine"] == "specialist"
    assert H.for_format("csv")[0]["key"] == "sheet-grid" and H.for_format("svg")[0]["key"] == "image-viewer"
    assert H.for_format("python")[0]["key"] == "code-editor" and H.for_format("md")[0]["key"] == "code-editor"
    summary = H.capability_summary("csv", H.for_format("csv"))
    assert summary["editable"] and "xlsx" in summary["convertible"]
