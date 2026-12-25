# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import re
import sys
from ..i18n import get_language, tr_lang

_SYMPY_CACHE = None

_GREEK_NAMES_BY_LANG = {
    "vi": {
        "alpha": "an-pha",
        "beta": "bê-ta",
        "gamma": "gam-ma",
        "delta": "đen-ta",
        "Delta": "Đen-ta",
        "epsilon": "ép-xi-lon",
        "zeta": "dê-ta",
        "eta": "ê-ta",
        "theta": "thê-ta",
        "Theta": "Thê-ta",
        "lambda": "lam-đa",
        "Lambda": "Lam-đa",
        "mu": "muy",
        "nu": "nuy",
        "xi": "xi",
        "pi": "pi",
        "Pi": "Pi",
        "rho": "rô",
        "sigma": "xích-ma",
        "Sigma": "Xích-ma",
        "tau": "tô",
        "phi": "phi",
        "varphi": "phi",
        "Phi": "Phi",
        "chi": "khi",
        "psi": "pxi",
        "omega": "ô-mê-ga",
        "Omega": "Ô-mê-ga",
    },
    "en": {
        "alpha": "alpha",
        "beta": "beta",
        "gamma": "gamma",
        "delta": "delta",
        "Delta": "Delta",
        "epsilon": "epsilon",
        "zeta": "zeta",
        "eta": "eta",
        "theta": "theta",
        "Theta": "Theta",
        "lambda": "lambda",
        "Lambda": "Lambda",
        "mu": "mu",
        "nu": "nu",
        "xi": "xi",
        "pi": "pi",
        "Pi": "Pi",
        "rho": "rho",
        "sigma": "sigma",
        "Sigma": "Sigma",
        "tau": "tau",
        "phi": "phi",
        "varphi": "phi",
        "Phi": "Phi",
        "chi": "chi",
        "psi": "psi",
        "omega": "omega",
        "Omega": "Omega",
    },
}

_GREEK_NAMES = _GREEK_NAMES_BY_LANG["vi"]

_LATEX_REPLACEMENTS_BY_LANG = {
    "vi": (
        (r"\\left\s*", ""),
        (r"\\right\s*", ""),
        (r"\\cdot\b", " nhân "),
        (r"\\times\b", " nhân "),
        (r"\\div\b", " chia "),
        (r"\\pm\b", " cộng trừ "),
        (r"\\mp\b", " trừ cộng "),
        (r"\\leq?\b", " nhỏ hơn hoặc bằng "),
        (r"\\geq?\b", " lớn hơn hoặc bằng "),
        (r"\\neq?\b", " khác "),
        (r"\\approx\b", " xấp xỉ "),
        (r"\\infty\b", " vô cực "),
        (r"\\pi\b", " pi "),
        (r"\\in\b", " thuộc "),
        (r"\\cup\b", " hợp "),
        (r"\\cap\b", " giao "),
        (r"\\setminus\b", " hiệu đi "),
        (r"\\emptyset\b", " tập rỗng "),
        (r"\\varnothing\b", " tập rỗng "),
        (r"\\to\b", " tiến tới "),
        (r"\\rightarrow\b", " tiến tới "),
    ),
    "en": (
        (r"\\left\s*", ""),
        (r"\\right\s*", ""),
        (r"\\cdot\b", " times "),
        (r"\\times\b", " times "),
        (r"\\div\b", " divided by "),
        (r"\\pm\b", " plus or minus "),
        (r"\\mp\b", " minus or plus "),
        (r"\\leq?\b", " less than or equal to "),
        (r"\\geq?\b", " greater than or equal to "),
        (r"\\neq?\b", " not equal to "),
        (r"\\approx\b", " approximately equal to "),
        (r"\\infty\b", " infinity "),
        (r"\\pi\b", " pi "),
        (r"\\in\b", " in "),
        (r"\\cup\b", " union "),
        (r"\\cap\b", " intersection "),
        (r"\\setminus\b", " minus "),
        (r"\\emptyset\b", " empty set "),
        (r"\\varnothing\b", " empty set "),
        (r"\\to\b", " approaches "),
        (r"\\rightarrow\b", " approaches "),
    ),
}

_TRIG_KEY_MAP = {
    "sin": "math.trig_sin",
    "cos": "math.trig_cos",
    "tan": "math.trig_tan",
    "cot": "math.trig_cot",
    "asin": "math.trig_asin",
    "acos": "math.trig_acos",
    "atan": "math.trig_atan",
    "acot": "math.trig_acot",
}

_REL_KEY_MAP = {
    "==": "math.rel_eq",
    "=": "math.rel_eq",
    "!=": "math.rel_ne",
    "<": "math.rel_lt",
    "<=": "math.rel_le",
    ">": "math.rel_gt",
    ">=": "math.rel_ge",
}


def _ensure_sympy_relational(sympy_mod):
    if not hasattr(sympy_mod, "Relational"):
        from sympy.core.relational import Relational

        sympy_mod.Relational = Relational
    return sympy_mod


def _get_sympy():
    global _SYMPY_CACHE
    if _SYMPY_CACHE is not None:
        return _ensure_sympy_relational(_SYMPY_CACHE)
    loaded = sys.modules.get("sympy")
    if loaded is not None and hasattr(loaded, "Basic"):
        _SYMPY_CACHE = _ensure_sympy_relational(loaded)
        return _SYMPY_CACHE
    import sympy as _s

    _SYMPY_CACHE = _ensure_sympy_relational(_s)
    return _SYMPY_CACHE


def _clean_float_string(val_str, lang="vi"):
    s_txt = str(val_str).strip()
    low = s_txt.lower()
    if low in ("inf", "+inf", "infinity", "+infinity"):
        return tr_lang(lang, "math.pos_inf")
    if low in ("-inf", "-infinity"):
        return tr_lang(lang, "math.neg_inf")
    if low == "nan":
        return tr_lang(lang, "math.nan")
    if "e" in s_txt or "E" in s_txt:
        parts = re.split(r"[eE]", s_txt, maxsplit=1)
        mantissa = _clean_float_string(parts[0], lang=lang)
        exp_int = int(parts[1])
        exp_spoken = (
            tr_lang(lang, "math.neg", val=abs(exp_int))
            if exp_int < 0
            else str(exp_int)
        )
        return tr_lang(lang, "math.sci_notation", mantissa=mantissa, exp=exp_spoken)
    if "." in s_txt:
        s_txt = s_txt.rstrip("0").rstrip(".")
    if s_txt in ("", "-0"):
        return "0"
    if s_txt.startswith("-"):
        return tr_lang(lang, "math.neg", val=s_txt[1:])
    return s_txt


def _split_negative(expr, s):
    if expr is s.S.NegativeInfinity:
        return True, s.oo
    if isinstance(expr, (s.Integer, s.Rational, s.Float)) and expr < 0:
        return True, -expr
    if isinstance(expr, s.Mul) and expr.args:
        first = expr.args[0]
        if isinstance(first, (s.Integer, s.Rational, s.Float)) and first < 0:
            pos_first = -first
            rest = expr.args[1:]
            if pos_first == 1:
                pos_expr = rest[0] if len(rest) == 1 else s.Mul(*rest)
            else:
                pos_expr = s.Mul(pos_first, *rest)
            return True, pos_expr
    return False, expr


def _is_atomic_for_speech(expr, s):
    if isinstance(expr, (s.Symbol, s.Integer, s.Float)):
        return expr >= 0 if isinstance(expr, (s.Integer, s.Float)) else True
    if expr in (s.pi, s.E, s.I):
        return True
    return False


def _get_decimal_places(decimal_places=None):
    if decimal_places is not None:
        if isinstance(decimal_places, bool):
            return 8
        try:
            return max(2, min(15, int(decimal_places)))
        except (TypeError, ValueError):
            return 8
    try:
        import config

        val = config.conf["casio_fx"]["decimalPlaces"]
        if isinstance(val, bool):
            return 8
        return max(2, min(15, int(val)))
    except Exception:
        return 8


class MathSpeechFormatter:
    def __init__(self, decimal_places=None, language=None):
        self._decimal_places = decimal_places
        self._language = language

    @property
    def decimal_places(self):
        return _get_decimal_places(self._decimal_places)

    @decimal_places.setter
    def decimal_places(self, value):
        self._decimal_places = value

    @property
    def language(self):
        if self._language:
            norm = str(self._language).strip().lower()
            if norm in _GREEK_NAMES_BY_LANG:
                return norm
        return get_language()

    @language.setter
    def language(self, value):
        self._language = value

    def _t(self, lang, key, **kwargs):
        return tr_lang(lang, key, **kwargs)

    def _greek_map(self, lang):
        return _GREEK_NAMES_BY_LANG.get(lang, _GREEK_NAMES_BY_LANG["en"])

    def format_number(self, value):
        lang = self.language
        return self._format_number_lang(value, lang)

    def _format_number_lang(self, value, lang):
        if isinstance(value, bool):
            return self._t(lang, "math.bool_true" if value else "math.bool_false")
        if isinstance(value, int):
            return self._t(lang, "math.neg", val=abs(value)) if value < 0 else str(value)
        if isinstance(value, float):
            return _clean_float_string(f"{value:.{self.decimal_places}g}", lang=lang)
        return self._format_expression_lang(value, lang)

    def format_latex(self, text):
        return self._format_latex_lang(text, self.language)

    def _format_latex_lang(self, text, lang):
        raw = str(text or "").strip()
        if not raw:
            return ""
        out = raw
        is_en = lang == "en"
        for _ in range(6):
            prev = out
            if is_en:
                out = re.sub(
                    r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
                    r" fraction, numerator \1, denominator \2, end fraction ",
                    out,
                )
                out = re.sub(
                    r"\\sqrt\s*\[\s*([^\[\]]+?)\s*\]\s*\{([^{}]*)\}",
                    r" root of index \1 of \2 ",
                    out,
                )
                out = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r" square root of \1 ", out)
                out = re.sub(r"\^\s*\{([^{}]+)\}", r" to the power of \1 ", out)
                out = re.sub(r"_\s*\{([^{}]+)\}", r" subscript \1 ", out)
            else:
                out = re.sub(
                    r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
                    r" phân số, tử số \1, mẫu số \2, hết phân số ",
                    out,
                )
                out = re.sub(
                    r"\\sqrt\s*\[\s*([^\[\]]+?)\s*\]\s*\{([^{}]*)\}",
                    r" căn bậc \1 của \2 ",
                    out,
                )
                out = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r" căn bậc hai của \1 ", out)
                out = re.sub(r"\^\s*\{([^{}]+)\}", r" mũ \1 ", out)
                out = re.sub(r"_\s*\{([^{}]+)\}", r" chỉ số \1 ", out)
            if out == prev:
                break

        greek = self._greek_map(lang)
        replacements = _LATEX_REPLACEMENTS_BY_LANG.get(lang, _LATEX_REPLACEMENTS_BY_LANG["en"])
        for pat, rep in replacements:
            out = re.sub(pat, rep, out)
        out = re.sub(r"\\([a-zA-Z]+)", lambda m: " " + greek.get(m.group(1), m.group(1)) + " ", out)
        out = out.replace("{", " ").replace("}", " ")
        if is_en:
            out = re.sub(r"(?<=\d)\s*-\s*(?=\d)", " minus ", out)
            out = re.sub(r"(?:^|(?<=[(\[{=+,;]))\s*-\s*(?=\d|[a-zA-Z])", " negative ", out)
            out = out.replace("+", " plus ").replace("*", " times ").replace("/", " over ")
            out = out.replace("^2", " squared ").replace("^3", " cubed ").replace("^", " to the power of ")
        else:
            out = re.sub(r"(?<=\d)\s*-\s*(?=\d)", " trừ ", out)
            out = re.sub(r"(?:^|(?<=[(\[{=+,;]))\s*-\s*(?=\d|[a-zA-Z])", " âm ", out)
            out = out.replace("+", " cộng ").replace("*", " nhân ").replace("/", " phần ")
            out = out.replace("^2", " bình phương ").replace("^3", " lập phương ").replace("^", " mũ ")
        return re.sub(r"\s+", " ", out).strip()

    def format_expression(self, expr):
        return self._format_expression_lang(expr, self.language)

    def _format_expression_lang(self, expr, lang):
        if expr is None:
            return ""
        if isinstance(expr, bool):
            return self._t(lang, "math.bool_true" if expr else "math.bool_false")
        if isinstance(expr, int):
            return self._t(lang, "math.neg", val=abs(expr)) if expr < 0 else str(expr)
        if isinstance(expr, float):
            return _clean_float_string(f"{expr:.{self.decimal_places}g}", lang=lang)
        if isinstance(expr, complex):
            re_p, im_p = expr.real, expr.imag
            if im_p == 0:
                return self._format_number_lang(re_p, lang)
            if re_p == 0:
                return f"{self._format_number_lang(im_p, lang)} i"
            op = self._t(lang, "math.sub_op" if im_p < 0 else "math.add_op")
            return f"{self._format_number_lang(re_p, lang)} {op} {self._format_number_lang(abs(im_p), lang)} i"
        if isinstance(expr, str):
            return self._format_latex_lang(expr, lang)
        if isinstance(expr, (tuple, list)):
            inner = "; ".join(self._format_expression_lang(item, lang) for item in expr)
            return self._t(lang, "math.paren_wrap", inner=inner)

        s = _get_sympy()
        return self._format_sympy(expr, s, lang)

    def _wrap_if_compound(self, expr, s, lang):
        txt = self._format_sympy(expr, s, lang)
        if isinstance(expr, s.Add):
            return self._t(lang, "math.paren_wrap", inner=txt)
        is_neg, _ = _split_negative(expr, s)
        if is_neg:
            return self._t(lang, "math.paren_wrap", inner=txt)
        return txt

    def _wrap_power_base(self, base, s, lang):
        txt = self._format_sympy(base, s, lang)
        if isinstance(base, (s.Add, s.Mul, s.Pow, s.Rational)) and not isinstance(base, s.Integer):
            return self._t(lang, "math.paren_wrap", inner=txt)
        is_neg, _ = _split_negative(base, s)
        if is_neg:
            return self._t(lang, "math.paren_wrap", inner=txt)
        return txt

    def _format_symbol(self, sym, lang):
        name = sym.name
        greek = self._greek_map(lang)
        if name in greek:
            return greek[name]
        m = re.fullmatch(r"([A-Za-z]+)_?(\d+)", name)
        if m:
            base, idx = m.group(1), m.group(2)
            base_spoken = greek.get(base, base)
            return f"{base_spoken} {idx}"
        return name

    def _format_sympy(self, expr, s, lang=None):
        if lang is None:
            lang = self.language
        if isinstance(expr, s.Set):
            return self._format_set_lang(expr, s, lang)
        if expr is s.S.BooleanTrue:
            return self._t(lang, "math.always_true")
        if expr is s.S.BooleanFalse:
            return self._t(lang, "math.no_solution")
        if expr is s.S.Zero:
            return "0"
        if expr is s.S.One:
            return "1"
        if expr is s.S.NegativeOne:
            return self._t(lang, "math.neg", val=1)
        if expr is s.pi:
            return "pi"
        if expr is s.E:
            return "e"
        if expr is s.I:
            return "i"
        if expr is s.oo:
            return self._t(lang, "math.pos_inf")
        if expr is s.S.NegativeInfinity:
            return self._t(lang, "math.neg_inf")
        if expr is s.zoo:
            return self._t(lang, "math.complex_inf")
        if expr is s.nan:
            return self._t(lang, "math.nan")

        if isinstance(expr, s.Integer):
            val = int(expr)
            return self._t(lang, "math.neg", val=abs(val)) if val < 0 else str(val)

        if isinstance(expr, s.Float):
            dps = self.decimal_places
            try:
                from mpmath.libmp.libmpf import prec_to_dps

                dps = min(dps, max(1, int(prec_to_dps(expr._prec))))
            except Exception:
                pass
            return _clean_float_string(str(s.N(expr, dps)), lang=lang)

        if isinstance(expr, s.Rational):
            p, q = int(expr.p), int(expr.q)
            if q == 1:
                return self._t(lang, "math.neg", val=abs(p)) if p < 0 else str(p)
            if p < 0:
                return self._t(lang, "math.neg_rational", p=abs(p), q=q)
            return self._t(lang, "math.rational", p=p, q=q)

        if isinstance(expr, s.Symbol):
            return self._format_symbol(expr, lang)

        if isinstance(expr, s.Tuple):
            inner = "; ".join(self._format_sympy(item, s, lang) for item in expr.args)
            return self._t(lang, "math.paren_wrap", inner=inner)

        if isinstance(expr, s.MatrixBase):
            if expr.rows == 1 or expr.cols == 1:
                vals = "; ".join(self._format_sympy(v, s, lang) for v in expr)
                return self._t(lang, "math.paren_wrap", inner=vals)
            rows_txt = []
            for r_i in range(expr.rows):
                row_vals = ", ".join(self._format_sympy(expr[r_i, c_i], s, lang) for c_i in range(expr.cols))
                rows_txt.append(self._t(lang, "math.matrix_row", row=r_i + 1, vals=row_vals))
            return "; ".join(rows_txt)

        if isinstance(expr, s.Relational):
            return self._format_relational_lang(expr, s, lang)

        if isinstance(expr, s.Contains):
            return self._t(
                lang,
                "math.contains",
                elem=self._format_sympy(expr.args[0], s, lang),
                set_txt=self._format_set_lang(expr.args[1], s, lang),
            )

        if isinstance(expr, s.And):
            sep = self._t(lang, "math.logic_and_sep")
            return sep.join(self._format_sympy(a, s, lang) for a in expr.args)

        if isinstance(expr, s.Or):
            sep = self._t(lang, "math.logic_or_sep")
            return sep.join(self._format_sympy(a, s, lang) for a in expr.args)

        if isinstance(expr, s.Not):
            return self._t(lang, "math.logic_not", val=self._format_sympy(expr.args[0], s, lang))

        if isinstance(expr, s.Add):
            return self._format_add(expr, s, lang)

        if isinstance(expr, s.Pow):
            return self._format_pow(expr, s, lang)

        if isinstance(expr, s.Mul):
            return self._format_mul(expr, s, lang)

        func_name = getattr(expr.func, "__name__", "")
        if func_name == "real_root" and len(expr.args) == 2:
            radicand, deg = expr.args
            rad_txt = self._format_sympy(radicand, s, lang)
            if deg == 2:
                return self._t(lang, "math.sqrt", rad=rad_txt)
            if deg == 3:
                return self._t(lang, "math.cbrt", rad=rad_txt)
            return self._t(lang, "math.nth_root", deg=self._format_sympy(deg, s, lang), rad=rad_txt)

        if isinstance(expr, s.Abs):
            return self._t(lang, "math.abs", val=self._format_sympy(expr.args[0], s, lang))

        if isinstance(expr, s.exp):
            arg = expr.args[0]
            if arg == 1:
                return "e"
            return self._t(lang, "math.exp", val=self._wrap_if_compound(arg, s, lang))

        if isinstance(expr, s.log):
            if len(expr.args) == 2:
                val, base = expr.args
                base_lbl = (
                    self._t(lang, "math.log10_label")
                    if base == 10
                    else self._t(lang, "math.log_base_label", base=self._format_sympy(base, s, lang))
                )
                return self._t(lang, "math.func_of", func=base_lbl, val=self._format_sympy(val, s, lang))
            return self._t(lang, "math.ln", val=self._format_sympy(expr.args[0], s, lang))

        if func_name in _TRIG_KEY_MAP and len(expr.args) == 1:
            trig_lbl = self._t(lang, _TRIG_KEY_MAP[func_name])
            return self._t(lang, "math.func_of", func=trig_lbl, val=self._format_sympy(expr.args[0], s, lang))

        if isinstance(expr, s.factorial):
            return self._t(lang, "math.factorial", val=self._wrap_power_base(expr.args[0], s, lang))

        if isinstance(expr, s.binomial):
            n_arg, k_arg = expr.args
            return self._t(
                lang,
                "math.binomial",
                k=self._format_sympy(k_arg, s, lang),
                n=self._format_sympy(n_arg, s, lang),
            )

        if isinstance(expr, s.Piecewise):
            parts = []
            for val, cond in expr.args:
                v_txt = self._format_sympy(val, s, lang)
                if cond is s.S.BooleanTrue or cond is True:
                    parts.append(self._t(lang, "math.piecewise_otherwise", val=v_txt))
                else:
                    parts.append(
                        self._t(
                            lang,
                            "math.piecewise_when",
                            val=v_txt,
                            cond=self._format_sympy(cond, s, lang),
                        )
                    )
            return "; ".join(parts)

        if isinstance(expr, s.Derivative):
            f_txt = self._format_sympy(expr.expr, s, lang)
            vars_txt = ", ".join(self._format_sympy(v, s, lang) for v in expr.variables)
            return self._t(lang, "math.derivative", expr=f_txt, vars=vars_txt)

        if isinstance(expr, s.Integral):
            f_txt = self._format_sympy(expr.function, s, lang)
            lim = expr.limits[0]
            v_txt = self._format_sympy(lim[0], s, lang)
            if len(lim) == 3:
                a_txt = self._format_sympy(lim[1], s, lang)
                b_txt = self._format_sympy(lim[2], s, lang)
                return self._t(
                    lang,
                    "math.definite_integral",
                    a=a_txt,
                    b=b_txt,
                    expr=f_txt,
                    var=v_txt,
                )
            return self._t(lang, "math.indefinite_integral", expr=f_txt, var=v_txt)

        if isinstance(expr, s.Limit):
            f_txt, v_sym, z0, dir_sym = expr.args
            d_str = str(dir_sym).strip("'")
            side_txt = (
                self._t(lang, "math.limit_right")
                if d_str == "+"
                else (self._t(lang, "math.limit_left") if d_str == "-" else "")
            )
            return self._t(
                lang,
                "math.limit",
                var=self._format_sympy(v_sym, s, lang),
                point=self._format_sympy(z0, s, lang),
                side=side_txt,
                expr=self._format_sympy(f_txt, s, lang),
            )

        return self._format_latex_lang(s.latex(expr), lang)

    def _format_add(self, expr, s, lang):
        try:
            terms = expr.as_ordered_terms()
        except Exception:
            terms = list(expr.args)

        if not terms:
            return "0"

        chunks = [self._format_sympy(terms[0], s, lang)]
        for term in terms[1:]:
            is_neg, pos_term = _split_negative(term, s)
            if is_neg:
                if isinstance(pos_term, s.Add):
                    chunks.append(
                        self._t(lang, "math.sub_paren", inner=self._format_sympy(pos_term, s, lang))
                    )
                else:
                    chunks.append(
                        self._t(lang, "math.sub_term", val=self._format_sympy(pos_term, s, lang))
                    )
            else:
                chunks.append(self._t(lang, "math.add_term", val=self._format_sympy(term, s, lang)))
        return " ".join(chunks)

    def _format_pow(self, expr, s, lang):
        base, exp = expr.as_base_exp()
        if exp == s.S.Half:
            return self._t(lang, "math.sqrt", rad=self._format_sympy(base, s, lang))
        if exp == s.Rational(1, 3):
            return self._t(lang, "math.cbrt", rad=self._format_sympy(base, s, lang))
        if isinstance(exp, s.Rational) and exp.p == 1 and exp.q > 3:
            return self._t(lang, "math.nth_root", deg=int(exp.q), rad=self._format_sympy(base, s, lang))
        if exp == -1:
            den_s = self._format_sympy(base, s, lang)
            if _is_atomic_for_speech(base, s):
                return self._t(lang, "math.simple_over", num=1, den=den_s)
            return self._t(lang, "math.compound_frac", num=1, den=den_s)
        if isinstance(exp, s.Rational) and exp.p == -1 and exp.q >= 2:
            pos_root = self._format_pow(s.Pow(base, -exp), s, lang)
            return self._t(lang, "math.simple_over", num=1, den=pos_root)

        base_s = self._wrap_power_base(base, s, lang)
        if exp == 2:
            return self._t(lang, "math.squared", base=base_s)
        if exp == 3:
            return self._t(lang, "math.cubed", base=base_s)
        exp_s = self._wrap_if_compound(exp, s, lang)
        return self._t(lang, "math.power", base=base_s, exp=exp_s)

    def _format_mul(self, expr, s, lang):
        is_neg, pos_expr = _split_negative(expr, s)
        if is_neg:
            if pos_expr is s.I:
                return self._t(lang, "math.neg", val="i")
            inner = self._format_sympy(pos_expr, s, lang)
            return self._t(lang, "math.neg", val=inner)

        num, den = expr.as_numer_denom()
        if den != 1:
            if isinstance(den, s.log) and len(den.args) == 1:
                base_val = den.args[0]
                base_lbl = (
                    self._t(lang, "math.log10_label")
                    if base_val == 10
                    else self._t(lang, "math.log_base_label", base=self._format_sympy(base_val, s, lang))
                )
                if isinstance(num, s.log) and len(num.args) == 1:
                    return self._t(
                        lang,
                        "math.func_of",
                        func=base_lbl,
                        val=self._format_sympy(num.args[0], s, lang),
                    )
                if isinstance(num, s.Mul):
                    log_factors = [f for f in num.args if isinstance(f, s.log) and len(f.args) == 1]
                    other_factors = [f for f in num.args if f not in log_factors]
                    if len(log_factors) == 1 and other_factors:
                        rest_expr = other_factors[0] if len(other_factors) == 1 else s.Mul(*other_factors)
                        return self._t(
                            lang,
                            "math.log_change_mul",
                            coef=self._wrap_if_compound(rest_expr, s, lang),
                            base_lbl=base_lbl,
                            arg=self._format_sympy(log_factors[0].args[0], s, lang),
                        )

            num_s = self._format_sympy(num, s, lang)
            den_s = self._format_sympy(den, s, lang)
            if isinstance(num, s.Integer) and isinstance(den, s.Integer):
                return self._t(lang, "math.rational", p=num_s, q=den_s)
            if _is_atomic_for_speech(num, s) and _is_atomic_for_speech(den, s):
                return self._t(lang, "math.simple_over", num=num_s, den=den_s)
            return self._t(lang, "math.compound_frac", num=num_s, den=den_s)

        factors = list(expr.args)
        if len(factors) == 2 and factors[1] is s.I and _is_atomic_for_speech(factors[0], s):
            return f"{self._format_sympy(factors[0], s, lang)} i"

        parts = []
        for idx, f in enumerate(factors):
            f_txt = self._wrap_if_compound(f, s, lang)
            if idx == 0:
                parts.append(f_txt)
                continue
            prev = factors[idx - 1]
            implicit_ok = (
                isinstance(prev, (s.Integer, s.Float))
                and (isinstance(f, s.Symbol) or f in (s.pi, s.I))
            )
            parts.append(f_txt if implicit_ok else self._t(lang, "math.mul_term", val=f_txt))
        return " ".join(parts)

    def format_relational(self, rel):
        s = _get_sympy()
        return self._format_relational_lang(rel, s, self.language)

    def _format_relational_lang(self, rel, s, lang):
        op_key = _REL_KEY_MAP.get(getattr(rel, "rel_op", "="), "math.rel_eq")
        op_txt = self._t(lang, op_key)
        lhs_s = self._format_sympy(rel.lhs, s, lang)
        rhs_s = self._format_sympy(rel.rhs, s, lang)
        return f"{lhs_s} {op_txt} {rhs_s}"

    def format_set(self, set_obj):
        s = _get_sympy()
        return self._format_set_lang(set_obj, s, self.language)

    def _format_set_lang(self, set_obj, s, lang):
        if set_obj is s.S.EmptySet:
            return self._t(lang, "math.set_empty")
        if set_obj is s.S.Reals:
            return "R"
        if set_obj is s.S.Integers:
            return "Z"
        if set_obj is s.S.Naturals:
            return self._t(lang, "math.set_naturals_pos")
        if set_obj is s.S.Naturals0:
            return "N"
        if set_obj is s.S.Rationals:
            return "Q"
        if set_obj is s.S.UniversalSet:
            return self._t(lang, "math.set_universal")

        if isinstance(set_obj, s.Interval):
            a_s = self._format_sympy(set_obj.start, s, lang)
            b_s = self._format_sympy(set_obj.end, s, lang)
            l_open = bool(set_obj.left_open)
            r_open = bool(set_obj.right_open)
            if l_open and r_open:
                return self._t(lang, "math.interval_open", a=a_s, b=b_s)
            if not l_open and not r_open:
                return self._t(lang, "math.interval_closed", a=a_s, b=b_s)
            if not l_open and r_open:
                return self._t(lang, "math.interval_left_closed", a=a_s, b=b_s)
            return self._t(lang, "math.interval_right_closed", a=a_s, b=b_s)

        if isinstance(set_obj, s.FiniteSet):
            try:
                ordered = sorted(set_obj.args, key=s.default_sort_key)
            except Exception:
                ordered = list(set_obj.args)
            items = "; ".join(self._format_sympy(el, s, lang) for el in ordered)
            return self._t(lang, "math.finite_set", items=items)

        if isinstance(set_obj, s.Union):
            sep = self._t(lang, "math.set_union_sep")
            return sep.join(self._format_set_lang(part, s, lang) for part in set_obj.args)

        if isinstance(set_obj, s.Intersection):
            sep = self._t(lang, "math.set_inter_sep")
            return sep.join(self._format_set_lang(part, s, lang) for part in set_obj.args)

        if isinstance(set_obj, s.Complement):
            univ, excl = set_obj.args
            return self._t(
                lang,
                "math.set_complement",
                univ=self._format_set_lang(univ, s, lang),
                excl=self._format_set_lang(excl, s, lang),
            )

        if isinstance(set_obj, s.ImageSet):
            lam = set_obj.lamda
            base = set_obj.base_set
            if len(lam.variables) == 1:
                k_sym = s.Symbol("k", integer=True)
                mapped = lam.expr.subs(lam.variables[0], k_sym)
                mapped_txt = self._format_sympy(mapped, s, lang)
                if base is s.S.Integers:
                    return self._t(lang, "math.imageset_int", expr=mapped_txt)
                return self._t(
                    lang,
                    "math.imageset_in",
                    expr=mapped_txt,
                    base=self._format_set_lang(base, s, lang),
                )

        if isinstance(set_obj, s.ConditionSet):
            sym_s = self._format_sympy(set_obj.sym, s, lang)
            base_s = self._format_set_lang(set_obj.base_set, s, lang)
            cond_s = self._format_sympy(set_obj.condition, s, lang)
            return self._t(lang, "math.condition_set", sym=sym_s, base=base_s, cond=cond_s)

        return self._format_latex_lang(s.latex(set_obj), lang)


VietnameseFormatter = MathSpeechFormatter
