# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from dataclasses import dataclass
import re
from xml.etree import ElementTree as ET
from ..i18n import tr
from . import latex_math as lm
from .exam_read import unwrap


@dataclass(frozen=True)
class Field:
    linear: str
    tex: str
    xml: str
    original: str = ""


MATH_NS = lm.NS
OPS = {
    "+": "+",
    "-": "-",
    "−": "-",
    "×": r"\times ",
    "·": r"\cdot ",
    "⋅": r"\cdot ",
    "*": "*",
    "⁢": "*",
    "⁡": "",
    "/": "/",
    "÷": "/",
    "=": "=",
    "(": "(",
    ")": ")",
    ",": ",",
    ";": ";",
    "→": r"\to ",
    "∑": r"\sum",
    "∫": r"\int",
    "∏": r"\prod",
    "∞": r"\infty",
    "lim": r"\lim",
    "±": r"\pm ",
    "<": "<",
    ">": ">",
    "≤": r"\le ",
    "≥": r"\ge ",
    "≠": r"\ne ",
}
FUNCS = {
    "sin",
    "cos",
    "tan",
    "cot",
    "arcsin",
    "arccos",
    "arctan",
    "asin",
    "acos",
    "atan",
    "ln",
    "log",
    "lim",
    "exp",
}
REG_TOKENS = frozenset({"Ans", "A", "B", "C", "D"})


def get_angle_unit():
    try:
        import config

        unit = str(config.conf["casio_fx"]["angleUnit"]).lower()
        return "deg" if unit == "deg" else "rad"
    except Exception:
        return "rad"


def xmltex(text):
    if len(text) > 18000 or "<!" in text or "<?" in text:
        raise ValueError(tr("interchange.err.only_presentation_mathml"))
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(tr("interchange.err.invalid_mathml", detail=str(exc))) from exc
    if root.tag not in ("math", "{" + MATH_NS + "}math"):
        raise ValueError(tr("interchange.err.must_start_math"))
    if sum(1 for _ in root.iter()) > 380:
        raise ValueError(tr("interchange.err.mathml_too_long"))

    def visit(n, depth=0):
        if depth > 32:
            raise ValueError(tr("interchange.err.mathml_too_deep"))
        k = n.tag.removeprefix("{" + MATH_NS + "}")
        t = (n.text or "").strip()
        if k == "semantics" and len(n):
            return visit(n[0], depth + 1)
        if k == "mspace":
            return " "
        if k in ("mi", "mo", "mn"):
            if len(n):
                raise ValueError(tr("interchange.err.token_has_children"))
            if k == "mn" and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", t):
                return t.replace("−", "-")
            if t in OPS:
                return OPS[t]
            if t == "ⅈ":
                return "i"
            if t in {"π", "pi"}:
                return r"\pi "
            if t in FUNCS:
                return "\\" + t + " "
            if t in REG_TOKENS or re.fullmatch(r"[A-Za-z]", t):
                return t
            raise ValueError(tr("interchange.err.unsupported_token", token=t[:30]))
        if t or any((c.tail or "").strip() for c in n):
            raise ValueError(tr("interchange.err.stray_text"))
        c = [visit(e, depth + 1) for e in n]
        if k in ("mrow", "math", "mstyle", "mtd"):
            return "{" + " ".join(c) + "}" if k == "mrow" and len(c) > 1 and depth > 1 else " ".join(c)
        if k == "mfrac" and len(c) == 2:
            return r"\frac{" + c[0] + "}{" + c[1] + "}"
        if k == "msqrt" and c:
            return r"\sqrt{" + " ".join(c) + "}"
        if k == "mroot" and len(c) == 2:
            return r"\sqrt[" + c[1] + "]{" + c[0] + "}"
        if k == "msup" and len(c) == 2:
            return "{" + c[0] + "}^{" + c[1] + "}"
        if k in ("munder", "msub") and len(c) == 2:
            return c[0] + "_{" + c[1] + "}"
        if k in ("munderover", "msubsup") and len(c) == 3:
            return c[0] + "_{" + c[1] + "}^{" + c[2] + "}"
        if k == "mfenced":
            left = n.get("open", "(")
            right = n.get("close", ")")
            sep = n.get("separators", ",")
            if (left, right) != ("(", ")") or sep not in (",", ";", ""):
                raise ValueError(tr("interchange.err.unsupported_fence"))
            return "(" + sep.join(c) + ")"
        if k == "mtr":
            return "&".join(c)
        if k == "mtable":
            return r"\begin{matrix}" + r"\\".join(c) + r"\end{matrix}"
        raise ValueError(tr("interchange.err.unsupported_structure", tag=k[:40]))

    return visit(root).strip()


def latex_input(t):
    return xmltex(t.strip()) if t.lstrip().startswith("<") else t


def linear(n):
    k = n.kind
    c = [linear(v) for v in n.args]
    if k == "num":
        return n.value.replace(",", ".")
    if k == "reg":
        return n.value
    if k in ("pi", "e", "x", "i", "oo"):
        return "E" if k == "e" else k
    if k in ("paren", "group"):
        return "(" + c[0] + ")"
    if k == "abs":
        return "Abs(" + c[0] + ")"
    if k in ("u-", "u+"):
        return "(" + k[-1] + c[0] + ")"
    if k == "root":
        return "root(" + c[0] + "," + c[1] + ")"
    if k == "logbase":
        return "log(" + c[1] + "," + c[0] + ")"
    if k == "log":
        return "log(" + c[0] + ",10)"
    if k in lm.FUNCTIONS or k == "sqrt":
        return k + "(" + c[0] + ")"
    if k == "eq":
        return "=".join(c)
    return "(" + c[0] + {"frac": "/", "implicit": "*", "^": "**"}.get(k, k) + c[1] + ")"


def marked(t):
    return bool(re.search(r"[\\${}|π√²³]", t)) or t.lstrip().startswith("<")


def scalar(text, number=False, legacy=False, optional=False, angle_unit=None):
    from .result_view import tex_text
    from .school import expr

    raw = text.strip()
    if not raw:
        if optional:
            return Field("", "", "")
        if number:
            raise ValueError(tr("interchange.err.required_field"))
        return Field("", "", "")

    unit = angle_unit or get_angle_unit()

    if marked(raw):
        t = latex_input(raw)
        n = lm.Parser(t).parse()
        lm.check_size(n)
        v = linear(n)
        if number:
            val = expr(v, legacy=legacy, angle_unit=unit)
            if not val.is_Rational:
                raise ValueError(tr("interchange.err.need_exact_rational"))
            v = str(val)
        return Field(v, unwrap(t), lm.wrap(lm.input_ml(n)))

    if number and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?(?:/[+-]?\d+)?", raw):
        from .school import number as rational

        val = rational(raw)
        return Field(str(val), lm.s.latex(val), lm.expression_ml(val))

    try:
        if "=" in raw:
            parts = raw.split("=")
            if len(parts) != 2:
                raise ValueError(tr("interchange.err.single_equals"))
            lhs = expr(parts[0], legacy=legacy, angle_unit=unit)
            rhs = expr(parts[1], legacy=legacy, angle_unit=unit)
            val = lm.s.Eq(lhs, rhs, evaluate=False)
        else:
            val = expr(raw, legacy=legacy, angle_unit=unit)
        if number:
            if not val.is_Rational:
                raise ValueError(tr("interchange.err.need_exact_rational"))
            return Field(str(val), lm.s.latex(val), lm.expression_ml(val))
        return Field(str(val) if raw in REG_TOKENS else raw, lm.s.latex(val), lm.expression_ml(val))
    except (ValueError, SyntaxError, TypeError):
        if number:
            raise
        return Field(raw, tex_text(raw), lm.wrap(lm.el("mtext", text=raw)))


LIST_SCHOOL = {
    "frequency": (0, 1),
    "grouped": (0, 1),
    "midpoint": (0, 1),
    "line": (0, 1),
    "plane": (0, 1),
    "sphere": (0,),
    "statistics": (0,),
}
EXPR_SCHOOL = {
    "polynomial": (0,),
    "rational": (0, 1),
    "calculus": (0,),
    "limits": (0, 1),
    "variation": (0,),
    "asymptotes": (0, 1),
}


def prepare(form, index, raw, optional=False, angle_unit=None):
    if optional and not raw.strip():
        return Field("", "", "")

    old = form.endswith("Dialog")
    sep = ""
    if index in LIST_SCHOOL.get(form, ()):
        sep = ";"
    if form in ("Vector3DDialog", "InequalityDialog", "RegressionDialog"):
        sep = ","

    unit = angle_unit or get_angle_unit()

    if sep:
        text = latex_input(raw).strip()
        if not text:
            if optional:
                return Field("", "", "")
            raise ValueError(tr("interchange.err.required_sequence"))
        if (text.startswith("$$") and text.count("$") == 4) or (
            text.startswith("$") and text.count("$") == 2
        ):
            text = unwrap(text)
        if text.startswith("(") and text.endswith(")") and not re.search(r"\)\s*[,;]", text):
            text = text[1:-1]
        if r"\begin" in text:
            m = re.fullmatch(r"\s*\\begin\{(p?matrix|bmatrix)\}(.*?)\\end\{\1\}\s*", text, re.S)
            if not m:
                raise ValueError(tr("interchange.err.need_row_or_col"))
            cells = [row.split("&") for row in m[2].split(r"\\")]
            if len(cells) > 1 and any(len(c) != 1 for c in cells):
                raise ValueError(tr("interchange.err.no_2d_matrix"))
            items = [v for row in cells for v in row]
        elif ";" in text:
            items = text.split(";")
        elif sep == "," or form == "statistics":
            items = text.split(",")
        else:
            items = [text]

        if len(items) > 1000:
            raise ValueError(tr("interchange.err.sequence_too_long"))

        vals = [scalar(t, number=not old, legacy=old, angle_unit=unit) for t in items]
        pieces = []
        for v in vals:
            if not v.xml:
                raise ValueError(tr("interchange.err.missing_sequence_item"))
            if pieces:
                pieces.append(lm.el("mo", text=";"))
            e = ET.fromstring(v.xml)[0]
            for node in e.iter():
                node.tag = node.tag.rsplit("}", 1)[-1]
            pieces.append(e)
        return Field(
            sep.join(v.linear for v in vals),
            r";\;".join(v.tex for v in vals),
            lm.wrap(lm.el("mrow", *pieces)),
        )

    need_number = (not old and index not in EXPR_SCHOOL.get(form, ())) or form in (
        "PrimeFactorDialog",
        "CombinatoricsDialog",
    )
    return scalar(raw, number=need_number, legacy=old, optional=optional, angle_unit=unit)
