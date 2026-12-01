"""Readable text diff between two draft versions (VER-02)."""
from __future__ import annotations

import difflib
import html as htmllib
import re

BLOCK_RE = re.compile(r"</?(p|h[1-4]|li|tr|div|br|table|ol|ul|blockquote)[^>]*>", re.I)
TAG_RE = re.compile(r"<[^>]+>")


def html_to_lines(h: str) -> list[str]:
    t = BLOCK_RE.sub("\n", h or "")
    t = htmllib.unescape(TAG_RE.sub("", t))
    return [re.sub(r"\s+", " ", line).strip() for line in t.split("\n") if line.strip()]


def plain_text(h: str) -> str:
    return "\n".join(html_to_lines(h))


def diff(a_html: str, b_html: str) -> list[dict]:
    """[{op: equal|delete|insert, text}] at line level, with replaced lines shown as delete + insert."""
    a, b = html_to_lines(a_html), html_to_lines(b_html)
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend({"op": "equal", "text": x} for x in a[i1:i2])
        else:
            out.extend({"op": "delete", "text": x} for x in a[i1:i2])
            out.extend({"op": "insert", "text": x} for x in b[j1:j2])
    return out
