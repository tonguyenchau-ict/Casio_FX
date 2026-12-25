# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import json
import math
import os
import re
import sys
import types
from ..i18n import SUPPORTED_CODES, register_language_listener, tr, tr_lang
from .formatter import VietnameseFormatter

STATE_FILENAME = "casio_fx_state.json"
STO_KEYS = ("A", "B", "C", "D")

VECTOR_OP_CODES = ("add", "sub", "dot", "cross", "len_a", "len_b", "angle")
_VECTOR_OP_KEY_MAP = {
    "add": "calc.vec.op_add",
    "sub": "calc.vec.op_sub",
    "dot": "calc.vec.op_dot",
    "cross": "calc.vec.op_cross",
    "len_a": "calc.vec.op_len_a",
    "len_b": "calc.vec.op_len_b",
    "angle": "calc.vec.op_angle",
}

COMB_OP_CODES = ("nCr", "nPr", "fact")
_COMB_OP_KEY_MAP = {
    "nCr": "calc.comb.op_ncr",
    "nPr": "calc.comb.op_npr",
    "fact": "calc.comb.op_fact",
}

TRIG_UNIT_CODES = ("deg", "rad")


class ErrorText(str):
    """String subclass carrying an explicit error flag across UI and HistoryManager boundaries."""

    is_error = True

    def __new__(cls, value):
        return super().__new__(cls, value)


def make_error_text(message):
    return ErrorText(str(message or ""))


def normalize_vector_op(operation):
    raw = str(operation or "").strip()
    low = raw.lower()
    if low in _VECTOR_OP_KEY_MAP:
        return low
    legacy_aliases = {
        "Cộng (A + B)": "add",
        "Trừ (A - B)": "sub",
        "Tích vô hướng (Dot Product)": "dot",
        "Tích có hướng (Cross Product)": "cross",
        "Độ dài vectơ A": "len_a",
        "Độ dài vectơ B": "len_b",
        "Góc giữa hai vectơ (Độ)": "angle",
    }
    if raw in legacy_aliases:
        return legacy_aliases[raw]
    for code, key in _VECTOR_OP_KEY_MAP.items():
        for lang in SUPPORTED_CODES:
            if raw == tr_lang(lang, key):
                return code
    return None


def get_vector_op_choices():
    return tuple((code, tr(_VECTOR_OP_KEY_MAP[code])) for code in VECTOR_OP_CODES)


def normalize_comb_op(op_type):
    raw = str(op_type or "").strip()
    low = raw.lower()
    code_aliases = {
        "ncr": "nCr",
        "nck": "nCr",
        "combination": "nCr",
        "npr": "nPr",
        "npk": "nPr",
        "permutation": "nPr",
        "fact": "fact",
        "factorial": "fact",
    }
    if low in code_aliases:
        return code_aliases[low]
    legacy_aliases = {
        "Tổ hợp (nCk)": "nCr",
        "Chỉnh hợp (nPk)": "nPr",
        "Giai thừa (n!)": "fact",
        "Hoán vị (n!)": "fact",
    }
    if raw in legacy_aliases:
        return legacy_aliases[raw]
    for code, key in _COMB_OP_KEY_MAP.items():
        for lang in SUPPORTED_CODES:
            if raw == tr_lang(lang, key):
                return code
    return None


def get_comb_op_choices():
    return tuple((code, tr(_COMB_OP_KEY_MAP[code])) for code in COMB_OP_CODES)


def normalize_trig_unit(unit):
    raw = str(unit or "").strip()
    low = raw.lower()
    if low in ("deg", "degree", "degrees", "độ", "độ (degree)"):
        return "deg"
    if low in ("rad", "radian", "radians"):
        return "rad"
    for lang in SUPPORTED_CODES:
        if raw in (tr_lang(lang, "settings.angle_deg"), tr_lang(lang, "pad.angle_deg")):
            return "deg"
        if raw in (tr_lang(lang, "settings.angle_rad"), tr_lang(lang, "pad.angle_rad")):
            return "rad"
    return None


def get_trig_unit_choices():
    return (
        ("deg", tr("settings.angle_deg")),
        ("rad", tr("settings.angle_rad")),
    )


def _ensure_sympy_compat(sympy_mod):
    if not hasattr(sympy_mod, "Relational"):
        from sympy.core.relational import Relational

        sympy_mod.Relational = Relational


def _get_state_path():
    try:
        from utils.security import isRunningOnSecureDesktop

        if isRunningOnSecureDesktop():
            return None
    except Exception:
        pass
    try:
        import NVDAState

        if not NVDAState.shouldWriteToDisk():
            return None
        cfg_dir = NVDAState.WritePaths.configDir
        return os.path.join(cfg_dir, STATE_FILENAME) if cfg_dir else None
    except Exception:
        try:
            import globalVars

            cfg_dir = getattr(globalVars.appArgs, "configPath", None)
            return os.path.join(cfg_dir, STATE_FILENAME) if cfg_dir else None
        except Exception:
            return None


def _get_angle_unit():
    try:
        import config

        unit = str(config.conf["casio_fx"]["angleUnit"]).lower()
        return "deg" if unit == "deg" else "rad"
    except Exception:
        return "rad"


def _get_decimal_places():
    try:
        import config

        val = int(config.conf["casio_fx"]["decimalPlaces"])
        return max(2, min(15, val))
    except Exception:
        return 8


class _HistoryMeta(type):
    @property
    def ans_display(cls):
        return cls.get_ans_display()

    @ans_display.setter
    def ans_display(cls, value):
        cls._ans_display = str(value or "0")


class HistoryManager(metaclass=_HistoryMeta):
    _loaded = False
    _resolving = False
    history = []
    memory_raw = ""
    memory_display = ""
    ans_raw = "0"
    _ans_display = "0"
    registers = {k: "0" for k in STO_KEYS}

    _LEGACY_ERROR_PREFIXES = (
        "Lỗi",
        "Vui lòng nhập",
        "Không tìm thấy nghiệm",
        "Các mốc và bước phải",
        "Error",
        "Please enter",
        "No solution found",
        "Table bounds and step must",
        "System error",
        "Linear system error",
        "Input data error",
        "Regression processing error",
    )

    @classmethod
    def ensure_loaded(cls):
        if cls._loaded:
            return
        cls._loaded = True
        path = _get_state_path()
        if not path or not os.path.isfile(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data.get("history"), list):
                valid_hist = []
                for item in data["history"][:20]:
                    if isinstance(item, dict) and ("raw" in item or "display" in item):
                        valid_hist.append({
                            "title": str(item.get("title", "")),
                            "raw": str(item.get("raw", "")),
                            "display": str(item.get("display", "")),
                        })
                cls.history = valid_hist
            cls.memory_raw = str(data.get("memory_raw", ""))
            cls.memory_display = str(data.get("memory_display", ""))
            cls.ans_raw = str(data.get("ans_raw", "0") or "0")
            cls._ans_display = str(data.get("ans_display", "0") or "0")
            regs = data.get("registers", {})
            if isinstance(regs, dict):
                for k in STO_KEYS:
                    if k in regs and str(regs[k]).strip():
                        cls.registers[k] = str(regs[k]).strip()
        except Exception:
            pass

    @classmethod
    def get_ans_display(cls):
        cls.ensure_loaded()
        raw = str(cls.ans_raw or "").strip()
        if not raw or raw == "0":
            return "0"
        if re.fullmatch(r"[+-]?\d+", raw):
            return VietnameseFormatter().format_number(int(raw))
        if re.fullmatch(r"[+-]?\d+\.\d+(?:[eE][+-]?\d+)?", raw):
            try:
                return VietnameseFormatter().format_number(float(raw))
            except ValueError:
                pass
        sp = sys.modules.get("sympy")
        if sp is not None and hasattr(sp, "Basic") and not cls._resolving:
            cls._resolving = True
            try:
                _ensure_sympy_compat(sp)
                from .school import expr as safe_expr

                val = safe_expr(raw, legacy=True, angle_unit="rad")
                if not val.free_symbols:
                    spoken = VietnameseFormatter().format_expression(val)
                    cls._ans_display = spoken
                    return spoken
            except Exception:
                pass
            finally:
                cls._resolving = False
        return cls._ans_display or raw

    @classmethod
    def on_language_changed(cls, _active_lang=None):
        if not cls._loaded:
            return
        cls._ans_display = cls.get_ans_display()

    @classmethod
    def save_state(cls):
        cls.ensure_loaded()
        path = _get_state_path()
        if not path:
            return
        payload = {
            "history": cls.history[:20],
            "memory_raw": cls.memory_raw,
            "memory_display": cls.memory_display,
            "ans_raw": cls.ans_raw,
            "ans_display": cls.get_ans_display(),
            "registers": dict(cls.registers),
        }
        tmp_path = path + ".tmp"
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
        except OSError:
            if os.path.isfile(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    @classmethod
    def is_error_result(cls, raw_text, display_text, is_error=None):
        if is_error is not None:
            return bool(is_error)
        if getattr(display_text, "is_error", False) or getattr(raw_text, "is_error", False):
            return True
        disp = str(display_text or "").strip()
        if not disp:
            return True
        return disp.startswith(cls._LEGACY_ERROR_PREFIXES)

    @classmethod
    def add(cls, raw_text, display_text, title="", ans_value=None, is_error=None):
        cls.ensure_loaded()
        if cls.is_error_result(raw_text, display_text, is_error=is_error):
            return
        clean_raw = str(raw_text or "").strip()
        clean_disp = str(display_text or "").strip()
        record = {
            "title": str(title or "").strip(),
            "raw": clean_raw or clean_disp,
            "display": clean_disp or clean_raw,
        }
        if not cls.history or cls.history[0] != record:
            cls.history.insert(0, record)
            if len(cls.history) > 20:
                cls.history = cls.history[:20]
        if ans_value is not None:
            cls.set_ans(ans_value, save=False)
        cls.save_state()

    @classmethod
    def set_ans(cls, expr_val, save=True):
        cls.ensure_loaded()
        if cls.is_error_result("", expr_val) if isinstance(expr_val, str) else False:
            return
        try:
            import sympy as sp

            _ensure_sympy_compat(sp)
            fmt = VietnameseFormatter()
            cls.ans_raw = str(expr_val)
            cls._ans_display = fmt.format_expression(expr_val)
            if save:
                cls.save_state()
        except Exception:
            pass

    @classmethod
    def set_memory(cls, raw_text, display_text):
        cls.ensure_loaded()
        if cls.is_error_result(raw_text, display_text):
            return
        cls.memory_raw = str(raw_text or "").strip()
        cls.memory_display = str(display_text or "").strip()
        cls.save_state()

    @classmethod
    def store_register(cls, reg_name, expr_val):
        cls.ensure_loaded()
        key = str(reg_name or "").strip().upper()
        if key not in STO_KEYS:
            raise ValueError(tr("calc.hist.invalid_register", reg=reg_name))
        if isinstance(expr_val, str) and getattr(expr_val, "is_error", False):
            raise ValueError(str(expr_val))
        import sympy as sp

        _ensure_sympy_compat(sp)
        cls.registers[key] = str(expr_val)
        cls.save_state()
        return VietnameseFormatter().format_expression(expr_val)

    @classmethod
    def get_symbol_value(cls, name, sympy_mod):
        cls.ensure_loaded()
        _ensure_sympy_compat(sympy_mod)
        if name == "Ans":
            raw = (cls.ans_raw or "0").strip()
        elif name in STO_KEYS:
            raw = (cls.registers.get(name, "0") or "0").strip()
        else:
            raise KeyError(name)
        if not raw or len(raw) > 160 or cls._resolving:
            return sympy_mod.Integer(0)
        cls._resolving = True
        try:
            from .school import expr as safe_expr

            val = safe_expr(raw, legacy=True, angle_unit="rad")
            return sympy_mod.Integer(0) if val.free_symbols else val
        except Exception:
            return sympy_mod.Integer(0)
        finally:
            cls._resolving = False

    @classmethod
    def clear_history(cls):
        cls.ensure_loaded()
        cls.history = []
        cls.save_state()


register_language_listener(HistoryManager.on_language_changed)


class MathEngine:
    def __init__(self):
        self.formatter = VietnameseFormatter()
        self.rows = []
        self.meta = []
        self.has_error = False

    def _reset_state(self):
        self.rows = []
        self.meta = []
        self.has_error = False

    def _fail(self, message):
        self.rows = []
        self.meta = []
        self.has_error = True
        return "", make_error_text(message)

    def _patch_missing_modules(self):
        try:
            import timeit  # noqa: F401
        except ImportError:
            dummy_timeit = types.ModuleType("timeit")
            dummy_timeit.default_timer = lambda: 0.0
            sys.modules["timeit"] = dummy_timeit

    def _setup_sympy_environment(self):
        self._patch_missing_modules()
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        lib_path = os.path.join(parent_dir, "lib")
        if lib_path not in sys.path:
            sys.path.insert(0, lib_path)
        import sympy

        _ensure_sympy_compat(sympy)
        return sympy

    def _smart_format(self, solution, force_decimal=False):
        sympy = self._setup_sympy_environment()
        if force_decimal:
            val = sympy.sympify(solution)
            if val.is_number and val.is_finite is True:
                val = val.evalf(_get_decimal_places())
            return self.formatter.format_expression(val)
        return self.formatter.format_expression(solution)

    def _preprocess_input(self, expr_str, angle_unit=None):
        from .school import expr

        unit = angle_unit or _get_angle_unit()
        return expr(expr_str, legacy=True, angle_unit=unit)

    def _poly_variable(self):
        from .school import X

        return X

    def evaluate_expression(self, expr_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            parsed = self._preprocess_input(expr_str)
            result = sympy.simplify(parsed)
            self.rows = [(tr("result.default_row_label"), result)]
            return str(result), tr("calc.expr.result", val=self._smart_format(result))
        except Exception as exc:
            return self._fail(tr("calc.err.invalid_expr", error=exc))

    def solve_quadratic(self, a_str, b_str, c_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = sympy.Symbol("x")
            a = self._preprocess_input(a_str)
            b = self._preprocess_input(b_str)
            c = self._preprocess_input(c_str)
            if a == 0:
                return self._fail(tr("calc.err.a_nonzero"))
            delta = sympy.simplify(b**2 - 4 * a * c)
            x_vert = sympy.simplify(-b / (2 * a))
            y_vert = sympy.simplify(a * x_vert**2 + b * x_vert + c)
            sum_roots = sympy.simplify(-b / a)
            prod_roots = sympy.simplify(c / a)
            self.meta = [
                (tr("calc.quad.meta_delta"), delta),
                (tr("calc.quad.meta_sum"), sum_roots),
                (tr("calc.quad.meta_prod"), prod_roots),
                (tr("calc.quad.meta_vx"), x_vert),
                (tr("calc.quad.meta_vy"), y_vert),
            ]
            equation = sympy.Eq(a * x**2 + b * x + c, 0)
            solutions = sympy.solve(equation, x)
            if not solutions:
                return "", tr("calc.eq.no_solution")
            self.rows = [(f"x{i + 1}", v) for i, v in enumerate(solutions)]
            if len(solutions) == 1:
                raw_res = f"x = {solutions[0]}"
                return raw_res, tr("calc.quad.double_root", val=self._smart_format(solutions[0]))
            raw_res = "\n".join(f"x{i + 1} = {v}" for i, v in enumerate(solutions))
            v1, v2 = self._smart_format(solutions[0]), self._smart_format(solutions[1])
            if solutions[0].is_real is False:
                return raw_res, tr("calc.quad.complex_roots", v1=v1, v2=v2)
            return raw_res, tr("calc.quad.two_roots", v1=v1, v2=v2)
        except Exception as exc:
            return self._fail(tr("calc.err.system", error=exc))

    def solve_cubic(self, a_s, b_s, c_s, d_s):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = sympy.Symbol("x")
            a = self._preprocess_input(a_s)
            b = self._preprocess_input(b_s)
            c = self._preprocess_input(c_s)
            d = self._preprocess_input(d_s)
            if a == 0:
                return self._fail(tr("calc.err.a_nonzero"))
            x_inflect = sympy.simplify(-b / (3 * a))
            y_inflect = sympy.simplify(a * x_inflect**3 + b * x_inflect**2 + c * x_inflect + d)
            self.meta = [
                (tr("calc.cubic.meta_sum"), sympy.simplify(-b / a)),
                (tr("calc.cubic.meta_prod"), sympy.simplify(-d / a)),
                (tr("calc.cubic.meta_ix"), x_inflect),
                (tr("calc.cubic.meta_iy"), y_inflect),
            ]
            equation = sympy.Eq(a * x**3 + b * x**2 + c * x + d, 0)
            solutions = sympy.solve(equation, x)
            if not solutions:
                return "", tr("calc.eq.no_solution")
            self.rows = [(f"x{i + 1}", v) for i, v in enumerate(solutions)]
            raw_res = "\n".join(f"x{i + 1} = {v}" for i, v in enumerate(solutions))
            lines = [tr("calc.cubic.header")]
            for i, sol in enumerate(solutions):
                lines.append(tr("calc.eq.root_item", idx=i + 1, val=self._smart_format(sol)))
            return raw_res, "\n".join(lines)
        except Exception as exc:
            return self._fail(tr("calc.err.system", error=exc))

    def solve_quartic(self, a_s, b_s, c_s, d_s, e_s):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = sympy.Symbol("x")
            a = self._preprocess_input(a_s)
            b = self._preprocess_input(b_s)
            c = self._preprocess_input(c_s)
            d = self._preprocess_input(d_s)
            e_val = self._preprocess_input(e_s)
            if a == 0:
                return self._fail(tr("calc.err.a_nonzero"))
            equation = sympy.Eq(a * x**4 + b * x**3 + c * x**2 + d * x + e_val, 0)
            solutions = sympy.solve(equation, x)
            if not solutions:
                return "", tr("calc.eq.no_solution")
            self.rows = [(f"x{i + 1}", v) for i, v in enumerate(solutions)]
            raw_res = "\n".join(f"x{i + 1} = {v}" for i, v in enumerate(solutions))
            lines = [tr("calc.quartic.header")]
            for i, sol in enumerate(solutions):
                lines.append(tr("calc.eq.root_item", idx=i + 1, val=self._smart_format(sol)))
            return raw_res, "\n".join(lines)
        except Exception as exc:
            return self._fail(tr("calc.err.system", error=exc))

    def _linear(self, size, coefficients):
        self._reset_state()
        try:
            sp = self._setup_sympy_environment()
            data = [self._preprocess_input(v) for v in coefficients]
            matrix = sp.Matrix(size, size + 1, data)
            a_mat, b_vec = matrix[:, :size], matrix[:, size:]
            self.meta = [(tr("calc.lin.meta_det"), sp.simplify(a_mat.det()))]
            x_real = self._poly_variable()
            variables = (x_real, *sp.symbols("y z t", real=True))[:size]
            sol = sp.linsolve((a_mat, b_vec), variables)
            if sol == sp.EmptySet:
                return "", tr("calc.lin.no_solution")
            values = next(iter(sol))
            self.rows = list(zip(map(str, variables), values))
            title = (
                tr("calc.lin.infinite_solutions")
                if a_mat.rank() < size
                else tr("calc.lin.unique_solution")
            )
            raw_res = "\n".join(f"{v} = {k}" for v, k in zip(variables, values))
            speech_res = title + ":\n" + "\n".join(
                tr("calc.lin.var_item", var=v, val=self._smart_format(k))
                for v, k in zip(variables, values)
            )
            return raw_res, speech_res
        except Exception as error:
            return self._fail(tr("calc.err.linear_system", error=error))

    def solve_linear_system_2(self, *coefficients):
        return self._linear(2, coefficients)

    def solve_linear_system_3(self, *coefficients):
        return self._linear(3, coefficients)

    def solve_linear_system_4(self, *coefficients):
        return self._linear(4, coefficients)

    def solve_arbitrary_equation(self, expr_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = self._poly_variable()
            if "=" in expr_str:
                parts = expr_str.split("=")
                if len(parts) != 2:
                    return self._fail(tr("calc.err.single_equals"))
                lhs = self._preprocess_input(parts[0])
                rhs = self._preprocess_input(parts[1])
                equation = sympy.Eq(lhs, rhs)
            else:
                parsed = self._preprocess_input(expr_str)
                equation = sympy.Eq(parsed, 0)

            real_solutions = []
            try:
                solved = sympy.solve(equation, x)
                real_solutions = [r for r in solved if r.is_real is not False]
            except NotImplementedError:
                real_solutions = []

            if not real_solutions:
                try:
                    sset = sympy.solveset(equation, x, domain=sympy.S.Reals)
                    if isinstance(sset, sympy.FiniteSet):
                        real_solutions = list(sset)
                except Exception:
                    pass

            if not real_solutions:
                for guess in (1.0, 0.0, -1.0, 2.0, -2.0, 0.5):
                    try:
                        sol_num = sympy.nsolve(equation, x, guess)
                        if sol_num.is_real is False:
                            continue
                        val = self._smart_format(sol_num, force_decimal=True)
                        self.rows = [(tr("result.default_row_label"), sol_num)]
                        return str(sol_num), tr("calc.solve.approx_single", val=val)
                    except Exception:
                        continue
                return self._fail(tr("calc.err.no_root_found"))

            self.rows = [(f"x{i + 1}", v) for i, v in enumerate(real_solutions)]
            raw_res = "\n".join(f"x{i + 1} = {v}" for i, v in enumerate(real_solutions))
            lines = [tr("calc.solve.header")]
            for i, sol in enumerate(real_solutions):
                lines.append(
                    tr("calc.eq.root_item", idx=i + 1, val=self._smart_format(sol, force_decimal=True))
                )
            return raw_res, "\n".join(lines)
        except Exception as exc:
            return self._fail(tr("calc.err.equation_syntax", error=exc))

    def solve_inequality(self, degree, sign, a_s, b_s, c_s, d_s="0", e_s="0"):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = self._poly_variable()
            a = self._preprocess_input(a_s)
            b = self._preprocess_input(b_s)
            c = self._preprocess_input(c_s)
            d = self._preprocess_input(d_s or "0")
            e = self._preprocess_input(e_s or "0")
            if a == 0:
                return self._fail(tr("calc.err.lead_coef_nonzero"))
            if degree == 2:
                poly = a * x**2 + b * x + c
            elif degree == 3:
                poly = a * x**3 + b * x**2 + c * x + d
            else:
                poly = a * x**4 + b * x**3 + c * x**2 + d * x + e

            rel_map = {
                ">": poly > 0,
                ">=": poly >= 0,
                "<": poly < 0,
                "<=": poly <= 0,
            }
            rel_expr = rel_map.get(sign, poly <= 0)
            sol_set = sympy.solveset(rel_expr, x, domain=sympy.S.Reals)
            self.rows = [(tr("calc.ineq.row_label"), sol_set)]
            if sol_set is sympy.S.EmptySet or sol_set == sympy.EmptySet:
                spoken = tr("calc.ineq.no_solution")
            elif sol_set is sympy.S.Reals or sol_set == sympy.S.Reals:
                spoken = tr("calc.ineq.all_reals")
            else:
                spoken = self.formatter.format_set(sol_set)
            return str(sol_set), tr("calc.ineq.result", spoken=spoken)
        except Exception as err:
            return self._fail(tr("calc.err.system", error=err))

    def calculate_vector_3d(self, v1_str, v2_str, operation):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            op_code = normalize_vector_op(operation)
            if op_code is None:
                return self._fail(tr("calc.vec.err_invalid_op"))

            need_v1 = op_code != "len_b"
            need_v2 = op_code != "len_a"

            parts1 = (
                [
                    self._preprocess_input(c.strip())
                    for c in v1_str.replace(";", ",").split(",")
                    if c.strip()
                ]
                if v1_str.strip()
                else []
            )
            parts2 = (
                [
                    self._preprocess_input(c.strip())
                    for c in v2_str.replace(";", ",").split(",")
                    if c.strip()
                ]
                if v2_str.strip()
                else []
            )

            if need_v1 and not parts1:
                return self._fail(tr("calc.vec.err_missing_a"))
            if need_v2 and not parts2:
                return self._fail(tr("calc.vec.err_missing_b"))

            while len(parts1) < 3:
                parts1.append(sympy.Integer(0))
            while len(parts2) < 3:
                parts2.append(sympy.Integer(0))
            x1, y1, z1 = parts1[:3]
            x2, y2, z2 = parts2[:3]

            row_lbl = tr("result.default_row_label")
            if op_code == "add":
                res = [x1 + x2, y1 + y2, z1 + z2]
                self.rows = list(zip("xyz", res))
                raw_res = f"({res[0]}, {res[1]}, {res[2]})"
                return (
                    raw_res,
                    tr(
                        "calc.vec.res_add",
                        x=self._smart_format(res[0]),
                        y=self._smart_format(res[1]),
                        z=self._smart_format(res[2]),
                    ),
                )
            if op_code == "sub":
                res = [x1 - x2, y1 - y2, z1 - z2]
                self.rows = list(zip("xyz", res))
                raw_res = f"({res[0]}, {res[1]}, {res[2]})"
                return (
                    raw_res,
                    tr(
                        "calc.vec.res_sub",
                        x=self._smart_format(res[0]),
                        y=self._smart_format(res[1]),
                        z=self._smart_format(res[2]),
                    ),
                )
            if op_code == "dot":
                res = sympy.simplify(x1 * x2 + y1 * y2 + z1 * z2)
                self.rows = [(row_lbl, res)]
                return str(res), tr("calc.vec.res_dot", val=self._smart_format(res))
            if op_code == "cross":
                res = [
                    sympy.simplify(y1 * z2 - z1 * y2),
                    sympy.simplify(z1 * x2 - x1 * z2),
                    sympy.simplify(x1 * y2 - y1 * x2),
                ]
                self.rows = list(zip("xyz", res))
                raw_res = f"({res[0]}, {res[1]}, {res[2]})"
                return (
                    raw_res,
                    tr(
                        "calc.vec.res_cross",
                        x=self._smart_format(res[0]),
                        y=self._smart_format(res[1]),
                        z=self._smart_format(res[2]),
                    ),
                )
            if op_code == "len_a":
                res = sympy.simplify(sympy.sqrt(x1**2 + y1**2 + z1**2))
                self.rows = [(row_lbl, res)]
                return str(res), tr("calc.vec.res_len_a", val=self._smart_format(res))
            if op_code == "len_b":
                res = sympy.simplify(sympy.sqrt(x2**2 + y2**2 + z2**2))
                self.rows = [(row_lbl, res)]
                return str(res), tr("calc.vec.res_len_b", val=self._smart_format(res))
            if op_code == "angle":
                dot = x1 * x2 + y1 * y2 + z1 * z2
                mag1 = sympy.sqrt(x1**2 + y1**2 + z1**2)
                mag2 = sympy.sqrt(x2**2 + y2**2 + z2**2)
                if mag1 == 0 or mag2 == 0:
                    return self._fail(tr("calc.vec.err_zero_angle"))
                cos_angle = sympy.Max(-1, sympy.Min(1, sympy.simplify(dot / (mag1 * mag2))))
                angle_deg = sympy.simplify(sympy.acos(cos_angle) * 180 / sympy.pi)
                self.rows = [(row_lbl, angle_deg)]
                return str(angle_deg), tr("calc.vec.res_angle", val=self._smart_format(angle_deg))
            return self._fail(tr("calc.vec.err_invalid_op"))
        except Exception as exc:
            return self._fail(tr("calc.vec.err_invalid_coords", error=exc))

    def prime_factorization(self, n_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            val = self._preprocess_input(n_str)
            if not val.is_integer:
                return self._fail(tr("calc.prime.err_int_only"))
            n = int(val)
            if n <= 1:
                return self._fail(tr("calc.prime.err_gt_one"))
            if len(str(n)) > 30:
                return self._fail(tr("calc.prime.err_too_large"))
            factors = sympy.factorint(n)
            parts = []
            raw_parts = []
            expr_factors = []
            for base, exp in factors.items():
                if exp == 1:
                    parts.append(str(base))
                    raw_parts.append(str(base))
                    expr_factors.append(sympy.Integer(base))
                else:
                    parts.append(tr("calc.prime.power_part", base=base, exp=exp))
                    raw_parts.append(f"{base}^{exp}")
                    expr_factors.append(sympy.Pow(sympy.Integer(base), exp, evaluate=False))
            factored_expr = (
                expr_factors[0]
                if len(expr_factors) == 1
                else sympy.Mul(*expr_factors, evaluate=False)
            )
            self.rows = [(tr("calc.prime.row_label"), factored_expr)]
            divisor_count = math.prod(exp + 1 for exp in factors.values())
            self.meta = [(tr("calc.prime.meta_divisors"), sympy.Integer(divisor_count))]
            sep = tr("calc.prime.mul_sep")
            return (
                f"{n} = " + " * ".join(raw_parts),
                tr("calc.prime.result", n=n, factors=sep.join(parts)),
            )
        except ValueError:
            return self._fail(tr("calc.prime.err_int_only"))
        except Exception as exc:
            return self._fail(tr("calc.err.system", error=exc))

    def calculate_derivative(self, expr_str, x0_str=""):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = self._poly_variable()
            parsed = self._preprocess_input(expr_str, angle_unit="rad")
            d1 = sympy.simplify(sympy.diff(parsed, x))
            d2 = sympy.simplify(sympy.diff(d1, x))
            self.meta = [
                (tr("calc.deriv.meta_d1"), d1),
                (tr("calc.deriv.meta_d2"), d2),
            ]
            if not str(x0_str or "").strip():
                self.rows = [
                    (tr("calc.deriv.row_d1"), d1),
                    (tr("calc.deriv.row_d2"), d2),
                ]
                raw_res = f"f'(x) = {d1}\nf''(x) = {d2}"
                disp_res = tr(
                    "calc.deriv.symbolic_res",
                    d1=self._smart_format(d1),
                    d2=self._smart_format(d2),
                )
                return raw_res, disp_res
            x0 = self._preprocess_input(x0_str, angle_unit="rad")
            val = sympy.simplify(d1.subs(x, x0))
            if val.has(sympy.zoo, sympy.nan):
                return self._fail(tr("calc.deriv.err_not_diff"))
            self.rows = [(tr("result.default_row_label"), val)]
            return (
                str(val),
                tr(
                    "calc.deriv.at_point_res",
                    x0=self._smart_format(x0),
                    val=self._smart_format(val),
                ),
            )
        except Exception as exc:
            return self._fail(tr("calc.err.invalid_expr", error=exc))

    def calculate_integral(self, expr_str, a_str="", b_str=""):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = self._poly_variable()
            parsed = self._preprocess_input(expr_str, angle_unit="rad")
            has_a = bool(str(a_str or "").strip())
            has_b = bool(str(b_str or "").strip())
            if not has_a and not has_b:
                antideriv = sympy.integrate(parsed, x)
                if antideriv.has(sympy.Integral):
                    return self._fail(tr("calc.int.err_no_elementary"))
                c_sym = sympy.Symbol("C")
                full_expr = antideriv + c_sym
                self.rows = [(tr("calc.int.row_antideriv"), full_expr)]
                return (
                    f"{antideriv} + C",
                    tr("calc.int.antideriv_res", expr=self._smart_format(full_expr)),
                )
            if has_a != has_b:
                return self._fail(tr("calc.int.err_missing_bound"))
            a = self._preprocess_input(a_str, angle_unit="rad")
            b = self._preprocess_input(b_str, angle_unit="rad")
            value = sympy.simplify(sympy.integrate(parsed, (x, a, b)))
            if value.has(sympy.Integral, sympy.nan, sympy.zoo):
                return self._fail(tr("calc.int.err_not_convergent"))
            self.rows = [(tr("result.default_row_label"), value)]
            return str(value), tr("calc.int.definite_res", val=self._smart_format(value))
        except Exception as exc:
            return self._fail(tr("calc.err.invalid_expr", error=exc))

    def calculate_trigonometry(self, func_name, val_str, unit="deg"):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            val = self._preprocess_input(val_str, angle_unit="rad")
            norm_unit = normalize_trig_unit(unit)
            if norm_unit is None:
                norm_unit = _get_angle_unit()
            is_degree = norm_unit == "deg"
            sympy_func_map = {
                "sin": sympy.sin,
                "cos": sympy.cos,
                "tan": sympy.tan,
                "cot": sympy.cot,
                "arcsin": sympy.asin,
                "arccos": sympy.acos,
                "arctan": sympy.atan,
                "asin": sympy.asin,
                "acos": sympy.acos,
                "atan": sympy.atan,
            }
            fname = str(func_name or "").strip()
            if fname not in sympy_func_map:
                return self._fail(tr("calc.trig.err_invalid_func"))
            func = sympy_func_map[fname]
            if fname in ("sin", "cos", "tan", "cot"):
                if is_degree:
                    val = val * sympy.pi / 180
                res = sympy.simplify(func(val))
            else:
                res = func(val)
                if is_degree:
                    res = sympy.simplify(res * 180 / sympy.pi)
                else:
                    res = sympy.simplify(res)
            if res.has(sympy.zoo, sympy.nan):
                return self._fail(tr("calc.trig.err_undefined", func=fname))
            self.rows = [(tr("result.default_row_label"), res)]
            return str(res), tr("calc.trig.result", func=fname, val=self._smart_format(res))
        except Exception as exc:
            return self._fail(tr("calc.err.invalid_data", error=exc))

    def calculate_combinatorics(self, n_str, k_str, op_type):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            op_code = normalize_comb_op(op_type)
            if op_code is None:
                return self._fail(tr("calc.comb.err_invalid_op"))
            n_val = self._preprocess_input(n_str)
            if not n_val.is_integer:
                return self._fail(tr("calc.comb.err_n_int"))
            n = int(n_val)
            if n > 100000:
                return self._fail(tr("calc.comb.err_n_too_large"))
            row_lbl = tr("result.default_row_label")
            if op_code == "fact":
                if n < 0:
                    return self._fail(tr("calc.comb.err_n_natural"))
                res = sympy.factorial(n)
                self.rows = [(row_lbl, res)]
                return str(res), tr("calc.comb.res_fact", n=n, res=res)
            if not str(k_str or "").strip():
                return self._fail(tr("calc.comb.err_missing_k"))
            k_val = self._preprocess_input(k_str)
            if not k_val.is_integer:
                return self._fail(tr("calc.comb.err_k_int"))
            k = int(k_val)
            if n < 0 or k < 0 or k > n:
                return self._fail(tr("calc.comb.err_range"))
            if op_code == "nCr":
                res = sympy.binomial(n, k)
                self.rows = [(row_lbl, res)]
                return str(res), tr("calc.comb.res_ncr", k=k, n=n, res=res)
            if op_code == "nPr":
                res = sympy.Integer(math.perm(n, k))
                self.rows = [(row_lbl, res)]
                return str(res), tr("calc.comb.res_npr", k=k, n=n, res=res)
            return self._fail(tr("calc.comb.err_invalid_op"))
        except Exception as exc:
            return self._fail(tr("calc.comb.err_input", error=exc))

    def calculate_regression(self, x_str, y_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x_data = [
                sympy.Rational(str(self._preprocess_input(i.strip()).evalf(15)))
                for i in x_str.replace(";", ",").split(",")
                if i.strip()
            ]
            y_data = [
                sympy.Rational(str(self._preprocess_input(i.strip()).evalf(15)))
                for i in y_str.replace(";", ",").split(",")
                if i.strip()
            ]
            n = len(x_data)
            if n != len(y_data) or n < 2:
                return self._fail(tr("calc.reg.err_sample_count"))
            sum_x, sum_y = sum(x_data), sum(y_data)
            sum_x2 = sum(xv**2 for xv in x_data)
            sum_y2 = sum(yv**2 for yv in y_data)
            sum_xy = sum(x_data[i] * y_data[i] for i in range(n))
            denom_x = n * sum_x2 - sum_x**2
            if denom_x == 0:
                return self._fail(tr("calc.reg.err_zero_variance"))
            a = sympy.simplify((n * sum_xy - sum_x * sum_y) / denom_x)
            b = sympy.simplify((sum_y - a * sum_x) / n)
            digits = _get_decimal_places()
            line_expr = a.evalf(digits) * sympy.Symbol("x") + b.evalf(digits)
            eq_obj = sympy.Eq(sympy.Symbol("y"), line_expr)
            self.rows = [(tr("calc.reg.row_label"), eq_obj)]

            denom_y = n * sum_y2 - sum_y**2
            if denom_y > 0:
                r_val = float((n * sum_xy - sum_x * sum_y) / sympy.sqrt(denom_x * denom_y))
                self.meta = [(tr("calc.reg.meta_r"), sympy.Float(round(r_val, digits)))]
            return (
                f"y = {line_expr}",
                tr("calc.reg.result", expr=self.formatter.format_expression(line_expr)),
            )
        except Exception as exc:
            return self._fail(tr("calc.reg.err_process", error=exc))

    def analyze_complex_number(self, expr_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            parsed = self._preprocess_input(expr_str)
            z = sympy.expand_complex(sympy.simplify(parsed))
            real_part = sympy.simplify(sympy.re(z))
            imag_part = sympy.simplify(sympy.im(z))
            conjugate = sympy.simplify(sympy.conjugate(z))
            modulus = sympy.simplify(sympy.Abs(z))
            argument = sympy.simplify(sympy.arg(z))
            argument_deg = sympy.simplify(argument * 180 / sympy.pi) if z != 0 else sympy.Integer(0)
            lines = [
                tr("calc.cplx.line_alg", val=self._smart_format(z)),
                tr("calc.cplx.line_re", val=self._smart_format(real_part)),
                tr("calc.cplx.line_im", val=self._smart_format(imag_part)),
                tr("calc.cplx.line_conj", val=self._smart_format(conjugate)),
                tr("calc.cplx.line_mod", val=self._smart_format(modulus)),
                tr("calc.cplx.line_arg_rad", val=self._smart_format(argument)),
                tr("calc.cplx.line_arg_deg", val=self._smart_format(argument_deg)),
            ]
            self.rows = [
                (tr("calc.cplx.row_alg"), z),
                (tr("calc.cplx.row_re"), real_part),
                (tr("calc.cplx.row_im"), imag_part),
                (tr("calc.cplx.row_conj"), conjugate),
                (tr("calc.cplx.row_mod"), modulus),
                (tr("calc.cplx.row_arg_rad"), argument),
                (tr("calc.cplx.row_arg_deg"), argument_deg),
            ]
            raw_res = "\n".join(f"{label}: {val}" for label, val in self.rows)
            return raw_res, "\n".join(lines)
        except Exception as exc:
            return self._fail(tr("calc.cplx.err_invalid", error=exc))

    def generate_table(self, expr_str, start_str, end_str, step_str):
        self._reset_state()
        try:
            sympy = self._setup_sympy_environment()
            x = self._poly_variable()
            parsed = self._preprocess_input(expr_str)
            start = float(self._preprocess_input(start_str))
            end = float(self._preprocess_input(end_str))
            step = float(self._preprocess_input(step_str))
            if not all(math.isfinite(v) for v in (start, end, step)):
                return self._fail(tr("calc.table.err_finite"))
            if step <= 0:
                return self._fail(tr("calc.table.err_step_pos"))
            if start >= end:
                return self._fail(tr("calc.table.err_start_lt_end"))
            max_rows = 45
            if (end - start) / step >= max_rows:
                return self._fail(tr("calc.table.err_too_many_rows", max_rows=max_rows))

            result_lines = [tr("calc.table.header")]
            raw_lines = []
            min_val = float("inf")
            max_val = float("-inf")
            valid_count = 0
            total_steps = min(max_rows, math.floor((end - start) / step + 1e-10) + 1)
            undef_lbl = tr("calc.table.undefined")

            for row_idx in range(total_steps):
                current = round(start + row_idx * step, 10)
                x_disp = self.formatter.format_expression(sympy.Float(round(current, 6)))
                val = parsed.subs(x, current).evalf()
                if val.has(sympy.zoo, sympy.nan, sympy.oo, -sympy.oo) or val.is_real is False:
                    self.rows.append((f"f({current:g})", undef_lbl))
                    raw_lines.append(f"f({current:g}) = {undef_lbl}")
                    result_lines.append(tr("calc.table.point_undef", x=x_disp))
                    continue
                try:
                    val_float = float(val)
                except (TypeError, ValueError):
                    self.rows.append((f"f({current:g})", undef_lbl))
                    raw_lines.append(f"f({current:g}) = {undef_lbl}")
                    result_lines.append(tr("calc.table.point_undef", x=x_disp))
                    continue
                if not math.isfinite(val_float):
                    self.rows.append((f"f({current:g})", undef_lbl))
                    raw_lines.append(f"f({current:g}) = {undef_lbl}")
                    result_lines.append(tr("calc.table.point_undef", x=x_disp))
                    continue

                valid_count += 1
                if val_float < min_val:
                    min_val = val_float
                if val_float > max_val:
                    max_val = val_float
                rounded_val = sympy.Float(round(val_float, 6))
                val_disp = self.formatter.format_expression(rounded_val)
                self.rows.append((f"f({current:g})", rounded_val))
                raw_lines.append(f"f({current:g}) = {round(val_float, 6):g}")
                result_lines.append(tr("calc.table.point_val", x=x_disp, val=val_disp))

            if valid_count > 0:
                min_f = sympy.Float(round(min_val, 6))
                max_f = sympy.Float(round(max_val, 6))
                min_str = self.formatter.format_expression(min_f)
                max_str = self.formatter.format_expression(max_f)
                result_lines.append(tr("calc.table.summary_min", val=min_str))
                result_lines.append(tr("calc.table.summary_max", val=max_str))
                raw_lines.append(f"Min = {round(min_val, 6):g}")
                raw_lines.append(f"Max = {round(max_val, 6):g}")
                self.rows.extend([
                    (tr("calc.table.row_min"), min_f),
                    (tr("calc.table.row_max"), max_f),
                ])
            return "\n".join(raw_lines), "\n".join(result_lines)
        except Exception as exc:
            return self._fail(tr("calc.err.invalid_data", error=exc))
