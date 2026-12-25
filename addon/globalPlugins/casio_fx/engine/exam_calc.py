# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import re
import sympy as s
from ..i18n import tr
from . import latex_math as lm
from .exam_read import source_xml, unwrap_with_offset


def parsed(t, offset=0):
    n = lm.Parser(t, offset=offset).parse()
    lm.check_size(n)
    conds = []
    if n.kind == "eq":
        raise lm.InputError(tr("exam_calc.err.need_expr_not_eq"), n.pos)
    return lm.evaluate_tree(n, conds, angle_unit="rad"), conds


def finite_bound(t, offset=0):
    v, _ = parsed(t, offset=offset)
    if v.free_symbols or v.is_real is not True or v.is_finite is not True:
        raise lm.InputError(tr("exam_calc.err.bound_finite_real"), offset)
    return v


def limit_point(t, offset=0):
    v, _ = parsed(t, offset=offset)
    if v.free_symbols or v.is_extended_real is not True:
        raise lm.InputError(tr("exam_calc.err.limit_point_real"), offset)
    return v


def arg_with_offset(t, base_offset):
    lead = len(t) - len(t.lstrip())
    s_trim = t[lead:]
    cur_off = base_offset + lead
    if not s_trim:
        raise lm.InputError(tr("exam_calc.err.missing_bound_or_sub"), cur_off)
    if s_trim[0] != "{":
        return s_trim[0], cur_off, s_trim[1:], cur_off + 1
    depth = 0
    for i, c in enumerate(s_trim):
        depth += (c == "{") - (c == "}")
        if not depth:
            return s_trim[1:i], cur_off + 1, s_trim[i + 1 :], cur_off + i + 1
    raise lm.InputError(tr("exam_calc.err.missing_bound_brace"), cur_off)


def bounds_with_offset(t, base_offset):
    lo = hi = None
    lo_off = hi_off = base_offset
    cur = t
    cur_off = base_offset
    for _ in range(2):
        lead = len(cur) - len(cur.lstrip())
        cur = cur[lead:]
        cur_off += lead
        if cur.startswith("_") and lo is None:
            lo, lo_off, cur, cur_off = arg_with_offset(cur[1:], cur_off + 1)
        elif cur.startswith("^") and hi is None:
            hi, hi_off, cur, cur_off = arg_with_offset(cur[1:], cur_off + 1)
        else:
            break
    if lo is None or hi is None:
        raise lm.InputError(tr("exam_calc.err.need_both_bounds"), base_offset)
    lead = len(cur) - len(cur.lstrip())
    return (lo, lo_off), (hi, hi_off), cur[lead:].rstrip(), cur_off + lead


def _dedup_set(st):
    if isinstance(st, s.Complement):
        u, ex = st.args
        return s.Complement(_dedup_set(u), _dedup_set(ex))
    if isinstance(st, s.Union):
        k_sym = s.Symbol("k", integer=True)
        seen = {}
        for part in st.args:
            norm = part
            if isinstance(part, s.ImageSet) and len(part.lamda.variables) == 1:
                norm = s.ImageSet(
                    s.Lambda(k_sym, part.lamda.expr.subs(part.lamda.variables[0], k_sym)),
                    part.base_set,
                )
            seen[str(norm)] = norm
        return s.Union(*seen.values())
    return st


def domain(conditions):
    dom = s.S.Reals
    for c in conditions:
        dom = dom.intersect(lm.condition_set(c, lm.X))
    return _dedup_set(dom)


def _interval_in_domain(interval, dom):
    res = interval.is_subset(dom)
    if res is not None:
        return res
    if isinstance(dom, s.Complement):
        universe, excluded = dom.args
        if not _interval_in_domain(interval, universe):
            return False
        inter = interval.intersect(excluded)
        if inter is s.S.EmptySet:
            return True
        if inter != s.S.EmptySet and not isinstance(inter, (s.Complement, s.Intersection)):
            return False
    if isinstance(dom, s.Intersection):
        return all(_interval_in_domain(interval, part) for part in dom.args)
    return False


def _can_approach(dom, a, d):
    if a == s.oo:
        inter = dom.intersect(s.Interval.open(0, s.oo))
        if inter == s.S.EmptySet:
            return False
        try:
            return inter.sup == s.oo
        except NotImplementedError:
            return True
    if a == -s.oo:
        inter = dom.intersect(s.Interval.open(-s.oo, 0))
        if inter == s.S.EmptySet:
            return False
        try:
            return inter.inf == -s.oo
        except NotImplementedError:
            return True

    region = s.Interval.open(a, s.oo) if d == "+" else s.Interval.open(-s.oo, a)
    sub_dom = dom.intersect(region)
    if sub_dom == s.S.EmptySet:
        return False
    try:
        return sub_dom.closure.contains(a) == s.true
    except NotImplementedError:
        near = (
            s.Interval.open(a, a + s.Rational(1, 16))
            if d == "+"
            else s.Interval.open(a - s.Rational(1, 16), a)
        )
        if isinstance(dom, s.Complement):
            univ, excl = dom.args
            if not _can_approach(univ, a, d):
                return False
            excl_near = near.intersect(excl)
            return isinstance(excl_near, s.FiniteSet) or excl_near == s.S.EmptySet
        if isinstance(dom, s.Intersection):
            return all(_can_approach(part, a, d) for part in dom.args)
        return True


def solve(source, mode):
    t, base_off = unwrap_with_offset(source)
    m = re.match(r"^(\\frac\{d\}\{dx\}|\\(?:int|lim|sum|prod)(?![A-Za-z]))", t)
    if not m:
        try:
            return lm.calculate(source, mode)
        except lm.InputError as exc:
            if r"\begin" in t:
                raise ValueError(tr("exam_calc.err.explore_only")) from exc
            raise

    norm_mode = lm.normalize_mode(mode)
    if norm_mode is None:
        raise ValueError(tr("latex.err.invalid_mode"))
    if norm_mode == lm.MODE_SOLVE_REAL:
        raise ValueError(tr("exam_calc.err.calc_mode_only"))

    op = m[0]
    after_op = t[m.end() :]
    lead = len(after_op) - len(after_op.lstrip())
    body = after_op[lead:]
    body_off = base_off + m.end() + lead

    x = lm.X
    conditions = []
    suffix = ""
    c_const = s.Symbol("C")

    if op == r"\frac{d}{dx}":
        f, conditions = parsed(body, offset=body_off)
        raw_diff = s.simplify(s.diff(f, x))
        for sub_sign in raw_diff.atoms(s.sign):
            conditions.append(s.Ne(sub_sign.args[0], 0))
        ans = raw_diff.replace(s.sign, lambda arg: arg / s.Abs(arg))
        from sympy.calculus.util import continuous_domain

        try:
            base_dom = domain(conditions) if conditions else continuous_domain(f, x, s.S.Reals)
        except NotImplementedError:
            base_dom = domain(conditions)
        try:
            diff_dom = continuous_domain(ans, x, s.S.Reals)
        except NotImplementedError:
            diff_dom = s.S.Reals
        full_dom = _dedup_set(base_dom.intersect(diff_dom))
        conditions = [s.Contains(x, full_dom)] if full_dom != s.S.Reals else []

    elif op == r"\int":
        limits = None
        cur = body
        cur_off = body_off
        if cur.startswith(("_", "^")):
            (a_str, a_off), (b_str, b_off), cur, cur_off = bounds_with_offset(cur, cur_off)
            limits = (finite_bound(a_str, offset=a_off), finite_bound(b_str, offset=b_off))

        dx = re.search(r"(?:\\,|\s)*(?:dx|d\s+x|\\mathrm\{d\}\s*x)\s*$", cur)
        if not dx:
            raise lm.InputError(tr("exam_calc.err.integral_needs_dx"), cur_off + len(cur))
        integrand_str = cur[: dx.start()].rstrip()
        if not integrand_str:
            f, conditions = s.Integer(1), []
        else:
            f, conditions = parsed(integrand_str, offset=cur_off)

        if limits:
            a, b = limits
            dom = domain(conditions)
            interval = s.Interval(min(a, b), max(a, b))
            if not _interval_in_domain(interval, dom):
                raise ValueError(tr("exam_calc.err.improper_integral"))
            ans = s.simplify(s.integrate(f, (x, a, b)))
            conditions = []
        else:
            raw_int = s.integrate(f, x)
            if raw_int.has(s.Integral):
                raise ValueError(tr("exam_calc.err.no_elementary_antideriv"))
            ans = raw_int + c_const
            suffix = tr("exam_calc.antideriv_suffix")

    elif op == r"\lim":
        if not body.startswith("_"):
            raise lm.InputError(tr("exam_calc.err.missing_lim_sub"), body_off)
        low, low_off, rest, rest_off = arg_with_offset(body[1:], body_off + 1)
        lead_r = len(rest) - len(rest.lstrip())
        expr_str = rest[lead_r:]
        expr_off = rest_off + lead_r

        m_lim = re.fullmatch(
            r"(\s*x\s*(?:\\to|\\rightarrow|→)\s*)(.+?)\s*(?:\^\s*\{?\s*([+-])\s*\}?)?\s*",
            low,
        )
        if not m_lim:
            raise lm.InputError(tr("exam_calc.err.lim_syntax"), low_off)
        pt_str = m_lim.group(2).strip()
        dir_sign = m_lim.group(3)
        if dir_sign is None and len(pt_str) >= 2 and pt_str[-1] in "+-":
            dir_sign = pt_str[-1]
            pt_str = pt_str[:-1].strip()
        pt_off = low_off + len(m_lim.group(1))
        a = limit_point(pt_str, offset=pt_off)
        f, conditions = parsed(expr_str, offset=expr_off)
        dom = domain(conditions)

        if a in (s.oo, -s.oo):
            if (a == s.oo and dir_sign == "+") or (a == -s.oo and dir_sign == "-"):
                raise ValueError(tr("exam_calc.err.lim_beyond_inf"))
            dir_use = "-" if a == s.oo else "+"
            if not _can_approach(dom, a, dir_use):
                raise ValueError(tr("exam_calc.err.domain_not_inf"))
            ans = s.limit(f, x, a, dir=dir_use)
        else:
            def side(d):
                if not _can_approach(dom, a, d):
                    raise ValueError(tr("exam_calc.err.domain_not_approach"))
                return s.limit(f, x, a, dir=d)

            if dir_sign:
                ans = side(dir_sign)
            else:
                left, right = side("-"), side("+")
                if left.equals(right) is not True:
                    raise ValueError(tr("exam_calc.err.two_sided_mismatch"))
                ans = left
        conditions = []

    else:
        (lo_str, lo_off), (hi_str, hi_off), term_str, term_off = bounds_with_offset(body, body_off)
        m_idx = re.fullmatch(r"\s*([kx])\s*=\s*([+-]?\d+)\s*", lo_str)
        if not m_idx or not re.fullmatch(r"\s*[+-]?\d+\s*", hi_str):
            raise lm.InputError(tr("exam_calc.err.sum_bounds_syntax"), lo_off)
        idx_var = m_idx.group(1)
        a_int, b_int = int(m_idx.group(2)), int(hi_str.strip())
        if not 1 <= b_int - a_int + 1 <= 200 or max(abs(a_int), abs(b_int)) > 10000:
            raise ValueError(tr("exam_calc.err.sum_range_limit"))
        if idx_var == "k":
            if "x" in re.sub(r"\\[a-zA-Z]+", "", term_str):
                raise lm.InputError(tr("exam_calc.err.single_index_var"), term_off)
            term_str = re.sub(r"(?<![A-Za-z\\])k(?![A-Za-z])", "x", term_str)
        f, conditions = parsed(term_str, offset=term_off)
        values = []
        for i_val in range(a_int, b_int + 1):
            i_sym = s.Integer(i_val)
            if any(s.simplify(lm.eval_real_at(c, x, i_sym)) == s.false for c in conditions):
                raise ValueError(tr("exam_calc.err.term_undefined", index=i_val))
            values.append(lm.eval_real_at(f, x, i_sym))
        ans = s.simplify(sum(values) if op == r"\sum" else s.prod(values))
        conditions = []

    if ans.has(s.Integral, s.Derivative, s.Limit, s.nan, s.zoo, s.AccumBounds):
        raise ValueError(tr("exam_calc.err.no_definite_result"))

    xml = source_xml(source)
    formatter_obj = lm.VietnameseFormatter()
    fmt = formatter_obj.format_expression
    spoken = fmt(ans)
    tex = s.latex(ans)
    rows = []
    for c in conditions:
        if c == s.true:
            continue
        if (
            getattr(c, "func", None) is s.Ne
            and c.rhs == 0
            and c.lhs.is_polynomial(x)
            and s.degree(c.lhs, x) == 1
        ):
            poly = s.Poly(c.lhs, x)
            c = s.Ne(x, -poly.nth(0) / poly.nth(1))
        rows.append((fmt(c), lm.expression_ml(c)))
        tex += r"\quad (" + s.latex(c) + ")"

    if rows:
        spoken += "\n" + tr("latex.conditions_line", conds="; ".join(k for k, _ in rows))
    if suffix:
        spoken += "\n" + suffix

    exact_val = (
        ans
        if isinstance(ans, s.Expr)
        and ans.is_number
        and ans.is_finite is True
        and not (ans.is_Integer or ans.is_Float)
        else None
    )
    return lm.Report(
        source,
        lm.get_mode_label(norm_mode),
        spoken,
        tex,
        xml,
        lm.expression_ml(ans),
        tuple(rows),
        exact_val,
    )
