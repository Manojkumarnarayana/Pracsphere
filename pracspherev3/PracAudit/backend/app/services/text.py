"""Rich text is sanitised server-side with an allowlist before storage (NFR-07, AC-24)."""
from __future__ import annotations

import nh3

TAGS = {"p", "br", "strong", "b", "em", "i", "u", "s", "ul", "ol", "li", "a", "h2", "h3", "h4", "blockquote", "code", "pre",
        "table", "thead", "tbody", "tr", "th", "td", "hr", "span"}
ATTRS = {"a": {"href", "title"}, "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan"}}


def clean_html(html: str | None) -> str:
    return nh3.clean(html or "", tags=TAGS, attributes=ATTRS, url_schemes={"http", "https", "mailto"}, link_rel="noopener noreferrer")


def plain(html: str | None) -> str:
    return " ".join(nh3.clean(html or "", tags=set()).split())
