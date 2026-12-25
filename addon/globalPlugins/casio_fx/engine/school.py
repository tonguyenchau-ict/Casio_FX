# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from collections import Counter
from collections.abc import Mapping
from fractions import Fraction
import ast
import math
import re
import sympy as s
from sympy.core.relational import Relational as _SympyRelational
from ..i18n import tr
from .catalog import (
    SCHOOL_SPECS,
    UNIT_CODES,
    get_school_entry,
    get_unit_label,
    resolve_school_choice,
    resolve_unit_code,
)
from .formatter import VietnameseFormatter

if not hasattr(s, "Relational"):
    s.Relational = _SympyRelational

X = s.Symbol("x", real=True)
_TASK_FUNCS = {}
_REG_NAMES = frozenset({"Ans", "A", "B", "C", "D"})
_IMPLICIT_AFTER_DIGIT = re.compile(
    r"(?<=\d)(?=(?:sin|cos|tan|cot|asin|acos|atan|arcsin|arccos|arctan|sqrt|root|log|ln|exp|abs|Abs|sinh|cosh|tanh|pi|oo|Ans|x|E|[ABCD](?![A-Za-z]))\b|\()"
)
_IMPLICIT_LEGACY_VAR = re.compile(r"(?<=\d)(?=[a-df-zA-DF-Z](?![A-Za-z]))")
_IMPLICIT_CLOSING = re.compile(r"(?<=\))(?=\(|[A-Za-z\d])")
_IMPLICIT_ATOM_PAREN = re.compile(r"\b(x|pi|Ans|E|[ABCD])(?=\()")


class _LocalizedTasksRegistry(Mapping):
    def __getitem__(self, key):
        func = _TASK_FUNCS[key]
        group, title, fields = get_school_entry(key)
        return (group, title, fields, func)

    def __iter__(self):
        return iter(_TASK_FUNCS)

    def __len__(self):
        return len(_TASK_FUNCS)

    def __contains__(self, key):
        return key in _TASK_FUNCS


TASKS = _LocalizedTasksRegistry()


def task(name=None):
    def register(f):
        key = name or f.__name__
        if key not in SCHOOL_SPECS:
            raise KeyError(f"Task '{key}' missing from catalog.SCHOOL_SPECS")
        _TASK_FUNCS[key] = f
        return f

    if callable(name):
        fn = name
        name = None
        return register(fn)
    return register


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _lookup_register(name):
    try:
        from .calculator import HistoryManager

        return HistoryManager.get_symbol_value(name, s)
    except Exception:
        return s.Integer(0)


def _default_angle_unit():
    try:
        import config

        unit = str(config.conf["casio_fx"]["angleUnit"]).lower()
        return "deg" if unit == "deg" else "rad"
    except Exception:
        return "rad"


def number(text):
    raw = text.strip()
    if raw in _REG_NAMES:
        val = _lookup_register(raw)
        require(val.is_Rational, tr("school.err.reg_not_rational", reg=raw))
        return s.Rational(val)
    cleaned = raw.replace(",", ".")
    require(
        len(cleaned) <= 80
        and re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?", cleaned),
        tr("school.err.need_number"),
    )
    a, sep, b = cleaned.partition("/")
    require(not sep or int(b) != 0, tr("school.err.denom_nonzero"))
    return s.Rational(Fraction(a)) / (int(b) if sep else 1)


def integer(text):
    a = number(text)
    require(a.is_integer, tr("school.err.need_integer"))
    return int(a)


def _real_nth_root(rad, deg):
    require(deg.is_Integer and 2 <= int(deg) <= 12, tr("school.err.root_deg_range"))
    d_int = int(deg)
    if d_int % 2 == 0:
        require(
            rad.is_real is not False and (not rad.is_number or rad >= 0),
            tr("school.err.even_root_nonneg"),
        )
        return s.root(rad, d_int)
    if rad.is_number and rad.is_real is True:
        return s.real_root(rad, d_int)
    return s.root(rad, d_int)


def expr(text, legacy=False, angle_unit=None):
    cleaned = text.strip().replace("^", "**").replace("π", "pi").replace("−", "-")
    require(0 < len(cleaned) <= 200, tr("school.err.expr_length"))
    cleaned = _IMPLICIT_AFTER_DIGIT.sub("*", cleaned)
    cleaned = _IMPLICIT_CLOSING.sub("*", cleaned)
    cleaned = _IMPLICIT_ATOM_PAREN.sub(r"\1*", cleaned)
    if legacy:
        cleaned = _IMPLICIT_LEGACY_VAR.sub("*", cleaned)
    tree = ast.parse(cleaned, mode="eval")
    unit = angle_unit if angle_unit is not None else _default_angle_unit()
    is_deg = str(unit).lower() == "deg"

    def _deg_in(fn):
        return (lambda arg: fn(arg * s.pi / 180)) if is_deg else fn

    def _deg_out(fn):
        return (lambda arg: fn(arg) * 180 / s.pi) if is_deg else fn

    funcs = {
        "sin": _deg_in(s.sin),
        "cos": _deg_in(s.cos),
        "tan": _deg_in(s.tan),
        "cot": _deg_in(s.cot),
        "asin": _deg_out(s.asin),
        "acos": _deg_out(s.acos),
        "atan": _deg_out(s.atan),
        "arcsin": _deg_out(s.asin),
        "arccos": _deg_out(s.acos),
        "arctan": _deg_out(s.atan),
        "sqrt": s.sqrt,
        "log": s.log,
        "ln": s.log,
        "exp": s.exp,
        "abs": s.Abs,
        "Abs": s.Abs,
        "sinh": s.sinh,
        "cosh": s.cosh,
        "tanh": s.tanh,
    }

    def visit(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            seg = ast.get_source_segment(cleaned, n)
            return s.Rational(str(n.value)) if "e" in seg.lower() else number(seg)
        if isinstance(n, ast.Name):
            if n.id in _REG_NAMES:
                return _lookup_register(n.id)
            if n.id in ("x", "pi", "E", "oo"):
                return {"x": X, "pi": s.pi, "E": s.E, "oo": s.oo}[n.id]
            if legacy:
                if n.id in ("I", "i"):
                    return s.I
                if n.id == "e":
                    return s.E
                if len(n.id) == 1 and n.id.isalpha():
                    return s.Symbol(n.id, real=True)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            return visit(n.operand) * (-1 if isinstance(n.op, ast.USub) else 1)
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and not n.keywords
        ):
            if n.func.id == "log" and len(n.args) == 2:
                return s.log(visit(n.args[0]), visit(n.args[1]))
            if n.func.id == "root" and len(n.args) == 2:
                return _real_nth_root(visit(n.args[0]), visit(n.args[1]))
            if n.func.id in funcs and len(n.args) == 1:
                return funcs[n.func.id](visit(n.args[0]))
        if isinstance(n, ast.BinOp):
            a, b = visit(n.left), visit(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                require(b != 0, tr("school.err.div_zero"))
                return a / b
            if isinstance(n.op, ast.Pow):
                require(
                    not b.is_number or (b.is_real and abs(b) <= 100),
                    tr("school.err.const_exp_range"),
                )
                return a**b
        raise ValueError(tr("school.err.unsupported_expr_sym"))

    return visit(tree.body)


def result(key, values):
    return format_rows(_TASK_FUNCS[key](*values))


def format_rows(rows):
    fmt = VietnameseFormatter()
    raw = []
    speech = []
    for name, value in rows:
        raw.append(f"{name}: {value}")
        speech.append(
            f"{name}: " + (value if isinstance(value, str) else fmt.format_expression(s.sympify(value)))
        )
    return "\n".join(raw), "\n".join(speech)


@task
def division(a, b):
    a, b = integer(a), integer(b)
    require(a >= 0 and b > 0, tr("school.err.div_bounds"))
    q, r = divmod(a, b)
    return [
        (tr("school.out.quotient"), q),
        (tr("school.out.remainder"), r),
        (tr("school.out.check"), f"{a} = {b} × {q} + {r}"),
    ]


@task
def fraction(a, b):
    a, b = integer(a), integer(b)
    require(b != 0, tr("school.err.denom_nonzero"))
    v = s.Rational(a, b)
    q, r = divmod(abs(v.p), v.q)
    if q and r:
        body = tr("school.out.mixed_pos", q=q, r=r, den=v.q)
    elif r:
        body = tr("math.rational", p=r, q=v.q)
    else:
        body = str(q)
    mixed = tr("school.out.mixed_neg", body=body) if v < 0 else body
    return [
        (tr("school.out.gcd_full"), math.gcd(a, b)),
        (tr("school.out.reduced_frac"), v),
        (tr("school.out.mixed_label"), mixed),
    ]


@task
def gcd_lcm(a, b):
    a, b = integer(a), integer(b)
    require(a or b, tr("school.err.both_zero"))
    g = math.gcd(a, b)
    return [(tr("school.out.gcd"), g), (tr("school.out.lcm"), abs(a * b) // g)]


@task
def common(a, b):
    a, b = number(a), number(b)
    m = s.ilcm(a.q, b.q)
    n1, n2 = int(a * m), int(b * m)
    s1 = tr("math.neg_rational", p=-n1, q=m) if n1 < 0 else tr("math.rational", p=n1, q=m)
    s2 = tr("math.neg_rational", p=-n2, q=m) if n2 < 0 else tr("math.rational", p=n2, q=m)
    return [
        (tr("school.out.common_den"), m),
        (tr("school.out.first_frac"), s1),
        (tr("school.out.second_frac"), s2),
    ]


@task
def percent(a, b, mode):
    a, b = number(a), number(b)
    mode_code = resolve_school_choice("percent", 2, mode)
    if mode_code == "pct_of":
        return [(tr("school.out.value"), a * b / 100)]
    require(b != 0, tr("school.err.compare_nonzero"))
    return [(tr("school.out.percent_rate"), 100 * a / b)]


UNITS = {}
for _dim_idx, _unit_group in enumerate((
    {"mm": 1, "cm": 10, "dm": 100, "m": 1000, "km": 1000000},
    {"mg": 1, "g": 1000, "kg": 1000000, "ton": 10**9},
    {"s": 1, "min": 60, "h": 3600, "day": 86400},
)):
    for _u_code, _scale in _unit_group.items():
        UNITS[_u_code] = (_dim_idx, _scale)
        if _dim_idx == 0:
            for _pow in (2, 3):
                UNITS[_u_code + str(_pow)] = (_pow + 2, _scale**_pow)
UNITS.update({"ml": UNITS["cm3"], "l": UNITS["dm3"], "ha": (4, 10000 * 1000**2)})
UNITS.update({
    "tấn": UNITS["ton"],
    "giây": UNITS["s"],
    "phút": UNITS["min"],
    "giờ": UNITS["h"],
    "ngày": UNITS["day"],
})


@task
def units(a, u, v):
    u_code = resolve_unit_code(u)
    v_code = resolve_unit_code(v)
    require(u_code in UNITS and v_code in UNITS, tr("school.err.unsupported_unit"))
    require(UNITS[u_code][0] == UNITS[v_code][0], tr("school.err.same_unit_type"))
    v_label = get_unit_label(v_code)
    return [(tr("school.out.value_in_unit", unit=v_label), number(a) * UNITS[u_code][1] / UNITS[v_code][1])]


@task
def polynomial(t, mode):
    f = expr(t, angle_unit="rad")
    require(f.is_polynomial(X), tr("school.err.need_poly_x"))
    mode_code = resolve_school_choice("polynomial", 1, mode)
    return [(tr("result.default_row_label"), s.expand(f) if mode_code == "expand" else s.factor(f))]


@task
def rational(a, b):
    a, b = expr(a, angle_unit="rad"), expr(b, angle_unit="rad")
    require(
        a.is_polynomial(X) and b.is_polynomial(X) and b != 0,
        tr("school.err.need_rational_polys"),
    )
    roots = s.solveset(b, X, domain=s.S.Reals)
    fmt = VietnameseFormatter()
    if roots is s.S.EmptySet:
        cond_str = tr("school.out.all_reals")
    elif isinstance(roots, s.FiniteSet):
        cond_str = tr("school.out.x_not_equal", vals="; ".join(fmt.format_expression(r) for r in roots))
    else:
        cond_str = fmt.format_set(s.Complement(s.S.Reals, roots))
    return [(tr("school.out.condition"), cond_str), (tr("school.out.simplified_rat"), s.cancel(a / b))]


@task
def sequence(a, d, n, mode):
    a, d, n = number(a), number(d), integer(n)
    require(1 <= n <= 1000, tr("school.err.seq_n_range"))
    mode_code = resolve_school_choice("sequence", 3, mode)
    if mode_code == "arith":
        u = a + (n - 1) * d
        total = n * (a + u) / 2
    else:
        u = a * d ** (n - 1)
        total = n * a if d == 1 else a * (1 - d**n) / (1 - d)
    return [(tr("school.out.nth_term"), u), (tr("school.out.sum_n_terms"), total)]


@task
def interest(a, r, n):
    a, r, n = number(a), number(r), integer(n)
    require(a >= 0 and r >= -100 and 0 <= n <= 1000, tr("school.err.interest_bounds"))
    v = a * (1 + r / 100) ** n
    return [
        (tr("school.out.total_amount"), v.evalf(12)),
        (tr("school.out.interest_earned"), (v - a).evalf(12)),
    ]


@task
def triangle(a, b):
    a, b = number(a), number(b)
    require(min(a, b) > 0, tr("school.err.legs_positive"))
    c = s.sqrt(a * a + b * b)
    return [
        (tr("school.out.hypotenuse"), c),
        (tr("school.out.perimeter"), a + b + c),
        (tr("school.out.area"), a * b / 2),
    ]


@task
def box(a, b, h):
    a, b, h = map(number, (a, b, h))
    require(min(a, b, h) > 0, tr("school.err.dims_positive"))
    return [
        (tr("school.out.surface_area"), 2 * (a * b + b * h + h * a)),
        (tr("school.out.volume"), a * b * h),
    ]


def point(t):
    return [number(v) for v in t.split(";")]


@task
def midpoint(a, b):
    a, b = point(a), point(b)
    require(len(a) == len(b) in (2, 3), tr("school.err.midpoint_dims"))
    return [(tr("school.out.distance"), s.sqrt(sum((i - j) ** 2 for i, j in zip(a, b))))] + [
        (tr("school.out.midpoint_coord", axis=t), (i + j) / 2) for t, i, j in zip("xyz", a, b)
    ]


@task
def probability(a, b):
    a, b = integer(a), integer(b)
    require(0 <= a <= b and b > 0, tr("school.err.prob_bounds"))
    return [(tr("school.out.probability"), s.Rational(a, b))]


@task
def bayes(p, u, v):
    p, u, v = map(number, (p, u, v))
    require(all(0 <= i <= 1 for i in (p, u, v)), tr("school.err.prob_unit_interval"))
    b = p * u + (1 - p) * v
    require(b > 0, tr("school.err.pb_zero"))
    return [
        (tr("school.out.prob_b"), b),
        (tr("school.out.prob_a_given_b"), p * u / b),
    ]


def _compute_stats(counts):
    items = sorted(counts.items())
    n = sum(counts.values())
    m = sum(v * k for v, k in items) / n
    ss = sum((v - m) ** 2 * k for v, k in items)

    def at(i):
        for v, k in items:
            if i < k:
                return v
            i -= k

    def median(start, size):
        return (at(start + (size - 1) // 2) + at(start + size // 2)) / 2

    out = {
        "count": n,
        "mean": m,
        "median": median(0, n),
        "range": items[-1][0] - items[0][0],
        "pop_var": ss / n,
        "pop_sd": s.sqrt(ss / n),
    }
    if n > 1:
        out["q1"] = median(0, n // 2)
        out["q3"] = median((n + 1) // 2, n // 2)
        out["sample_var"] = ss / (n - 1)
        out["sample_sd"] = s.sqrt(ss / (n - 1))
    return out


def stats_rows(counts):
    st = _compute_stats(counts)
    rows = [
        (tr("school.stats.count"), st["count"]),
        (tr("school.stats.mean"), st["mean"]),
        (tr("school.stats.median"), st["median"]),
        (tr("school.stats.range"), st["range"]),
        (tr("school.stats.pop_var"), st["pop_var"]),
        (tr("school.stats.pop_sd"), st["pop_sd"]),
    ]
    if st["count"] > 1:
        rows += [
            ("Q1", st["q1"]),
            ("Q3", st["q3"]),
            (tr("school.stats.sample_var"), st["sample_var"]),
            (tr("school.stats.sample_sd"), st["sample_sd"]),
        ]
    return rows


@task
def statistics(data):
    sep = ";" if ";" in data else ","
    parts = [t for t in data.split(sep) if t.strip()]
    require(bool(parts), tr("school.err.need_one_datum"))
    return stats_rows(Counter(number(t) for t in parts))


@task
def frequency(v, k):
    vs = point(v)
    ks = [integer(i) for i in k.split(";")]
    require(len(vs) == len(ks) and min(ks) > 0, tr("school.err.freq_mismatch"))
    c = Counter()
    for a, b in zip(vs, ks):
        c[a] += b
    return [(tr("school.out.freq_item", val=val), cnt) for val, cnt in sorted(c.items())] + stats_rows(c)


@task
def calculus(t, mode):
    f = expr(t, angle_unit="rad")
    mode_code = resolve_school_choice("calculus", 1, mode)
    if mode_code == "diff":
        return [(tr("school.out.deriv_x"), s.simplify(s.diff(f, X)))]
    v = s.integrate(f, X)
    require(not v.has(s.Integral), tr("school.err.no_antideriv"))
    return [
        (tr("school.out.one_antideriv"), v),
        (tr("school.out.antideriv_family"), tr("school.out.antideriv_note")),
    ]


@task
def limits(t, a, d):
    f, a = expr(t, angle_unit="rad"), expr(a, angle_unit="rad")
    require(not a.free_symbols and a.is_extended_real, tr("school.err.limit_point_real"))
    dir_code = resolve_school_choice("limits", 2, d) or "two_sided"

    def side(direction):
        if f.has(s.log) or any(p.exp.is_Rational and p.exp.q % 2 == 0 for p in f.atoms(s.Pow)):
            from sympy.calculus.util import continuous_domain

            domain = continuous_domain(f, X, s.S.Reals)
            region = s.Interval.open(-s.oo, a) if direction == "-" else s.Interval.open(a, s.oo)
            if a in (s.oo, -s.oo):
                exists = domain.sup == s.oo if a == s.oo else domain.inf == -s.oo
            else:
                side_domain = domain.intersect(region)
                exists = side_domain != s.EmptySet and a in side_domain.closure
            require(exists, tr("school.err.limit_no_domain"))
        v = s.limit(f, X, a, dir=direction)
        require(
            not v.has(s.Limit, s.AccumBounds) and v.is_extended_real is True,
            tr("school.err.limit_undefined_dir"),
        )
        return v

    if a in (s.oo, -s.oo):
        lbl = tr("school.out.lim_pos_inf") if a == s.oo else tr("school.out.lim_neg_inf")
        return [(lbl, side("-" if a == s.oo else "+"))]
    if dir_code == "left":
        return [(tr("school.out.lim_left_side"), side("-"))]
    if dir_code == "right":
        return [(tr("school.out.lim_right_side"), side("+"))]
    l, r = side("-"), side("+")
    same = l.equals(r)
    return [
        (tr("school.out.lim_left"), l),
        (tr("school.out.lim_right"), r),
        (
            tr("school.out.lim_two_sided"),
            l if same else tr("school.out.dne") if same is False else tr("school.out.undetermined"),
        ),
    ]


@task
def variation(t):
    f = expr(t, angle_unit="rad")
    require(f.is_polynomial(X) and 1 <= s.degree(f, X) <= 4, tr("school.err.var_deg_1_4"))
    d = s.diff(f, X)
    require(all(v.is_Rational for v in s.Poly(f, X).all_coeffs()), tr("school.err.var_rat_coeffs"))
    roots = list(dict.fromkeys(s.real_roots(d)))
    bounds = [-s.oo] + roots + [s.oo]
    rows = [
        (tr("school.out.domain"), tr("school.out.all_reals")),
        (tr("school.out.derivative"), d),
    ]
    prev = None
    say = VietnameseFormatter().format_expression
    for a, b in zip(bounds, bounds[1:]):
        mid = (
            0
            if a == -s.oo and b == s.oo
            else b - 1
            if a == -s.oo
            else a + 1
            if b == s.oo
            else (a + b) / 2
        )
        up = bool(d.subs(X, mid) > 0)
        if prev is not None and prev != up:
            rows.extend([
                (tr("school.out.local_min_x") if up else tr("school.out.local_max_x"), a),
                (tr("school.out.extremum_val"), s.simplify(f.subs(X, a))),
            ])
        rows.append((
            tr("school.out.interval_from_to", a=say(a), b=say(b)),
            tr("school.out.increasing") if up else tr("school.out.decreasing"),
        ))
        prev = up
    return rows


@task
def grouped(v, k):
    edges = point(v)
    ks = [integer(i) for i in k.split(";")]
    require(
        len(edges) == len(ks) + 1
        and all(a < b for a, b in zip(edges, edges[1:]))
        and min(ks) >= 0
        and sum(ks) > 0,
        tr("school.err.grouped_bounds"),
    )
    n = sum(ks)
    rows = []
    counts = {}
    for a, b, f in zip(edges, edges[1:], ks):
        rows.append((tr("school.out.class_freq", a=a, b=b), f))
        if f:
            counts[(a + b) / 2] = f
    st = _compute_stats(counts)
    rows += [
        (tr("school.out.total_freq"), n),
        (tr("school.out.approx_midpoint", name=tr("school.stats.mean")), st["mean"]),
        (tr("school.out.approx_midpoint", name=tr("school.stats.pop_var")), st["pop_var"]),
        (tr("school.out.approx_midpoint", name=tr("school.stats.pop_sd")), st["pop_sd"]),
    ]
    for j in (1, 2, 3):
        pos = s.Rational(j * n, 4)
        cum = 0
        for a, b, f in zip(edges, edges[1:], ks):
            if f and pos <= cum + f:
                rows.append((tr("school.out.quartile_interp", j=j), a + (b - a) * (pos - cum) / f))
                break
            cum += f
    return rows


@task
def line(a, b):
    a, b = point(a), point(b)
    require(len(a) == len(b) == 2 and a != b, tr("school.err.line_distinct"))
    i, j = b[1] - a[1], a[0] - b[0]
    return [(tr("school.out.lhs_eq_zero"), i * X + j * s.Symbol("y") - i * a[0] - j * a[1])]


@task
def plane(a, n):
    a, n = point(a), point(n)
    require(len(a) == len(n) == 3 and any(n), tr("school.err.plane_normal"))
    return [
        (
            tr("school.out.lhs_eq_zero"),
            s.expand(sum(k * (v - i) for k, v, i in zip(n, s.symbols("x y z"), a))),
        )
    ]


@task
def sphere(a, r):
    a, r = point(a), number(r)
    require(len(a) == 3 and r > 0, tr("school.err.sphere_bounds"))
    return [
        (tr("school.out.lhs"), sum((v - i) ** 2 for v, i in zip(s.symbols("x y z"), a))),
        (tr("school.out.rhs"), r * r),
    ]


@task
def exponential(a, b, mode):
    a, b = number(a), number(b)
    require(a > 0 and a != 1, tr("school.err.exp_base"))
    mode_code = resolve_school_choice("exponential", 2, mode)
    if mode_code == "exp_eq":
        return [
            (tr("school.out.condition"), tr("school.out.x_is_real")),
            (tr("school.out.solution"), s.simplify(s.log(b, a)) if b > 0 else tr("school.out.no_real_sol")),
        ]
    return [
        (tr("school.out.condition"), tr("school.out.x_gt_zero")),
        (tr("school.out.solution"), a**b),
    ]


@task
def asymptotes(a, b):
    a, b = expr(a, angle_unit="rad"), expr(b, angle_unit="rad")
    require(a.is_polynomial(X) and b.is_polynomial(X) and b != 0, tr("school.err.asym_polys"))
    p, q = s.fraction(s.cancel(a / b))
    roots = s.solveset(q, X, domain=s.S.Reals)
    rows = (
        [(tr("school.out.vert_asym_at"), v) for v in roots]
        if isinstance(roots, s.FiniteSet)
        else []
    )
    rows = rows or [
        (
            tr("school.out.vert_asym"),
            tr("school.out.none") if roots == s.EmptySet else tr("school.out.undetermined"),
        )
    ]
    poly = s.div(p, q, X)[0]
    deg = s.degree(poly, X)
    rows.append(
        (tr("school.out.horiz_asym_at"), poly)
        if deg <= 0
        else (tr("school.out.slant_asym_at"), poly)
        if deg == 1
        else (tr("school.out.horiz_slant_asym"), tr("school.out.none"))
    )
    return rows
