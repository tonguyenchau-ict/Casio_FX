import re
import sys
import xml.etree.ElementTree as ET
from . import tex2unichar


def _tr(key, fallback, **kwargs):
    tr_fn = None
    try:
        from ....i18n import tr as _pkg_tr

        tr_fn = _pkg_tr
    except Exception:
        for mod_name, mod in list(sys.modules.items()):
            if (mod_name == "i18n" or mod_name.endswith(".i18n")) and hasattr(mod, "tr"):
                tr_fn = mod.tr
                break
    if tr_fn is not None:
        res = tr_fn(key, **kwargs)
        if res != key:
            return res
    if kwargs:
        try:
            return fallback.format(**kwargs)
        except Exception:
            return fallback
    return fallback

MATHML_NS = "http://www.w3.org/1998/Math/MathML"
MAX_TEX_LENGTH = 10000
MAX_PARSE_DEPTH = 64

_SUP_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
_SUB_MAP = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-")
_SUP_RE = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+")
_SUB_RE = re.compile(r"[₀₁₂₃₄₅₆₇₈₉₊₋]+")

_UNICODE_REPLACEMENTS = (
    ("\u2212", "-"),
    ("\u2013", "-"),
    ("\u00d7", r"\times "),
    ("\u22c5", r"\cdot "),
    ("\u00b7", r"\cdot "),
    ("\u00f7", r"\div "),
    ("\u00b1", r"\pm "),
    ("\u2213", r"\mp "),
    ("\u2264", r"\le "),
    ("\u2265", r"\ge "),
    ("\u2260", r"\ne "),
    ("\u2248", r"\approx "),
    ("\u2261", r"\equiv "),
    ("\u221e", r"\infty "),
    ("\u2192", r"\to "),
    ("\u21d2", r"\Rightarrow "),
    ("\u21d4", r"\Leftrightarrow "),
    ("\u03c0", r"\pi "),
)

_FUNCTIONS = frozenset({
    "arccos", "arcsin", "arctan", "arg", "cos", "cosh", "cot", "coth",
    "csc", "deg", "det", "dim", "exp", "gcd", "hom", "inf", "ker",
    "lcm", "lg", "lim", "liminf", "limsup", "ln", "log", "max", "min",
    "Pr", "sec", "sin", "sinh", "sup", "tan", "tanh",
})

_LIMIT_FUNCTIONS = frozenset({"lim", "liminf", "limsup", "max", "min", "sup", "inf"})

_UNDEROVER_OPS = frozenset({
    "sum", "prod", "coprod", "int", "iint", "iiint", "oint",
    "bigcup", "bigcap", "bigoplus", "bigotimes", "bigsqcup",
    "biguplus", "bigvee", "bigwedge",
})

_MATRIX_FENCES = {
    "matrix": ("", ""),
    "pmatrix": ("(", ")"),
    "bmatrix": ("[", "]"),
    "Bmatrix": ("{", "}"),
    "vmatrix": ("|", "|"),
    "Vmatrix": ("\u2016", "\u2016"),
    "cases": ("{", ""),
    "aligned": ("", ""),
    "array": ("", ""),
}

_FONT_VARIANTS = {
    "mathrm": "normal",
    "textrm": "normal",
    "rm": "normal",
    "mathbf": "bold",
    "textbf": "bold",
    "bf": "bold",
    "mathit": "italic",
    "textit": "italic",
    "it": "italic",
    "mathsf": "sans-serif",
    "mathtt": "monospace",
    "mathbb": "double-struck",
    "mathcal": "script",
    "mathfrak": "fraktur",
}

_FRAC_COMMANDS = frozenset({"frac", "dfrac", "tfrac", "cfrac"})

_FALLBACK_SYMBOLS = {
    "le": "\u2264",
    "leq": "\u2264",
    "ge": "\u2265",
    "geq": "\u2265",
    "ne": "\u2260",
    "neq": "\u2260",
    "to": "\u2192",
    "rightarrow": "\u2192",
    "leftarrow": "\u2190",
    "Rightarrow": "\u21d2",
    "Leftarrow": "\u21d0",
    "Leftrightarrow": "\u21d4",
    "iff": "\u21d4",
    "mapsto": "\u21a6",
    "pm": "\u00b1",
    "mp": "\u2213",
    "times": "\u00d7",
    "div": "\u00f7",
    "cdot": "\u22c5",
    "infty": "\u221e",
    "partial": "\u2202",
    "EmptySet": "\u2205",
    "emptyset": "\u2205",
    "varnothing": "\u2205",
    "in": "\u2208",
    "notin": "\u2209",
    "subset": "\u2282",
    "subseteq": "\u2286",
    "supset": "\u2283",
    "supseteq": "\u2287",
    "cup": "\u222a",
    "cap": "\u2229",
    "forall": "\u2200",
    "exists": "\u2203",
    "perp": "\u22a5",
    "parallel": "\u2225",
    "angle": "\u2220",
    "triangle": "\u25b3",
    "approx": "\u2248",
    "equiv": "\u2261",
    "sim": "\u223c",
    "dots": "\u2026",
    "ldots": "\u2026",
    "cdots": "\u22ef",
    "vdots": "\u22ee",
    "ddots": "\u22f1",
    "prime": "\u2032",
    "int": "\u222b",
    "iint": "\u222c",
    "iiint": "\u222d",
    "oint": "\u222e",
    "sum": "\u2211",
    "prod": "\u220f",
}


def _dict_from_unichar(attr_name):
    return getattr(tex2unichar, attr_name, {})


_ALPHA = _dict_from_unichar("mathalpha")
_ORD = _dict_from_unichar("mathord")
_OP = _dict_from_unichar("mathop")
_BIN = _dict_from_unichar("mathbin")
_REL = _dict_from_unichar("mathrel")
_OPEN = _dict_from_unichar("mathopen")
_CLOSE = _dict_from_unichar("mathclose")
_FENCE = _dict_from_unichar("mathfence")
_PUNCT = _dict_from_unichar("mathpunct")
_OVER = _dict_from_unichar("mathover")
_UNDER = _dict_from_unichar("mathunder")
_SPACE = _dict_from_unichar("space")


def _el(tag, text=None, children=None, **attrib):
    clean_attrib = {k: str(v) for k, v in attrib.items() if v is not None}
    elem = ET.Element(tag, clean_attrib)
    if text is not None:
        elem.text = str(text)
    if children:
        for ch in children:
            elem.append(ch)
    return elem


def _wrap_mrow(items):
    if not items:
        return _el("mrow")
    if len(items) == 1:
        return items[0]
    return _el("mrow", children=items)


def _unwrap_single_mrow(elem):
    if elem.tag == "mrow" and not elem.attrib and len(elem) == 1 and not elem.text:
        return elem[0]
    return elem


def normalize_unicode_tex(text):
    if not text:
        return ""
    out = str(text)
    for src, dst in _UNICODE_REPLACEMENTS:
        if src in out:
            out = out.replace(src, dst)
    out = _SUP_RE.sub(lambda m: "^{" + m.group(0).translate(_SUP_MAP) + "}", out)
    out = _SUB_RE.sub(lambda m: "_{" + m.group(0).translate(_SUB_MAP) + "}", out)
    return out


class MathTree:
    def __init__(self, element):
        self.element = element

    def to_element(self):
        return self.element

    def xml(self):
        return ET.tostring(self.element, encoding="unicode")

    def toprettyxml(self):
        return self.xml()

    def __str__(self):
        return self.xml()


class _LatexMathParser:
    def __init__(self, source):
        self.s = normalize_unicode_tex(source)
        if len(self.s) > MAX_TEX_LENGTH:
            raise ValueError(
                _tr("docmath.err.max_length", "LaTeX formula exceeds maximum allowed length.")
            )
        self.n = len(self.s)
        self.pos = 0

    def _skip_ws(self):
        while self.pos < self.n and self.s[self.pos].isspace():
            self.pos += 1
        while self.pos < self.n and self.s[self.pos] == "%":
            nl = self.s.find("\n", self.pos)
            self.pos = self.n if nl == -1 else nl + 1
            while self.pos < self.n and self.s[self.pos].isspace():
                self.pos += 1

    def _peek(self):
        self._skip_ws()
        return self.s[self.pos] if self.pos < self.n else ""

    def _startswith_cmd(self, cmd):
        self._skip_ws()
        target = "\\" + cmd
        if not self.s.startswith(target, self.pos):
            return False
        end = self.pos + len(target)
        if end < self.n and self.s[end].isalpha():
            return False
        return True

    def _read_command(self):
        self.pos += 1
        if self.pos >= self.n:
            return ""
        ch = self.s[self.pos]
        if not ch.isalpha():
            self.pos += 1
            return ch
        start = self.pos
        while self.pos < self.n and self.s[self.pos].isalpha():
            self.pos += 1
        return self.s[start:self.pos]

    def _read_braced_text(self):
        self._skip_ws()
        if self.pos >= self.n or self.s[self.pos] != "{":
            if self.pos < self.n:
                ch = self.s[self.pos]
                self.pos += 1
                return ch
            raise SyntaxError(_tr("docmath.err.missing_braced_text", "Missing content in braces."))
        self.pos += 1
        depth = 1
        start = self.pos
        while self.pos < self.n and depth > 0:
            c = self.s[self.pos]
            if c == "\\" and self.pos + 1 < self.n:
                self.pos += 2
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    res = self.s[start:self.pos]
                    self.pos += 1
                    return res
            self.pos += 1
        raise SyntaxError(_tr("docmath.err.missing_close_brace", "Missing closing brace '}'."))

    def parse_sequence(self, stop_Brace=False, stop_bracket=False, stop_right=False, stop_env=None, depth=0):
        if depth > MAX_PARSE_DEPTH:
            raise ValueError(
                _tr("docmath.err.max_depth", "Nested expression exceeds maximum allowed depth.")
            )
        items = []
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                if stop_Brace:
                    raise SyntaxError(
                        _tr("docmath.err.missing_close_brace", "Missing closing brace '}'.")
                    )
                if stop_bracket:
                    raise SyntaxError(
                        _tr("docmath.err.missing_close_bracket", "Missing closing bracket ']'.")
                    )
                break

            c = self.s[self.pos]
            if stop_Brace and c == "}":
                self.pos += 1
                break
            if stop_bracket and c == "]":
                self.pos += 1
                break
            if stop_right and self._startswith_cmd("right"):
                break
            if stop_env and (c in "&" or self.s.startswith(r"\\", self.pos) or self._startswith_cmd("end")):
                break
            if c == "}":
                raise SyntaxError(
                    _tr("docmath.err.extra_close_brace", "Unexpected closing brace '}'.")
                )

            node = self.parse_scripted(depth + 1)
            if node is not None:
                items.append(node)
        return items

    def _parse_required_arg(self, depth):
        if depth > MAX_PARSE_DEPTH:
            raise ValueError(
                _tr("docmath.err.max_depth", "Nested expression exceeds maximum allowed depth.")
            )
        self._skip_ws()
        if self.pos >= self.n:
            raise SyntaxError(
                _tr("docmath.err.missing_required_arg", "Missing required argument for LaTeX command.")
            )
        if self.s[self.pos] == "{":
            self.pos += 1
            seq = self.parse_sequence(stop_Brace=True, depth=depth + 1)
            return _unwrap_single_mrow(_wrap_mrow(seq))
        node, _ = self.parse_atom(depth + 1)
        return node if node is not None else _el("mrow")

    def _read_delimiter(self):
        self._skip_ws()
        if self.pos >= self.n:
            return ""
        c = self.s[self.pos]
        if c == ".":
            self.pos += 1
            return ""
        if c == "\\":
            cmd = self._read_command()
            if cmd in ("{", "}", "|"):
                return cmd
            if cmd in _OPEN:
                return _OPEN[cmd]
            if cmd in _CLOSE:
                return _CLOSE[cmd]
            if cmd in _FENCE:
                return _FENCE[cmd]
            if cmd == "langle":
                return "\u27e8"
            if cmd == "rangle":
                return "\u27e9"
            if cmd in ("lvert", "rvert", "vert"):
                return "|"
            if cmd in ("lVert", "rVert", "Vert"):
                return "\u2016"
            return cmd
        self.pos += 1
        return c

    def _parse_sqrt(self, allow_paren=False, depth=0):
        self._skip_ws()
        index_el = None
        if self.pos < self.n and self.s[self.pos] == "[":
            self.pos += 1
            idx_seq = self.parse_sequence(stop_bracket=True, depth=depth + 1)
            index_el = _unwrap_single_mrow(_wrap_mrow(idx_seq))

        self._skip_ws()
        if allow_paren and self.pos < self.n and self.s[self.pos] == "(":
            self.pos += 1
            rad_items = []
            paren_depth = 1
            start_inner = self.pos
            while self.pos < self.n and paren_depth > 0:
                ch = self.s[self.pos]
                if ch == "(":
                    paren_depth += 1
                elif ch == ")":
                    paren_depth -= 1
                    if paren_depth == 0:
                        inner_str = self.s[start_inner:self.pos]
                        self.pos += 1
                        sub_parser = _LatexMathParser(inner_str)
                        rad_items = sub_parser.parse_sequence(depth=depth + 1)
                        break
                self.pos += 1
            if paren_depth != 0:
                raise SyntaxError(
                    _tr("docmath.err.missing_sqrt_paren", "Missing closing parenthesis ')' after radical.")
                )
            rad_el = _unwrap_single_mrow(_wrap_mrow(rad_items))
        else:
            rad_el = self._parse_required_arg(depth + 1)

        if index_el is not None:
            return _el("mroot", children=[rad_el, index_el])
        return _el("msqrt", children=[rad_el])

    def _parse_environment(self, depth):
        env_name = self._read_braced_text().strip()
        if env_name == "array":
            self._skip_ws()
            if self.pos < self.n and self.s[self.pos] == "{":
                self._read_braced_text()

        rows = []
        current_row = []
        while True:
            cell_items = self.parse_sequence(stop_env=env_name, depth=depth + 1)
            current_row.append(_el("mtd", children=cell_items))
            self._skip_ws()
            if self.pos >= self.n:
                raise SyntaxError(
                    _tr("docmath.err.missing_end_env", "Missing \\end{{{env}}}.", env=env_name)
                )

            if self.s[self.pos] == "&":
                self.pos += 1
                continue

            if self.s.startswith(r"\\", self.pos):
                self.pos += 2
                self._skip_ws()
                if self.pos < self.n and self.s[self.pos] == "[":
                    self.pos += 1
                    self.parse_sequence(stop_bracket=True, depth=depth + 1)
                rows.append(_el("mtr", children=current_row))
                current_row = []
                continue

            if self._startswith_cmd("end"):
                self._read_command()
                end_name = self._read_braced_text().strip()
                if end_name != env_name:
                    raise SyntaxError(
                        _tr(
                            "docmath.err.mismatched_env",
                            "Closing environment '{end_env}' does not match '{env}'.",
                            end_env=end_name,
                            env=env_name,
                        )
                    )
                if current_row and (len(current_row) > 1 or len(current_row[0]) > 0):
                    rows.append(_el("mtr", children=current_row))
                break

        table = _el("mtable", children=rows)
        left_f, right_f = _MATRIX_FENCES.get(env_name, ("", ""))
        if not left_f and not right_f:
            return table
        children = []
        if left_f:
            children.append(_el("mo", left_f))
        children.append(table)
        if right_f:
            children.append(_el("mo", right_f))
        return _el("mrow", children=children)

    def _parse_command(self, depth):
        cmd = self._read_command()
        if not cmd:
            return _el("mrow"), False

        if cmd in _FRAC_COMMANDS:
            num = self._parse_required_arg(depth + 1)
            den = self._parse_required_arg(depth + 1)
            return _el("mfrac", children=[num, den]), False

        if cmd in ("binom", "dbinom", "tbinom"):
            top = self._parse_required_arg(depth + 1)
            bot = self._parse_required_arg(depth + 1)
            frac = _el("mfrac", children=[top, bot], linethickness="0")
            return _el("mrow", children=[_el("mo", "("), frac, _el("mo", ")")]), False

        if cmd == "sqrt":
            return self._parse_sqrt(allow_paren=False, depth=depth + 1), False

        if cmd in ("text", "mbox", "hbox"):
            raw = self._read_braced_text()
            return _el("mtext", raw), False

        if cmd == "operatorname":
            is_limits = False
            self._skip_ws()
            if self.pos < self.n and self.s[self.pos] == "*":
                is_limits = True
                self.pos += 1
            name = self._read_braced_text().strip()
            return _el("mo", name), is_limits

        if cmd in _FONT_VARIANTS:
            variant = _FONT_VARIANTS[cmd]
            raw = self._read_braced_text().strip()
            if len(raw) == 1 and raw.isalnum():
                tag = "mn" if raw.isdigit() else "mi"
                return _el(tag, raw, mathvariant=variant), False
            sub = _LatexMathParser(raw).parse_sequence(depth=depth + 1)
            if len(sub) == 1 and sub[0].tag in ("mi", "mn") and not sub[0].attrib:
                sub[0].set("mathvariant", variant)
                return sub[0], False
            return _el("mstyle", children=sub, mathvariant=variant), False

        if cmd == "left":
            left_delim = self._read_delimiter()
            body = self.parse_sequence(stop_right=True, depth=depth + 1)
            if not self._startswith_cmd("right"):
                raise SyntaxError(
                    _tr("docmath.err.missing_right", "Missing \\right matching \\left.")
                )
            self._read_command()
            right_delim = self._read_delimiter()
            parts = []
            if left_delim:
                parts.append(_el("mo", left_delim))
            parts.extend(body)
            if right_delim:
                parts.append(_el("mo", right_delim))
            return _wrap_mrow(parts), False

        if cmd == "begin":
            return self._parse_environment(depth + 1), False

        if cmd in ("overline", "bar"):
            base = self._parse_required_arg(depth + 1)
            return _el("mover", children=[base, _el("mo", "\u00af")]), False

        if cmd == "underline":
            base = self._parse_required_arg(depth + 1)
            return _el("munder", children=[base, _el("mo", "\u0332")]), False

        if cmd in _OVER:
            base = self._parse_required_arg(depth + 1)
            return _el("mover", children=[base, _el("mo", _OVER[cmd])]), False

        if cmd in _UNDER:
            base = self._parse_required_arg(depth + 1)
            return _el("munder", children=[base, _el("mo", _UNDER[cmd])]), False

        if cmd in ("displaystyle", "textstyle", "scriptstyle", "scriptscriptstyle", "limits", "nolimits", "!"):
            return None, False

        if cmd in _SPACE or cmd in (",", ":", ";", " ", "quad", "qquad"):
            return _el("mspace", width="0.25em"), False

        if cmd in ("{", "}", "|", "%", "#", "&", "_"):
            return _el("mo", cmd), False

        if cmd in _FUNCTIONS:
            return _el("mi", cmd), (cmd in _LIMIT_FUNCTIONS)

        if cmd in _UNDEROVER_OPS:
            sym = _OP.get(cmd) or _FALLBACK_SYMBOLS.get(cmd, cmd)
            return _el("mo", sym), True

        if cmd in _ALPHA:
            return _el("mi", _ALPHA[cmd]), False

        if cmd in _ORD:
            return _el("mi", _ORD[cmd]), False

        for tbl in (_OP, _BIN, _REL, _OPEN, _CLOSE, _FENCE, _PUNCT):
            if cmd in tbl:
                return _el("mo", tbl[cmd]), False

        if cmd in _FALLBACK_SYMBOLS:
            sym = _FALLBACK_SYMBOLS[cmd]
            tag = "mi" if cmd in ("infty", "partial", "EmptySet", "emptyset", "varnothing") else "mo"
            return _el(tag, sym), (cmd in _UNDEROVER_OPS)

        return _el("mi", cmd), False

    def parse_atom(self, depth):
        self._skip_ws()
        if self.pos >= self.n:
            return None, False

        c = self.s[self.pos]

        if c == "{":
            self.pos += 1
            seq = self.parse_sequence(stop_Brace=True, depth=depth + 1)
            return _unwrap_single_mrow(_wrap_mrow(seq)), False

        if c == "\\":
            return self._parse_command(depth + 1)

        if c == "\u221a":
            self.pos += 1
            return self._parse_sqrt(allow_paren=True, depth=depth + 1), False

        if c.isdigit():
            start = self.pos
            while self.pos < self.n and self.s[self.pos].isdigit():
                self.pos += 1
            if self.pos + 1 < self.n and self.s[self.pos] == "." and self.s[self.pos + 1].isdigit():
                self.pos += 1
                while self.pos < self.n and self.s[self.pos].isdigit():
                    self.pos += 1
            return _el("mn", self.s[start:self.pos]), False

        self.pos += 1
        if c.isalpha():
            return _el("mi", c), False

        if c in "+-=<>*/()[]|,.:;!?":
            return _el("mo", c), False

        return _el("mo", c), False

    def parse_scripted(self, depth):
        c = self._peek()
        if c in ("_", "^"):
            base = _el("mrow")
            underover = False
        else:
            base, underover = self.parse_atom(depth)
            if base is None:
                return None

        sub_el = None
        sup_el = None
        primes = 0

        while True:
            self._skip_ws()
            if self.pos >= self.n:
                break
            nxt = self.s[self.pos]
            if nxt == "'":
                primes += 1
                self.pos += 1
            elif nxt == "_" and sub_el is None:
                self.pos += 1
                sub_el = self._parse_required_arg(depth + 1)
            elif nxt == "^" and sup_el is None:
                self.pos += 1
                sup_el = self._parse_required_arg(depth + 1)
            else:
                break

        if primes > 0:
            prime_mo = _el("mo", "\u2032" * primes)
            if sup_el is None:
                sup_el = prime_mo
            else:
                sup_el = _el("mrow", children=[prime_mo, sup_el])

        if sub_el is not None and sup_el is not None:
            tag = "munderover" if underover else "msubsup"
            return _el(tag, children=[base, sub_el, sup_el])
        if sub_el is not None:
            tag = "munder" if underover else "msub"
            return _el(tag, children=[base, sub_el])
        if sup_el is not None:
            tag = "mover" if underover else "msup"
            return _el(tag, children=[base, sup_el])
        return base


def parse_latex_math(tex_math, inline=True):
    parser = _LatexMathParser(tex_math or "")
    children = parser.parse_sequence()
    attrs = {"xmlns": MATHML_NS}
    if not inline:
        attrs["display"] = "block"
    body = children if len(children) <= 1 else [_el("mrow", children=children)]
    root = _el("math", children=body, **attrs)
    return MathTree(root)


def tex2mathml(tex_math, inline=True):
    return parse_latex_math(tex_math, inline=inline).xml()
