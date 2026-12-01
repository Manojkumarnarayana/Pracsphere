"""HTML allowlist for every stored body (spec 05 section 1). Applied on every write of template or draft HTML."""
from __future__ import annotations

import nh3

TAGS = {"p", "h1", "h2", "h3", "h4", "strong", "b", "em", "i", "u", "s", "br", "hr", "ol", "ul", "li", "table", "thead",
        "tbody", "tr", "th", "td", "blockquote", "span", "div"}
ATTRS = {"*": {"class", "style", "data-var", "data-block", "data-block-id"}, "td": {"colspan", "rowspan"},
         "th": {"colspan", "rowspan"}, "ol": {"start", "type"}}
STYLE_PROPS = {"text-align", "margin-left", "width", "padding", "padding-top", "padding-bottom", "margin", "margin-top",
               "margin-bottom", "border-collapse", "font-weight", "text-decoration"}


def clean(html: str) -> str:
    return nh3.clean(html or "", tags=TAGS, attributes=ATTRS, filter_style_properties=STYLE_PROPS, link_rel=None,
                     strip_comments=True, url_schemes=set())
