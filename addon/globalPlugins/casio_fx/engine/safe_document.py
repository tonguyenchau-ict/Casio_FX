# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from html import escape
from html.parser import HTMLParser

MATHML_NS = "http://www.w3.org/1998/Math/MathML"

TEXT = frozenset({
    "main",
    "section",
    "article",
    "header",
    "footer",
    "div",
    "span",
    "h1",
    "h2",
    "h3",
    "h4",
    "p",
    "pre",
    "code",
    "ul",
    "ol",
    "li",
    "dl",
    "dt",
    "dd",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "details",
    "summary",
    "strong",
    "em",
    "b",
    "i",
    "sup",
    "sub",
    "br",
    "hr",
})

MATH = frozenset({
    "math",
    "mrow",
    "mi",
    "mn",
    "mo",
    "mtext",
    "mspace",
    "ms",
    "mfrac",
    "msqrt",
    "mroot",
    "msup",
    "msub",
    "msubsup",
    "munder",
    "mover",
    "munderover",
    "mmultiscripts",
    "mprescripts",
    "none",
    "mtable",
    "mtr",
    "mtd",
    "mfenced",
    "menclose",
    "mstyle",
    "mpadded",
    "mphantom",
    "semantics",
    "annotation",
})

VOID_TAGS = frozenset({"br", "hr", "mspace", "mprescripts", "none"})

SKIP_CONTAINERS = frozenset({
    "head",
    "title",
    "style",
    "script",
    "iframe",
    "object",
    "svg",
    "noscript",
    "template",
})

TEXT_ATTRS = frozenset({"lang", "dir", "open", "role", "aria-label", "colspan", "rowspan", "scope"})

MATH_ATTRS = frozenset({
    "display",
    "alttext",
    "mathvariant",
    "stretchy",
    "fence",
    "separator",
    "lspace",
    "rspace",
    "linethickness",
    "displaystyle",
    "scriptlevel",
    "columnalign",
    "rowalign",
    "columnspan",
    "rowspan",
    "open",
    "close",
    "separators",
    "notation",
    "encoding",
})


def _clean_attrs(tag, attrs):
    cleaned = []
    seen = set()
    allowed = MATH_ATTRS if tag in MATH else TEXT_ATTRS

    for raw_name, raw_val in attrs:
        if not raw_name:
            continue
        name = raw_name.lower()
        if name in seen:
            continue

        if tag == "math" and name == "xmlns":
            if raw_val == MATHML_NS:
                seen.add(name)
                cleaned.append((name, MATHML_NS))
            continue

        if name not in allowed:
            continue

        seen.add(name)
        if tag == "details" and name == "open":
            cleaned.append(("open", None))
            continue

        val = "" if raw_val is None else str(raw_val)
        if any(ord(ch) < 32 for ch in val):
            continue
        cleaned.append((name, val))

    if tag == "math" and "xmlns" not in seen:
        cleaned.insert(0, ("xmlns", MATHML_NS))

    return cleaned


def _format_start_tag(tag, attrs, self_closing=False):
    parts = [tag]
    for name, val in attrs:
        if val is None:
            parts.append(name)
        else:
            parts.append(f'{name}="{escape(val, quote=True)}"')
    suffix = " />" if self_closing else ">"
    return f"<{' '.join(parts)}{suffix}"


class Filter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.open_tags = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in SKIP_CONTAINERS:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if t not in TEXT and t not in MATH:
            return

        cleaned = _clean_attrs(t, attrs)
        if t in VOID_TAGS:
            self.out.append(_format_start_tag(t, cleaned, self_closing=(t in MATH)))
            return

        self.open_tags.append(t)
        self.out.append(_format_start_tag(t, cleaned))

    def handle_startendtag(self, tag, attrs):
        t = tag.lower()
        if self.skip_depth > 0 or t in SKIP_CONTAINERS:
            return
        if t not in TEXT and t not in MATH:
            return

        cleaned = _clean_attrs(t, attrs)
        if t in VOID_TAGS:
            self.out.append(_format_start_tag(t, cleaned, self_closing=(t in MATH)))
        else:
            self.out.append(_format_start_tag(t, cleaned))
            self.out.append(f"</{t}>")

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in SKIP_CONTAINERS:
            if self.skip_depth > 0:
                self.skip_depth -= 1
            return
        if self.skip_depth > 0 or t in VOID_TAGS:
            return
        if t not in self.open_tags:
            return

        while self.open_tags:
            top = self.open_tags.pop()
            self.out.append(f"</{top}>")
            if top == t:
                break

    def handle_data(self, data):
        if self.skip_depth == 0 and data:
            self.out.append(escape(data, quote=False))

    def get_html(self):
        while self.open_tags:
            self.out.append(f"</{self.open_tags.pop()}>")
        return "".join(self.out).strip()


def fragment(document):
    if not document:
        return ""
    parser = Filter()
    parser.feed(str(document))
    parser.close()
    return parser.get_html()


def sanitize_html(document):
    return fragment(document)

