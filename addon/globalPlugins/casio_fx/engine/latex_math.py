# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from dataclasses import dataclass, replace
import re
import xml.etree.ElementTree as ET
import sympy as s
from sympy.core.relational import Relational as _SympyRelational
from ..i18n import SUPPORTED_CODES, tr, tr_lang
from .catalog import MODES
from .formatter import VietnameseFormatter

if not hasattr(s, "Relational"):
    s.Relational = _SympyRelational

MODE_EVAL = "eval"
MODE_SIMPLIFY = "simplify"
MODE_SOLVE_REAL = "solve_real"

_MODE_KEY_MAP = {
    MODE_EVAL: "latex.mode_eval",
    MODE_SIMPLIFY: "latex.mode_simplify",
    MODE_SOLVE_REAL: "latex.mode_solve_real",
}


def normalize_mode(mode):
    raw = str(mode or "").strip()
    if raw in _MODE_KEY_MAP:
        return raw
    for idx, code in enumerate((MODE_EVAL, MODE_SIMPLIFY, MODE_SOLVE_REAL)):
        if idx < len(MODES) and raw == str(MODES[idx]):
            return code
        key = _MODE_KEY_MAP[code]
        for lang in SUPPORTED_CODES:
            if raw == tr_lang(lang, key):
                return code
    return None


def get_mode_label(mode):
    norm = normalize_mode(mode)
    if norm in _MODE_KEY_MAP:
        return tr(_MODE_KEY_MAP[norm])
    return str(mode)


def get_localized_modes():
    return (
        tr("latex.mode_eval"),
        tr("latex.mode_simplify"),
        tr("latex.mode_solve_real"),
    )


X = s.Symbol("x", real=True)
NS = "http://www.w3.org/1998/Math/MathML"
REG_TOKENS = frozenset({"Ans", "A", "B", "C", "D"})
TOKEN = re.compile(
    r"\s+|\\[A-Za-z]+|\\[,;!| ]|\d+(?:[.,]\d+)?|Ans|[ABCDexi∞()+*/^={}\[\]|_−÷×·⋅π√²³+-]"
)
COMMANDS = {
    "frac",
    "dfrac",
    "tfrac",
    "sqrt",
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
    "exp",
    "abs",
    "pi",
    "cdot",
    "times",
    "div",
    "left",
    "right",
    "infty",
    "lvert",
    "rvert",
    "vert",
}
FUNCTIONS = {
    "sin": s.sin,
    "cos": s.cos,
    "tan": s.tan,
    "cot": s.cot,
    "arcsin": s.asin,
    "arccos": s.acos,
    "arctan": s.atan,
    "asin": s.asin,
    "acos": s.acos,
    "atan": s.atan,
    "ln": s.log,
    "log": lambda v: s.log(v, 10),
    "exp": s.exp,
    "abs": s.Abs,
}
_TRIG_DIRECT = frozenset({"sin", "cos", "tan", "cot"})
_TRIG_INVERSE = frozenset({"arcsin", "arccos", "arctan", "asin", "acos", "atan"})


class InputError(ValueError):
    def __init__(self, message, pos=0):
        self.raw_message = str(message)
        self.pos = pos
        super().__init__(tr("latex.error_with_pos", message=self.raw_message, pos=pos + 1))


@dataclass(frozen=True)
class Node:
    kind: str
    args: tuple = ()
    value: str = ""
    pos: int = 0


def _get_angle_unit():
    try:
        import config

        unit = str(config.conf["casio_fx"]["angleUnit"]).lower()
        return "deg" if unit == "deg" else "rad"
    except Exception:
        return "rad"


def _lookup_register(name):
    try:
        from .calculator import HistoryManager

        return HistoryManager.get_symbol_value(name, s)
    except Exception:
        return s.Integer(0)


def condition_set(cond, var=X):
    try:
        return cond.as_set()
    except (NotImplementedError, ValueError, TypeError):
        try:
            if getattr(cond, "func", None) is s.Ne:
                zeros = s.solveset(s.Eq(cond.lhs, cond.rhs), var, domain=s.S.Reals)
                if not isinstance(zeros, s.ConditionSet):
                    return s.Complement(s.S.Reals, zeros)
            return s.solveset(cond, var, domain=s.S.Reals)
        except Exception:
            return s.ConditionSet(var, cond, s.S.Reals)


def eval_real_at(expr, var, val):
    if expr == var:
        return val
    if not getattr(expr, "args", None):
        return expr
    new_args = [eval_real_at(a, var, val) for a in expr.args]
    if (
        isinstance(expr, s.Pow)
        and isinstance(expr.exp, s.Rational)
        and int(expr.exp.q) % 2 == 1
        and new_args[0].is_real is True
    ):
        return s.real_root(new_args[0], int(expr.exp.q)) ** int(expr.exp.p)
    return expr.func(*new_args)


class Parser:
    def __init__(self, source, offset=0):
        if len(source) > 500:
            raise InputError(tr("latex.err.max_len"), offset)
        a = len(source) - len(source.lstrip())
        b = len(source.rstrip())
        self.tokens = []
        for l_delim, r_delim in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
            if source.startswith(l_delim, a):
                if not source[:b].endswith(r_delim) or b - a < len(l_delim) + len(r_delim):
                    raise InputError(tr("latex.err.missing_close_delim"), a + offset)
                a += len(l_delim)
                b -= len(r_delim)
                break

        while a < b:
            m = TOKEN.match(source, a, b)
            if not m:
                raise InputError(tr("latex.err.unsupported_symbol"), a + offset)
            t = m[0]
            pos = a + offset
            a = m.end()
            if t.isspace() or t in (r"\,", r"\;", r"\!", r"\ "):
                continue
            if t == r"\|":
                raise InputError(tr("latex.err.double_norm_unsupported"), pos)
            if t.startswith("\\"):
                cmd = t[1:]
                if cmd not in COMMANDS:
                    raise InputError(tr("latex.err.unsupported_cmd", cmd=cmd), pos)
                t = cmd
            if t in ("lvert", "rvert", "vert"):
                t = "|"
            if t in ("left", "right"):
                rest = source[a:b].lstrip()
                if t == "left":
                    if not (
                        rest.startswith("(")
                        or rest.startswith("|")
                        or rest.startswith(r"\lvert")
                        or rest.startswith(r"\vert")
                    ):
                        raise InputError(tr("latex.err.left_right_only"), pos)
                else:
                    if not (
                        rest.startswith(")")
                        or rest.startswith("|")
                        or rest.startswith(r"\rvert")
                        or rest.startswith(r"\vert")
                    ):
                        raise InputError(tr("latex.err.left_right_only"), pos)
                continue
            t = {
                "infty": "oo",
                "∞": "oo",
                "cdot": "*",
                "times": "*",
                "div": "/",
                "−": "-",
                "÷": "/",
                "×": "*",
                "·": "*",
                "⋅": "*",
                "π": "pi",
                "√": "sqrt",
                "dfrac": "frac",
                "tfrac": "frac",
            }.get(t, t)
            self.tokens.append((t, pos))

        if len(self.tokens) > 150:
            raise InputError(tr("latex.err.formula_too_long"), offset)
        self.tokens.append(("END", b + offset))
        self.i = 0
        self._in_abs = 0

    @property
    def t(self):
        return self.tokens[self.i][0]

    @property
    def p(self):
        return self.tokens[self.i][1]

    def take(self):
        tok, pos = self.tokens[self.i]
        self.i += 1
        return tok, pos

    def parse(self):
        tree = self.sum()
        if self.t == "=":
            _, p = self.take()
            tree = Node("eq", (tree, self.sum()), pos=p)
        if self.t != "END":
            raise InputError(tr("latex.err.extra_or_missing_op"), self.p)
        return tree

    def sum(self):
        n = self.product()
        while self.t in ("+", "-"):
            t, p = self.take()
            n = Node(t, (n, self.product()), pos=p)
        return n

    def product(self):
        n = self.unary()
        while True:
            if self.t in ("*", "/"):
                t, p = self.take()
            elif self.t == "|" and self._in_abs > 0:
                break
            elif self.t in (
                "x",
                "e",
                "i",
                "oo",
                "pi",
                "(",
                "|",
                "sqrt",
                "frac",
                *REG_TOKENS,
                *FUNCTIONS,
            ):
                t, p = "implicit", self.p
            else:
                break
            n = Node(t, (n, self.unary()), pos=p)
        return n

    def unary(self):
        if self.t in ("-", "+"):
            t, p = self.take()
            return Node("u" + t, (self.unary(),), pos=p)
        n = self.atom()
        if self.t == "^":
            _, p = self.take()
            power = self.group("{", "}") if self.t == "{" else self.unary()
            n = Node("^", (n, power), pos=p)
        elif self.t in ("²", "³"):
            t, p = self.take()
            n = Node("^", (n, Node("num", value="2" if t == "²" else "3", pos=p)), pos=p)
        return n

    def group(self, op, cl):
        if self.t != op:
            raise InputError(tr("latex.err.expected_tok", tok=op), self.p)
        self.take()
        n = self.sum()
        if self.t != cl:
            raise InputError(tr("latex.err.missing_tok", tok=cl), self.p)
        self.take()
        return n

    def atom(self):
        t, p = self.t, self.p
        if t == "(":
            return Node("paren", (self.group("(", ")"),), pos=p)
        if t == "{":
            return Node("group", (self.group("{", "}"),), pos=p)
        if t == "|":
            self.take()
            self._in_abs += 1
            try:
                inner = self.sum()
            finally:
                self._in_abs -= 1
            if self.t != "|":
                raise InputError(tr("latex.err.missing_abs_close"), self.p)
            self.take()
            return Node("abs", (inner,), pos=p)
        if t in ("END", ")", "]", "}", "=", "+", "-", "^", "*", "/", "_"):
            raise InputError(tr("latex.err.missing_operand"), p)
        self.take()
        if t[0].isdigit():
            if len(t) > 18:
                raise InputError(tr("latex.err.number_too_long"), p)
            return Node("num", value=t, pos=p)
        if t in REG_TOKENS:
            return Node("reg", value=t, pos=p)
        if t in ("pi", "e", "x", "i", "oo"):
            return Node(t, pos=p)
        if t == "frac":
            a = self.group("{", "}")
            b = self.group("{", "}")
            return Node("frac", (a, b), pos=p)
        if t == "sqrt":
            deg = None
            if self.t == "[":
                deg = self.group("[", "]")
            if self.t == "{":
                rad = self.group("{", "}")
            elif self.t == "(":
                rad = self.group("(", ")")
            elif self.t in ("pi", "e", "x", "i", "oo", *REG_TOKENS) or self.t[0].isdigit():
                rad = self.unary()
            else:
                raise InputError(tr("latex.err.need_radicand_braces"), self.p)
            if deg is not None:
                return Node("root", (rad, deg), pos=p)
            return Node("sqrt", (rad,), pos=p)
        if t == "log" and self.t == "_":
            self.take()
            if self.t == "{":
                base = self.group("{", "}")
            elif self.t in ("pi", "e", "x", *REG_TOKENS) or self.t[0].isdigit():
                tok_b, pos_b = self.take()
                if tok_b[0].isdigit():
                    base = Node("num", value=tok_b, pos=pos_b)
                elif tok_b in REG_TOKENS:
                    base = Node("reg", value=tok_b, pos=pos_b)
                else:
                    base = Node(tok_b, pos=pos_b)
            else:
                raise InputError(tr("latex.err.missing_log_base"), self.p)
            if self.t == "{":
                arg = self.group("{", "}")
            elif self.t == "(":
                arg = self.group("(", ")")
            elif self.t in ("pi", "e", "x", *REG_TOKENS) or self.t[0].isdigit():
                arg = self.unary()
            else:
                raise InputError(tr("latex.err.need_log_arg_braces"), self.p)
            return Node("logbase", (base, arg), pos=p)
        if t in FUNCTIONS:
            if self.t == "{":
                arg = self.group("{", "}")
            elif self.t == "(":
                arg = self.group("(", ")")
            elif self.t in ("pi", "e", "x", "i", "oo", *REG_TOKENS) or self.t[0].isdigit():
                arg = self.unary()
            else:
                raise InputError(tr("latex.err.need_func_arg_braces"), self.p)
            return Node(t, (arg,), pos=p)
        raise InputError(tr("latex.err.out_of_scope"), p)


def el(tag, *children, text=None):
    e = ET.Element(tag)
    e.text = text
    e.extend(children)
    return e


def wrap(e):
    root = el("math", e)
    root.set("xmlns", NS)
    root.set("display", "block")
    return ET.tostring(root, encoding="unicode")


def input_ml(n):
    k = n.kind
    ch = [input_ml(v) for v in n.args]
    op = lambda t: el("mo", text=t)
    if k == "num":
        return el("mn", text=n.value)
    if k == "reg":
        return el("mi", text=n.value)
    if k in ("x", "e", "pi", "i", "oo"):
        return el("mi", text={"pi": "π", "oo": "∞"}.get(k, k))
    if k == "frac":
        return el("mfrac", *ch)
    if k == "^":
        return el("msup", *ch)
    if k == "sqrt":
        return el("msqrt", *ch)
    if k == "root":
        return el("mroot", *ch)
    if k == "abs":
        return el("mrow", op("|"), ch[0], op("|"))
    if k == "logbase":
        return el("mrow", el("msub", el("mi", text="log"), ch[0]), op("⁡"), op("("), ch[1], op(")"))
    if k == "group":
        return ch[0]
    if k == "paren":
        return el("mrow", op("("), ch[0], op(")"))
    if k.startswith("u"):
        return el("mrow", op(k[1:].replace("-", "−")), ch[0])
    if k in FUNCTIONS:
        return el("mrow", el("mi", text=k), op("⁡"), op("("), ch[0], op(")"))
    return el("mrow", ch[0], op({"eq": "=", "implicit": "⁢", "*": "×", "-": "−"}.get(k, k)), ch[1])


def expression_element(v):
    if getattr(v, "is_Relational", False):
        op_char = {"<": "<", ">": ">", "<=": "≤", ">=": "≥", "==": "=", "!=": "≠"}[v.rel_op]
        return el("mrow", expression_element(v.lhs), el("mo", text=op_char), expression_element(v.rhs))
    if isinstance(v, s.Contains):
        return el("mrow", expression_element(v.args[0]), el("mo", text="∈"), expression_element(v.args[1]))
    if v.func in (s.And, s.Or):
        nodes = []
        for arg in v.args:
            if nodes:
                nodes.append(el("mo", text="∧" if v.func == s.And else "∨"))
            nodes.append(expression_element(arg))
        return el("mrow", *nodes)
    from .mathml_tree import PresentationTreePrinter

    return PresentationTreePrinter().element(v)


def expression_ml(v):
    return wrap(expression_element(v))


def evaluate_tree(n, conditions, angle_unit="rad"):
    k = n.kind
    if k == "num":
        return s.Rational(n.value.replace(",", "."))
    if k == "reg":
        return _lookup_register(n.value)
    if k == "pi":
        return s.pi
    if k == "e":
        return s.E
    if k == "i":
        return s.I
    if k == "oo":
        return s.oo
    if k == "x":
        return X

    args_eval = [evaluate_tree(v, conditions, angle_unit=angle_unit) for v in n.args]
    a = args_eval[0]
    other = args_eval[1:]
    is_deg = str(angle_unit).lower() == "deg"

    def restrict(cond):
        if cond == s.false:
            raise InputError(tr("latex.err.undefined_in_reals"), n.pos)
        if cond != s.true and cond not in conditions:
            conditions.append(cond)

    if k == "eq":
        return (a, other[0])
    if k in ("paren", "group", "u+"):
        return a
    if k == "u-":
        return -a
    if k == "abs":
        return s.Abs(a)
    if k == "sqrt":
        restrict(s.Ge(a, 0))
        return s.sqrt(a)
    if k == "root":
        deg = other[0]
        if not deg.is_Integer or int(deg) < 2 or int(deg) > 12:
            raise InputError(tr("latex.err.root_degree_range"), n.pos)
        d_int = int(deg)
        if d_int % 2 == 0:
            restrict(s.Ge(a, 0))
            return s.root(a, d_int)
        if a.is_number and a.is_real is True:
            return s.real_root(a, d_int)
        return s.root(a, d_int)
    if k == "logbase":
        arg = other[0]
        restrict(s.Gt(a, 0))
        restrict(s.Ne(a, 1))
        restrict(s.Gt(arg, 0))
        return s.log(arg, a)
    if k in FUNCTIONS:
        if k in ("ln", "log"):
            restrict(s.Gt(a, 0))
            return FUNCTIONS[k](a)
        if k in _TRIG_DIRECT:
            rad_arg = a * s.pi / 180 if is_deg else a
            if k == "tan":
                restrict(s.Ne(s.cos(rad_arg), 0))
            elif k == "cot":
                restrict(s.Ne(s.sin(rad_arg), 0))
            return FUNCTIONS[k](rad_arg)
        if k in _TRIG_INVERSE:
            if k in ("arcsin", "asin", "arccos", "acos"):
                restrict(s.Ge(a, -1))
                restrict(s.Le(a, 1))
            res = FUNCTIONS[k](a)
            return res * 180 / s.pi if is_deg else res
        return FUNCTIONS[k](a)

    b = other[0]
    if k == "+":
        return a + b
    if k == "-":
        return a - b
    if k in ("implicit", "*"):
        return a * b
    if k in ("frac", "/"):
        restrict(s.Ne(b, 0))
        return a / b
    if k == "^":
        if b.is_Integer:
            if abs(int(b)) > 32:
                raise InputError(tr("latex.err.int_exp_range"), n.pos)
            if b <= 0:
                restrict(s.Ne(a, 0))
            if (
                a.is_Rational
                and max(abs(int(a.p)).bit_length(), int(a.q).bit_length()) * abs(int(b)) > 1024
            ):
                raise InputError(tr("latex.err.power_overflow"), n.pos)
            return a**b
        if b.free_symbols:
            restrict(s.Gt(a, 0))
            return a**b
        if b.is_Rational:
            if abs(int(b.p)) > 16 or int(b.q) > 12:
                raise InputError(tr("latex.err.rat_exp_overflow"), n.pos)
            if b <= 0:
                restrict(s.Ne(a, 0))
            if int(b.q) % 2 == 0:
                restrict(s.Ge(a, 0))
            elif a.is_number and a.is_real is True:
                return s.real_root(a, int(b.q)) ** int(b.p)
            return a**b
        restrict(s.Gt(a, 0))
        return a**b
    raise AssertionError(k)


@dataclass(frozen=True)
class Report:
    source: str
    mode: str
    spoken: str
    latex: str
    input_math: str
    result_math: str
    conditions: tuple
    exact_value: object = None
    is_decimal: bool = False

    def clipboard_mathml(self):
        if not self.conditions:
            return self.result_math

        def content(markup):
            root = ET.fromstring(markup)
            for node in root.iter():
                node.tag = node.tag.rsplit("}", 1)[-1]
            return el("mrow", *list(root))

        res_label = tr("latex.label_result")
        cond_label = tr("latex.label_condition")
        rows = [el("mtr", el("mtd", el("mtext", text=res_label)), el("mtd", content(self.result_math)))]
        for _, constraint in self.conditions:
            rows.append(
                el("mtr", el("mtd", el("mtext", text=cond_label)), el("mtd", content(constraint)))
            )
        return wrap(el("mtable", *rows))

    def approximate(self):
        if self.exact_value is None:
            return self
        from .result_view import get_decimal_places

        val = self.exact_value.evalf(get_decimal_places())
        note = self.spoken.partition("\n")[2]
        conditions = self.latex.partition(r"\quad (")[2]
        return replace(
            self,
            spoken=VietnameseFormatter().format_expression(val) + ("\n" + note if note else ""),
            latex=s.latex(val) + (r"\quad (" + conditions if conditions else ""),
            result_math=expression_ml(val),
            is_decimal=True,
        )


def check_size(tree):
    def cost(n):
        c = [cost(i) for i in n.args]
        if n.kind == "^":
            exp_node = n.args[1]
            if exp_node.kind == "num":
                exp_val = s.Rational(exp_node.value.replace(",", "."))
                factor = min(32, max(1, int(abs(exp_val))))
            elif exp_node.kind == "u-" and exp_node.args[0].kind == "num":
                exp_val = s.Rational(exp_node.args[0].value.replace(",", "."))
                factor = min(32, max(1, int(abs(exp_val))))
            else:
                factor = 4
            amount = factor * c[0] + c[1]
        else:
            amount = 1 + sum(c)
        if amount > 240:
            raise InputError(tr("latex.err.too_complex"), n.pos)
        return amount

    cost(tree)


def _filter_finite_roots(roots, conds, lhs, rhs):
    valid = []
    diff = lhs - rhs
    for r in roots:
        if r.is_real is False:
            continue
        rejected = False
        for c in conds:
            chk = s.simplify(eval_real_at(c, X, r))
            if chk == s.false:
                rejected = True
                break
            if chk != s.true:
                try:
                    num_chk = eval_real_at(c, X, r.evalf(18))
                    if num_chk == s.false:
                        rejected = True
                        break
                except Exception:
                    pass
        if rejected:
            continue
        try:
            residual = s.simplify(eval_real_at(diff, X, r))
            if residual != 0:
                if abs(complex(residual.evalf(18))) > 1e-9:
                    continue
        except Exception:
            continue
        valid.append(r)
    return valid


def calculate(source, mode, offset=0, angle_unit=None):
    unit = angle_unit if angle_unit is not None else _get_angle_unit()
    tree = Parser(source, offset=offset).parse()
    conds = []
    formatter_obj = VietnameseFormatter()
    fmt = formatter_obj.format_expression
    norm_mode = normalize_mode(mode)

    if norm_mode is None:
        raise ValueError(tr("latex.err.invalid_mode"))
    if (norm_mode == MODE_SOLVE_REAL) != (tree.kind == "eq"):
        raise InputError(
            tr("latex.err.mode_eq_mismatch"),
            tree.pos,
        )

    check_size(tree)
    value = evaluate_tree(tree, conds, angle_unit=unit)

    mapped = []
    condition_tex = []
    for cond in conds:
        if (
            cond.func is s.Ne
            and cond.rhs == 0
            and cond.lhs.is_polynomial(X)
            and s.degree(cond.lhs, X) == 1
        ):
            poly = s.Poly(cond.lhs, X)
            cond = s.Ne(X, -poly.nth(0) / poly.nth(1))
        condition_tex.append(s.latex(cond))
        mapped.append((fmt(cond), expression_ml(cond)))

    if norm_mode == MODE_SOLVE_REAL:
        lhs, rhs = value
        diff = lhs - rhs
        roots = None
        canceled = s.cancel(diff)
        num, den = s.fraction(canceled)
        if num.is_polynomial(X) and den.is_polynomial(X) and max(s.degree(num, X), s.degree(den, X)) <= 4:
            roots = s.solveset(num, X, domain=s.S.Reals)
        else:
            try:
                roots = s.solveset(diff, X, domain=s.S.Reals)
            except Exception:
                roots = None
            if roots is None or isinstance(roots, s.ConditionSet):
                try:
                    solved_list = s.solve(s.Eq(lhs, rhs), X)
                    real_candidates = [r for r in solved_list if r.is_real is not False]
                    roots = s.FiniteSet(*real_candidates)
                except Exception as exc:
                    raise InputError(tr("latex.err.no_explicit_sol_eq"), tree.pos) from exc

        if roots == s.S.Reals:
            dom = s.S.Reals
            for c in conds:
                dom = dom.intersect(condition_set(c, X))
            ans = dom
            spoken = (
                tr("latex.sol.all_reals_in_domain", domain=formatter_obj.format_set(dom))
                if dom != s.EmptySet
                else tr("latex.sol.no_real")
            )
        elif roots == s.EmptySet:
            ans = roots
            spoken = tr("latex.sol.no_real")
        elif isinstance(roots, s.FiniteSet):
            valid = _filter_finite_roots(roots, conds, lhs, rhs)
            ans = s.FiniteSet(*valid)
            spoken = (
                tr("latex.sol.finite_roots", roots="; ".join(fmt(r) for r in valid))
                if valid
                else tr("latex.sol.no_real")
            )
        elif isinstance(roots, s.Set) and not isinstance(roots, s.ConditionSet):
            dom = roots
            for c in conds:
                dom = dom.intersect(condition_set(c, X))
            ans = dom
            spoken = (
                tr("latex.sol.solution_set", domain=formatter_obj.format_set(dom))
                if dom != s.EmptySet
                else tr("latex.sol.no_real")
            )
        else:
            raise InputError(tr("latex.err.no_explicit_sol"), tree.pos)

        latex = r"x \in " + s.latex(ans)
        out = wrap(el("mrow", el("mi", text="x"), el("mo", text="∈"), expression_element(ans)))
    else:
        if norm_mode == MODE_EVAL and value.free_symbols:
            raise InputError(tr("latex.err.has_var_x"), tree.pos)
        ans = s.simplify(value)
        if ans.has(s.zoo, s.nan) or ans.is_real is False:
            raise InputError(tr("latex.err.result_undefined_reals"), tree.pos)
        spoken = fmt(ans)
        latex = s.latex(ans)
        out = expression_ml(ans)

    if mapped:
        spoken += "\n" + tr("latex.conditions_line", conds="; ".join(m[0] for m in mapped))
        latex += r"\quad (" + r",\; ".join(condition_tex) + ")"

    exact_val = (
        ans
        if isinstance(ans, s.Expr)
        and ans.is_number
        and ans.is_finite is True
        and not (ans.is_Integer or ans.is_Float)
        else None
    )
    return Report(
        source,
        get_mode_label(norm_mode),
        spoken,
        latex,
        wrap(input_ml(tree)),
        out,
        tuple(mapped),
        exact_val,
    )


def html_document(report):
    from html import escape
    from .result_view import _get_angle_unit_label, get_decimal_places, render_report_html

    expr_label = escape(tr("latex.label_expression"))
    res_label = escape(tr("latex.label_result"))
    problem_html = f'<ul class="math-list"><li><strong>{expr_label}: </strong>{report.input_math}</li></ul>'
    result_html = f'<ul class="math-list"><li><strong>{res_label}: </strong>{report.result_math}</li></ul>'

    cond_html = ""
    if report.conditions:
        cond_items = []
        total = len(report.conditions)
        for idx, (_, cond_ml) in enumerate(report.conditions, 1):
            lbl = (
                tr("latex.label_condition_num", index=idx)
                if total > 1
                else tr("latex.label_condition")
            )
            cond_items.append(f"<li><strong>{escape(lbl)}: </strong>{cond_ml}</li>")
        cond_html = '<ul class="math-list">' + "".join(cond_items) + "</ul>"

    digits = get_decimal_places()
    mode_display = get_mode_label(report.mode)
    mode_note = (
        tr("result.mode_decimal", digits=digits)
        if getattr(report, "is_decimal", False)
        else tr("result.mode_exact")
    )
    context_items = (
        tr("latex.context_mode", mode=mode_display),
        tr("result.context_angle", unit=_get_angle_unit_label()),
        mode_note,
    )

    return render_report_html(
        title=tr("latex.html_title", mode=mode_display),
        problem_html=problem_html,
        result_html=result_html,
        context_items=context_items,
        meta_html=cond_html,
        meta_heading=tr("latex.domain_heading"),
        latex_code=report.latex,
        spoken_text=report.spoken,
        extra_details=((tr("latex.raw_source_summary"), report.source),),
    )
