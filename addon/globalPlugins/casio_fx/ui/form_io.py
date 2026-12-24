# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from dataclasses import replace
from functools import wraps
from html import escape
import wx
import ui as nvda_ui
from ..engine.calculator import (
    HistoryManager,
    MathEngine,
    normalize_comb_op,
    normalize_vector_op,
)
from ..i18n import get_language, tr
from .html_view import alert_message, open_view

_EXTRA_KEYS = (
    ("degree_cb", "form_io.extra.degree_cb"),
    ("sign_cb", "form_io.extra.sign_cb"),
    ("coef_input", "form_io.extra.coef_input"),
    ("v1_input", "form_io.extra.v1_input"),
    ("v2_input", "form_io.extra.v2_input"),
    ("op_cb", "form_io.extra.op_cb"),
    ("func_cb", "form_io.extra.func_cb"),
    ("unit_cb", "form_io.extra.unit_cb"),
    ("val_input", "form_io.extra.val_input"),
    ("n_input", "form_io.extra.n_input"),
    ("k_input", "form_io.extra.k_input"),
)


def _is_optional_field(form, attr_or_idx, dialog):
    if form == "Vector3DDialog":
        op_code = None
        get_code = getattr(dialog, "get_selected_op_code", None)
        if callable(get_code):
            op_code = get_code()
        else:
            op_ctrl = getattr(dialog, "op_cb", None)
            op_val = op_ctrl.GetValue() if op_ctrl is not None else ""
            op_code = normalize_vector_op(op_val)
        if attr_or_idx == "v1_input" and op_code == "len_b":
            return True
        if attr_or_idx == "v2_input" and op_code == "len_a":
            return True
    elif form == "CombinatoricsDialog" and attr_or_idx == "k_input":
        op_code = None
        get_code = getattr(dialog, "get_selected_op_code", None)
        if callable(get_code):
            op_code = get_code()
        else:
            op_ctrl = getattr(dialog, "op_cb", None)
            op_val = op_ctrl.GetStringSelection() if op_ctrl is not None else ""
            op_code = normalize_comb_op(op_val)
        if op_code == "fact":
            return True
    elif form == "DerivativeDialog" and attr_or_idx == 1:
        return True
    elif form == "IntegralDialog" and attr_or_idx in (1, 2):
        return True
    return False


def _dialog_angle_unit(form):
    if form in ("TrigonometryDialog", "DerivativeDialog", "IntegralDialog"):
        return "rad"
    return None


def contents(dialog):
    MathEngine()._setup_sympy_environment()
    from ..engine.interchange import Field, prepare
    from ..engine.latex_math import el, wrap
    from ..engine.result_view import tex_text

    form = getattr(dialog, "key", type(dialog).__name__)
    angle_override = _dialog_angle_unit(form)
    records = []
    cache = {}

    def add(ctrl, idx, label, attr_key=None):
        text = ctrl.GetStringSelection() if isinstance(ctrl, wx.Choice) else ctrl.GetValue()
        opt = _is_optional_field(form, attr_key if attr_key is not None else idx, dialog)
        try:
            if isinstance(ctrl, (wx.Choice, wx.ComboBox)):
                field = Field(text, tex_text(text), wrap(el("mtext", text=text)))
            else:
                if not text.strip() and not opt:
                    raise ValueError(tr("interchange.err.required_field"))
                field = prepare(form, idx, text, optional=opt, angle_unit=angle_override)
        except (ValueError, SyntaxError, ArithmeticError, TypeError) as exc:
            ctrl.SetFocus()
            raise ValueError(f"{label}: {exc}") from exc
        cache[id(ctrl)] = field.linear
        if text.strip():
            records.append((label, replace(field, original=text)))

    for idx, ctrl in enumerate(getattr(dialog, "inputs", ())):
        add(ctrl, idx, ctrl.GetName() or tr("form_io.field_num", index=idx + 1))
    for attr_key, label_i18n_key in _EXTRA_KEYS:
        ctrl = getattr(dialog, attr_key, None)
        if ctrl is not None:
            add(ctrl, 0, tr(label_i18n_key), attr_key=attr_key)
    return cache, records


def adapted(fn):
    @wraps(fn)
    def invoke(self, event=None):
        try:
            self._fields, records = contents(self)
        except Exception as exc:
            alert_message(self, str(exc), tr("form_io.check_input_title"))
            return
        self.next_result = None
        try:
            fn(self, event)
            if self.next_result is not None:
                if len(self.next_result) == 5 and isinstance(self.next_result[2], bool):
                    raw_res, disp_res, _, rows, title = self.next_result
                    meta = ()
                else:
                    raw_res, disp_res, rows, title, *rest = self.next_result
                    meta = rest[0] if rest else ()
                self.next_result = (raw_res, disp_res, rows, title, records, meta)
        finally:
            self._fields = {}

    return invoke


def value(dialog, ctrl):
    return dialog._fields[id(ctrl)]


def insert_snippet(ctrl, text):
    if not isinstance(ctrl, wx.TextCtrl) or not ctrl.IsEditable():
        return False
    start, end = ctrl.GetSelection()
    selected = ctrl.GetStringSelection()
    if selected and "()" in text:
        idx = text.find("()") + 1
        merged = text[:idx] + selected + text[idx:]
        ctrl.Replace(start, end, merged)
        ctrl.SetInsertionPoint(start + len(merged))
        return True
    if selected and "{}" in text:
        idx = text.find("{}") + 1
        merged = text[:idx] + selected + text[idx:]
        ctrl.Replace(start, end, merged)
        next_brace = merged.find("{}", idx)
        pos = start + (next_brace + 1 if next_brace != -1 else len(merged))
        ctrl.SetInsertionPoint(pos)
        return True

    ctrl.Replace(start, end, text)
    if "()" in text:
        offset = text.find("()") + 1
    elif "{}" in text:
        offset = text.find("{}") + 1
    elif text.endswith(" dx"):
        offset = len(text) - 3
    elif "(, " in text:
        offset = text.find("(, ") + 1
    else:
        offset = len(text)
    ctrl.SetInsertionPoint(start + offset)
    return True


def recall_memory_into_focused(dialog):
    HistoryManager.ensure_loaded()
    mem = HistoryManager.memory_raw
    has_ans = HistoryManager.ans_raw != "0" or bool(HistoryManager.history)
    if not mem and not has_ans:
        nvda_ui.message(tr("form_io.memory_empty"))
        return False
    focused = dialog.FindFocus()
    if isinstance(focused, wx.TextCtrl) and focused.IsEditable():
        insert_snippet(focused, mem if mem else "Ans")
        nvda_ui.message(tr("form_io.memory_inserted"))
        return True
    return False


def clear_dialog_inputs(dialog):
    targets = list(getattr(dialog, "inputs", ()))
    for key in ("source", "coef_input", "v1_input", "v2_input", "val_input", "n_input", "k_input"):
        ctrl = getattr(dialog, key, None)
        if ctrl is not None and ctrl not in targets:
            targets.append(ctrl)
    first_editable = None
    for ctrl in targets:
        if isinstance(ctrl, wx.TextCtrl) and ctrl.IsEditable():
            ctrl.ChangeValue("")
            if first_editable is None:
                first_editable = ctrl
    if first_editable is not None:
        first_editable.SetFocus()
    nvda_ui.message(tr("form_io.cleared_inputs"))


def show_input(dialog):
    from ..engine.result_view import sources_html

    try:
        _, records = contents(dialog)
        if not records:
            nvda_ui.message(tr("form_io.no_input_yet"))
            return
        lang = escape(get_language(), quote=True)
        heading = escape(tr("form_io.entered_problem_h1"))
        open_view(
            dialog,
            f'<main lang="{lang}"><h1>{heading}</h1>' + sources_html(records) + "</main>",
            title=tr("form_io.entered_problem_title"),
        )
    except Exception as exc:
        alert_message(dialog, str(exc), tr("form_io.err_read_problem_title"))
