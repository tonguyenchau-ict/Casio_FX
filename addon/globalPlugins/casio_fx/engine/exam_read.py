# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import re
from html import escape, unescape
from xml.etree import ElementTree as E
from ..i18n import get_language, tr

NS = "http://www.w3.org/1998/Math/MathML"

_ROLE_KEYS = {
    "math": "exam_read.role.math",
    "mrow": "exam_read.role.mrow",
    "mfrac": "exam_read.role.mfrac",
    "msqrt": "exam_read.role.msqrt",
    "mroot": "exam_read.role.mroot",
    "msup": "exam_read.role.msup",
    "msub": "exam_read.role.msub",
    "msubsup": "exam_read.role.msubsup",
    "munderover": "exam_read.role.munderover",
    "munder": "exam_read.role.munder",
    "mover": "exam_read.role.mover",
    "mtable": "exam_read.role.mtable",
    "mtr": "exam_read.role.mtr",
    "mtd": "exam_read.role.mtd",
    "mfenced": "exam_read.role.mfenced",
    "mstyle": "exam_read.role.mstyle",
    "menclose": "exam_read.role.menclose",
    "mtext": "exam_read.role.mtext",
    "mi": "exam_read.role.mi",
    "mn": "exam_read.role.mn",
    "mo": "exam_read.role.mo",
    "mspace": "exam_read.role.mspace",
    "semantics": "exam_read.role.semantics",
    "annotation": "exam_read.role.annotation",
}

_PART_KEYS = {
    "mfrac": ("exam_read.part.numerator", "exam_read.part.denominator"),
    "msqrt": ("exam_read.part.radicand",),
    "mroot": ("exam_read.part.radicand", "exam_read.part.root_index"),
    "msup": ("exam_read.part.base_pow", "exam_read.part.exponent"),
    "msub": ("exam_read.part.base_sub", "exam_read.part.subscript"),
    "msubsup": ("exam_read.part.base_sub", "exam_read.part.subscript", "exam_read.part.superscript"),
    "munderover": ("exam_read.part.operator", "exam_read.part.lower_limit", "exam_read.part.upper_limit"),
    "munder": ("exam_read.part.operator", "exam_read.part.lower_limit"),
    "mover": ("exam_read.part.operator", "exam_read.part.overscript"),
}

_SAY_KEYS = {
    "∫": "exam_read.say.integral",
    "∬": "exam_read.say.double_integral",
    "∭": "exam_read.say.triple_integral",
    "∮": "exam_read.say.contour_integral",
    "∑": "exam_read.say.sum",
    "∏": "exam_read.say.product",
    "lim": "exam_read.say.limit",
    "→": "exam_read.say.approaches",
    "+": "exam_read.say.plus",
    "−": "exam_read.say.minus",
    "-": "exam_read.say.minus",
    "×": "exam_read.say.times",
    "⋅": "exam_read.say.times",
    "·": "exam_read.say.times",
    "⁢": "exam_read.say.times",
    "⁡": "exam_read.say.of",
    "=": "exam_read.say.equals",
    "/": "exam_read.say.divide",
    "÷": "exam_read.say.divide",
    "±": "exam_read.say.plus_minus",
    "∓": "exam_read.say.minus_plus",
    "∞": "exam_read.say.infinity",
    "π": "exam_read.say.pi",
    "≠": "exam_read.say.not_equal",
    "<": "exam_read.say.less",
    ">": "exam_read.say.greater",
    "≤": "exam_read.say.less_equal",
    "≥": "exam_read.say.greater_equal",
    "∈": "exam_read.say.element_of",
    "∉": "exam_read.say.not_element_of",
    "∪": "exam_read.say.union",
    "∩": "exam_read.say.intersection",
    "∅": "exam_read.say.empty_set",
    "∧": "exam_read.say.logical_and",
    "∨": "exam_read.say.logical_or",
    "(": "exam_read.say.open_paren",
    ")": "exam_read.say.close_paren",
    "[": "exam_read.say.open_bracket",
    "]": "exam_read.say.close_bracket",
    "{": "exam_read.say.open_brace",
    "}": "exam_read.say.close_brace",
    "|": "exam_read.say.vertical_bar",
}

ROLE = dict(_ROLE_KEYS)
PART = dict(_PART_KEYS)
SAY = dict(_SAY_KEYS)


def _role_label(tag_name):
    key = _ROLE_KEYS.get(tag_name)
    return tr(key) if key else tag_name


def _part_labels(tag_name):
    keys = _PART_KEYS.get(tag_name, ())
    return tuple(tr(k) for k in keys)


def _spoken_token(text, tag_name):
    say_key = _SAY_KEYS.get(text)
    if say_key:
        return tr(say_key)
    return text or _role_label(tag_name)


def unwrap_with_offset(source):
    s_len = len(source)
    a = s_len - len(source.lstrip())
    b = len(source.rstrip())
    t = source[a:b]
    if not t or len(t) > 600:
        raise ValueError(tr("exam_read.err.length"))
    for left, right in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
        if t.startswith(left):
            if not t.endswith(right) or len(t) < len(left) + len(right):
                raise ValueError(tr("exam_read.err.missing_close_delim"))
            inner = t[len(left) : -len(right)]
            lead = len(inner) - len(inner.lstrip())
            return inner.strip(), a + len(left) + lead
    return t, a


def unwrap(source):
    text, _ = unwrap_with_offset(source)
    return text


def source_xml(source):
    raw = source.strip()
    if raw.startswith("<"):
        if len(raw) > 18000 or "<!" in raw or "<?" in raw:
            raise ValueError(tr("exam_read.err.only_presentation_mathml"))
        try:
            root = E.fromstring(raw)
        except Exception as exc:
            raise ValueError(tr("exam_read.err.invalid_mathml", detail=str(exc)[:120])) from exc
        if tag(root) != "math":
            raise ValueError(tr("exam_read.err.must_start_math"))
        for n in root.iter():
            k = tag(n)
            if k not in _ROLE_KEYS:
                raise ValueError(tr("exam_read.err.unsupported_structure", tag=k))
            n.tag = k
            n.attrib = {
                ak: av
                for ak, av in n.attrib.items()
                if ak in ("open", "close", "linethickness") and len(str(av)) <= 4
            }
        root.set("xmlns", NS)
        return E.tostring(root, encoding="unicode")

    t = unwrap(source)
    from .latex_math import InputError, Parser, input_ml, wrap

    try:
        return wrap(input_ml(Parser(t).parse()))
    except InputError:
        pass

    from .vendor.docmath.latex2mathml import normalize_unicode_tex, tex2mathml

    t_norm = normalize_unicode_tex(t)
    count = 0
    for char in t_norm:
        count += (char == "{") - (char == "}")
        if count < 0 or count > 40:
            raise ValueError(tr("exam_read.err.unbalanced_braces"))
    if count:
        raise ValueError(tr("exam_read.err.missing_close_brace"))
    if re.search(r"\\(?:input|include|def|newcommand|href|url|write|html)\b", t_norm):
        raise ValueError(tr("exam_read.err.unsupported_cmd"))

    try:
        root = E.fromstring(tex2mathml(t_norm, inline=False))
    except Exception as exc:
        raise ValueError(tr("exam_read.err.cannot_parse_structure", detail=str(exc)[:120])) from exc

    for n in root.iter():
        k = tag(n)
        if k not in _ROLE_KEYS:
            raise ValueError(tr("exam_read.err.unsupported_structure", tag=k))
        n.tag = k
        n.attrib = {
            ak: av
            for ak, av in n.attrib.items()
            if ak in ("open", "close", "linethickness", "display") and len(str(av)) <= 8
        }
    root.set("xmlns", NS)
    return E.tostring(root, encoding="unicode")


def tag(n):
    return n.tag.rsplit("}", 1)[-1]


def outline(n, prefix=""):
    k = tag(n)
    if k == "semantics" and len(n):
        return outline(n[0], prefix)
    children = [c for c in n if tag(c) not in ("mspace", "annotation")]
    text = (n.text or "").strip()
    if not children:
        spoken = _spoken_token(text, k)
        return ((prefix + ": " if prefix else "") + spoken, [])
    if k in ("math", "mrow", "mstyle") and len(children) == 1:
        return outline(children[0], prefix)
    labels = _part_labels(k)
    name = _role_label(k)
    if k == "mtable":
        name = tr("exam_read.mtable_rows", name=name, count=len(children))
    sub_items = [
        outline(
            c,
            tr("exam_read.row_index", index=i + 1)
            if k == "mtable"
            else tr("exam_read.col_index", index=i + 1)
            if k == "mtr"
            else labels[i]
            if i < len(labels)
            else "",
        )
        for i, c in enumerate(children)
    ]
    return ((prefix + ": " if prefix else "") + name, sub_items)


def visual(n):
    k = tag(n)
    if k == "semantics" and len(n):
        return visual(n[0])
    if k == "annotation":
        return ""
    p = [visual(c) for c in n]
    t = escape(n.text or "")
    if not p:
        return t
    if k == "mfrac" and len(p) == 2:
        return "(" + p[0] + ") / (" + p[1] + ")"
    if k == "msqrt":
        return "√(" + "".join(p) + ")"
    if k == "mroot" and len(p) == 2:
        return "<sup>" + p[1] + "</sup>√(" + p[0] + ")"
    if k in ("msup", "mover") and len(p) == 2:
        return p[0] + "<sup>" + p[1] + "</sup>"
    if k in ("msub", "munder") and len(p) == 2:
        return p[0] + "<sub>" + p[1] + "</sub>"
    if k in ("munderover", "msubsup") and len(p) == 3:
        return p[0] + "<sub>" + p[1] + "</sub><sup>" + p[2] + "</sup>"
    if k in ("mtable", "mtr", "mtd"):
        name = {"mtable": "table", "mtr": "tr", "mtd": "td"}[k]
        return "<" + name + ">" + "".join(p) + "</" + name + ">"
    if k == "mfenced":
        return escape(n.get("open", "(")) + ", ".join(p) + escape(n.get("close", ")"))
    return "".join(p)


def page(markup):
    main = re.split(r"<main\b[^>]*>", markup, maxsplit=1, flags=re.I)[-1]
    blocks = []
    parts = []
    for m in re.finditer(r"<(math|h1|h2|h3|pre|p)\b[^>]*>(.*?)</\1>", main, flags=re.S | re.I):
        kind = m[1].lower()
        if kind == "math":
            node = E.fromstring(m[0])
            blocks.append(outline(node))
            parts.append("<p>" + visual(node) + "</p>")
        else:
            text = unescape(re.sub(r"<[^>]+>", "", m[2])).strip()
            if text:
                blocks.append((text, []))
                parts.append("<" + kind + ">" + escape(text) + "</" + kind + ">")
    lang = escape(get_language(), quote=True)
    return blocks, f'<html lang="{lang}"><body>' + "".join(parts) + "</body></html>"
