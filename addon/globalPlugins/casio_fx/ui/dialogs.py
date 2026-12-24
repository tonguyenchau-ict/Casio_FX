# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import wx
import api
import config
import ui as nvda_ui
from logHandler import log
from ..engine.calculator import (
    HistoryManager,
    MathEngine,
    get_comb_op_choices,
    get_trig_unit_choices,
    get_vector_op_choices,
)
from ..engine.casio_keys import (
    CasioCommandRouter,
    JumpTarget,
    STO_REGISTERS,
    iter_menu_catalog,
    normalize_search_text,
)
from ..i18n import SUPPORTED_CODES, tr, tr_lang
from .casio_pad import (
    ID_CASIO_JUMP,
    CasioPadMixin,
    cancel_speech,
    dispatch_casio_router_key,
    format_register_spoken,
    get_angle_unit_code,
    get_angle_unit_label,
    get_output_format_label,
    key_beep,
    keycode_to_casio_char,
    toggle_angle_unit,
    toggle_output_format,
)
from .form_io import adapted, recall_memory_into_focused, show_input, value
from .html_view import alert_message, open_view, save, show_outline

ID_RESULT_BACK = wx.ID_HIGHEST + 581


def _get_output_format():
    try:
        return str(config.conf["casio_fx"]["outputFormat"]).lower()
    except Exception:
        return "linear"


def _table_point_prefixes():
    prefixes = []
    for lang in SUPPORTED_CODES:
        probe = tr_lang(lang, "calc.table.point_undef", x="\x00")
        head = probe.split("\x00", 1)[0]
        if head and head not in prefixes:
            prefixes.append(head)
    return tuple(prefixes)


def _equals_connectors():
    words = []
    for lang in SUPPORTED_CODES:
        w = tr_lang(lang, "math.rel_eq")
        if w and w not in words:
            words.append(w)
    return tuple(words)


def _resolve_row_index(lines, line_idx, rows):
    if not rows or line_idx is None or line_idx < 0 or line_idx >= len(lines):
        return None
    line = lines[line_idx].strip()
    if not line:
        return None
    eq_words = _equals_connectors()
    for r_idx, (label, _) in enumerate(rows):
        prefixes = (f"{label}:", f"{label} =") + tuple(f"{label} {w} " for w in eq_words)
        if line.startswith(prefixes):
            return r_idx
    pt_prefixes = _table_point_prefixes()
    if pt_prefixes and line.startswith(pt_prefixes):
        pt_lines = [i for i, ln in enumerate(lines) if ln.strip().startswith(pt_prefixes)]
        if line_idx in pt_lines:
            pt_pos = pt_lines.index(line_idx)
            f_rows = [i for i, (lbl, _) in enumerate(rows) if lbl.startswith("f(")]
            if pt_pos < len(f_rows):
                return f_rows[pt_pos]
    if "(Min)" in line:
        for r_idx, (lbl, _) in enumerate(rows):
            if lbl.startswith("Min"):
                return r_idx
    if "(Max)" in line:
        for r_idx, (lbl, _) in enumerate(rows):
            if lbl.startswith("Max"):
                return r_idx
    if len(lines) == len(rows) + 1:
        return line_idx - 1 if line_idx >= 1 else 0
    if len(lines) == len(rows):
        return line_idx
    return None


class CasioResultDialog(wx.Dialog, CasioPadMixin):
    def __init__(self, parent, raw_text, display_text, rows=(), title=None, sources=(), meta=()):
        resolved_title = title if title is not None else tr("result.default_row_label")
        super().__init__(
            parent,
            title=tr("ui.result.win_title", title=resolved_title),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.init_casio_pad()
        from ..engine.result_view import AnswerView

        self.answer = AnswerView(raw_text, display_text, rows, resolved_title, sources, meta=meta)
        self.current_raw, self.current_display = self.answer.text()
        HistoryManager.add(
            self.current_raw,
            self.current_display,
            title=resolved_title,
            ans_value=self.answer.primary_scalar(),
        )

        initial_text = (
            self.current_raw
            if _get_output_format() == "raw" and self.current_raw
            else self.current_display
        )
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        self.status_lbl = wx.StaticText(self, label=self._build_status_text())
        main_sizer.Add(self.status_lbl, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

        self.result_box = wx.StaticBoxSizer(wx.VERTICAL, self, label=tr("ui.result.box_label"))
        self.result_ctrl = wx.TextCtrl(
            self,
            name=tr("ui.result.ctrl_name"),
            style=wx.TE_READONLY | wx.TE_MULTILINE,
            size=(520, 220),
        )
        self.result_ctrl.SetValue(initial_text)
        self.result_ctrl.SetInsertionPoint(0)
        self.read_row = -1
        self.result_box.Add(self.result_ctrl, 1, wx.EXPAND | wx.ALL, 6)
        main_sizer.Add(self.result_box, 1, wx.EXPAND | wx.ALL, 8)

        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.back_btn = wx.Button(self, wx.ID_OK, label=tr("ui.result.btn_edit"))
        self.back_btn.SetDefault()
        self.back_btn.Bind(wx.EVT_BUTTON, self.on_back)

        self.sd_btn = wx.Button(self, wx.ID_ANY, label=tr("ui.result.btn_decimal"))
        self.sd_btn.Enable(self.answer.can_toggle())
        self.sd_btn.Bind(wx.EVT_BUTTON, self.on_sd)

        self.optn_btn = wx.Button(self, wx.ID_ANY, label=tr("ui.result.btn_optn"))
        self.optn_btn.Bind(wx.EVT_BUTTON, lambda e: self.open_casio_optn_menu(force_result_menu=True))

        self.close_btn = wx.Button(self, wx.ID_CANCEL, label=tr("ui.common.btn_close_esc"))
        self.close_btn.Bind(wx.EVT_BUTTON, self.on_close)

        for b in (self.back_btn, self.sd_btn, self.optn_btn, self.close_btn):
            btn_sizer.Add(b, 0, wx.ALL, 4)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_CENTER | wx.BOTTOM, 8)

        self.SetSizerAndFit(main_sizer)
        self.CentreOnScreen()
        self.result_ctrl.SetFocus()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)

    def _build_status_text(self):
        from ..engine.result_view import get_decimal_places

        parts = []
        summary = self.answer.problem_summary()
        if summary:
            parts.append(tr("ui.result.status_prob", summary=summary))
        parts.append(tr("ui.result.status_angle", unit=get_angle_unit_label()))
        if self.answer.decimal:
            parts.append(tr("ui.result.status_dec", digits=get_decimal_places()))
        else:
            parts.append(tr("ui.result.status_exact"))
        parts.append(tr("ui.result.status_fmt", fmt=get_output_format_label()))
        if self.answer.meta:
            parts.append(tr("ui.result.status_meta"))
        return " | ".join(parts)

    def _move_caret_to_logical_line(self, line_idx):
        py_val = self.result_ctrl.GetValue().replace("\r\n", "\n")
        parts = py_val.split("\n")
        if 0 <= line_idx < len(parts):
            last_pos = self.result_ctrl.GetLastPosition()
            n_breaks = py_val.count("\n")
            nl_width = 2 if n_breaks > 0 and last_pos == len(py_val) + n_breaks else 1
            pos = sum(len(parts[j]) + nl_width for j in range(line_idx))
            self.result_ctrl.SetInsertionPoint(min(pos, last_pos))

    def get_active_row_index(self):
        lines = self.result_ctrl.GetValue().splitlines()
        if not lines or not self.answer.rows:
            return None
        line_idx = self.read_row
        if line_idx < 0:
            try:
                caret = self.result_ctrl.GetInsertionPoint()
                prefix = self.result_ctrl.GetRange(0, max(0, caret))
                line_idx = prefix.count("\n")
            except Exception:
                line_idx = 0
        return _resolve_row_index(lines, line_idx, self.answer.rows)

    def on_casio_sd(self):
        if self.answer.can_toggle():
            self.on_sd(None)
        else:
            nvda_ui.message(tr("ui.result.already_exact"))

    def on_casio_ac(self):
        self.on_back(None)

    def on_casio_setup_changed(self):
        self.SetTitle(tr("ui.result.win_title", title=self.answer.title))
        if self.answer.decimal:
            self.current_raw, self.current_display = self.answer.text()
        shown = (
            self.current_raw
            if _get_output_format() == "raw" and self.current_raw
            else self.current_display
        )
        self.result_box.GetStaticBox().SetLabel(tr("ui.result.box_label"))
        self.result_ctrl.SetName(tr("ui.result.ctrl_name"))
        self.result_ctrl.ChangeValue(shown)
        self.result_ctrl.SetInsertionPoint(0)
        self.read_row = -1
        self.back_btn.SetLabel(tr("ui.result.btn_edit"))
        self.sd_btn.SetLabel(
            tr("ui.result.btn_exact") if self.answer.decimal else tr("ui.result.btn_decimal")
        )
        self.optn_btn.SetLabel(tr("ui.result.btn_optn"))
        self.close_btn.SetLabel(tr("ui.common.btn_close_esc"))
        self.status_lbl.SetLabel(self._build_status_text())
        self.Layout()

    def on_casio_outline(self):
        try:
            from xml.etree import ElementTree as ET
            from ..engine.exam_read import outline

            ml = self.answer.mathml()
            blocks = [outline(ET.fromstring(ml))]
            if self.answer.meta:
                for k, v in self.answer.meta:
                    try:
                        meta_ml = self.answer._value_to_mathml(v)
                        blocks.append(outline(ET.fromstring(meta_ml), prefix=k))
                    except Exception:
                        blocks.append((f"{k}: {v}", []))
            show_outline(
                self,
                tr("pad.outline_title", title=self.answer.title),
                blocks,
                mathml=ml,
            )
        except Exception:
            nvda_ui.message(tr("ui.result.outline_error"))

    def on_char_hook(self, event):
        if self.handle_casio_char_hook(event):
            return
        keycode = event.GetKeyCode()
        alt_only = event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        ctrl_only = event.ControlDown() and not event.AltDown() and not event.ShiftDown()
        ctrl_shift = event.ControlDown() and event.ShiftDown() and not event.AltDown()
        no_mod = not event.HasAnyModifiers()

        if no_mod and keycode in (wx.WXK_UP, wx.WXK_DOWN, wx.WXK_HOME, wx.WXK_END):
            self.read_row = -1

        if ctrl_shift and keycode == ord("C"):
            self.copy_mathml()
            return

        if ctrl_shift and keycode == ord("T"):
            self.copy_result_text()
            return

        if ctrl_only and keycode in (wx.WXK_UP, wx.WXK_DOWN):
            lines = self.result_ctrl.GetValue().splitlines()
            if lines:
                step = 1 if keycode == wx.WXK_DOWN else -1
                if self.read_row < 0:
                    self.read_row = 0 if step > 0 else len(lines) - 1
                else:
                    self.read_row = min(len(lines) - 1, max(0, self.read_row + step))
                self._move_caret_to_logical_line(self.read_row)
                nvda_ui.message(
                    tr(
                        "ui.result.line_pos",
                        cur=self.read_row + 1,
                        total=len(lines),
                        text=lines[self.read_row],
                    )
                )
            return

        if alt_only:
            if keycode == ord("H"):
                self.preview()
                return
            if keycode == ord("C"):
                self.copy_code()
                return
            if keycode == ord("S"):
                self.export()
                return
            if keycode == ord("R"):
                self.replay_result()
                return
            if keycode == wx.WXK_LEFT:
                self.on_back(None)
                return

        if (
            keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
            and no_mod
            and self.FindFocus() == self.result_ctrl
        ):
            self.on_back(None)
            return
        if keycode == wx.WXK_ESCAPE:
            self.on_close(None)
            return
        event.Skip()

    def replay_result(self, event=None):
        nvda_ui.message(self.current_display)

    def preview(self, event=None):
        open_view(
            self,
            self.answer.html(),
            title=tr("ui.result.html_title", title=self.answer.title),
        )

    def export(self, event=None):
        save(self, self.answer.html())

    def copy_result_text(self, event=None):
        text = self.result_ctrl.GetValue()
        nvda_ui.message(
            tr("latex_ui.copied_result")
            if text and api.copyToClip(text)
            else tr("ui.result.no_copy_result")
        )

    def copy_full(self, event=None):
        text = self.answer.copy_full_text()
        nvda_ui.message(
            tr("latex_ui.copied_full") if api.copyToClip(text) else tr("latex_ui.copy_failed")
        )

    def copy_mathml(self, event=None):
        nvda_ui.message(
            tr("latex_ui.copied_mathml")
            if api.copyToClip(self.answer.mathml())
            else tr("latex_ui.copy_failed")
        )

    def copy_code(self, event=None):
        text = self.answer.tex()
        nvda_ui.message(
            tr("ui.result.copied_latex")
            if text and api.copyToClip(text)
            else tr("ui.result.no_copy_formula")
        )

    def on_sd(self, event):
        self.current_raw, self.current_display = self.answer.toggle()
        shown = (
            self.current_raw
            if _get_output_format() == "raw" and self.current_raw
            else self.current_display
        )
        self.result_ctrl.ChangeValue(shown)
        self.result_ctrl.SetInsertionPoint(0)
        self.read_row = -1
        self.sd_btn.SetLabel(
            tr("ui.result.btn_exact") if self.answer.decimal else tr("ui.result.btn_decimal")
        )
        self.status_lbl.SetLabel(self._build_status_text())
        self.Layout()
        prefix = (
            tr("ui.result.sd_decimal_prefix")
            if self.answer.decimal
            else tr("ui.result.sd_exact_prefix")
        )
        nvda_ui.message(prefix + self.current_display)

    def on_memory(self, event):
        scalar_val = self.get_casio_scalar()
        raw_to_save = str(scalar_val) if scalar_val is not None else self.current_raw
        HistoryManager.set_memory(raw_to_save, self.current_display)
        nvda_ui.message(tr("latex_ui.saved_m"))

    def on_main_menu(self, event):
        self._trigger_casio_jump(
            JumpTarget(
                kind="main_menu",
                key="MainMenuDialog",
                label=tr("ui.common.main_menu_label"),
                code="",
            )
        )

    def on_back(self, event):
        self.EndModal(ID_RESULT_BACK)

    def on_close(self, event):
        self.EndModal(wx.ID_CANCEL)


class BaseMathDialog(wx.Dialog, CasioPadMixin):
    grid_columns = 0

    def __init__(self, parent, title, labels=(), mode_code="", title_key=None, label_keys=()):
        self._title_key = title_key
        self._label_keys = tuple(label_keys)
        resolved_title = tr(title_key) if title_key else title
        resolved_labels = tuple(tr(k) if k.startswith("ui.") else k for k in label_keys) if label_keys else tuple(labels)
        super().__init__(
            parent,
            title=resolved_title,
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self._field_labels = resolved_labels
        self._static_labels = []
        self.init_casio_pad(mode_code=mode_code, is_latex=False)
        self.main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.inputs = []
        self._build_form_fields()
        self._build_action_buttons(self.main_sizer)
        self.SetSizerAndFit(self.main_sizer)
        self.CentreOnScreen()
        first_ctrl = self.get_initial_focus_ctrl()
        if first_ctrl is not None:
            first_ctrl.SetFocus()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)

    def _build_form_fields(self):
        if not self._field_labels:
            return
        if self.grid_columns > 0:
            grid = wx.FlexGridSizer(cols=self.grid_columns * 2, vgap=6, hgap=8)
            for col_idx in range(self.grid_columns):
                grid.AddGrowableCol(col_idx * 2 + 1, 1)
            for label_text in self._field_labels:
                lbl = wx.StaticText(self, label=label_text)
                ctrl = wx.TextCtrl(self, name=label_text, size=(85, -1))
                grid.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)
                grid.Add(ctrl, 1, wx.EXPAND | wx.RIGHT, 4)
                self._static_labels.append(lbl)
                self.inputs.append(ctrl)
            self.main_sizer.Add(grid, 1, wx.EXPAND | wx.ALL, 8)
            return

        for label_text in self._field_labels:
            lbl = wx.StaticText(self, label=label_text)
            self.main_sizer.Add(lbl, 0, wx.LEFT | wx.TOP, 6)
            ctrl = wx.TextCtrl(self, name=label_text, size=(420, -1))
            self.main_sizer.Add(ctrl, 0, wx.EXPAND | wx.ALL, 5)
            self._static_labels.append(lbl)
            self.inputs.append(ctrl)

    def get_initial_focus_ctrl(self):
        return self.inputs[0] if self.inputs else None

    def get_reedit_focus_ctrl(self):
        return self.get_initial_focus_ctrl()

    def _build_action_buttons(self, sizer):
        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.calc_btn = wx.Button(self, wx.ID_OK, label=tr("ui.form.btn_calc"))
        self.calc_btn.SetDefault()
        self.calc_btn.Bind(wx.EVT_BUTTON, self.on_calculate)

        self.back_btn = wx.Button(self, wx.ID_ANY, label=tr("ui.form.btn_menu"))
        self.back_btn.Bind(wx.EVT_BUTTON, self.on_back)

        self.close_btn = wx.Button(self, wx.ID_CANCEL, label=tr("ui.common.btn_close_esc"))
        self.close_btn.Bind(wx.EVT_BUTTON, self.on_close)

        btn_sizer.Add(self.calc_btn, 0, wx.ALL, 5)
        btn_sizer.Add(self.back_btn, 0, wx.ALL, 5)
        btn_sizer.Add(self.close_btn, 0, wx.ALL, 5)
        sizer.Add(btn_sizer, 0, wx.ALIGN_CENTER | wx.BOTTOM, 4)

    def _refresh_base_labels(self):
        if self._title_key:
            self.SetTitle(tr(self._title_key))
        if self._label_keys and len(self._label_keys) == len(self._static_labels) == len(self.inputs):
            for k, lbl_ctrl, inp_ctrl in zip(self._label_keys, self._static_labels, self.inputs):
                txt = tr(k) if k.startswith("ui.") else k
                lbl_ctrl.SetLabel(txt)
                inp_ctrl.SetName(txt)
        self.calc_btn.SetLabel(tr("ui.form.btn_calc"))
        self.back_btn.SetLabel(tr("ui.form.btn_menu"))
        self.close_btn.SetLabel(tr("ui.common.btn_close_esc"))

    def on_casio_setup_changed(self):
        self._refresh_base_labels()
        self.Layout()

    def on_char_hook(self, event):
        if self.handle_casio_char_hook(event):
            return
        keycode = event.GetKeyCode()
        alt_only = event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        if alt_only:
            if keycode == ord("H"):
                show_input(self)
                return
            if keycode == wx.WXK_LEFT:
                self.on_back(None)
                return
            if keycode == ord("M"):
                recall_memory_into_focused(self)
                return
        if (
            keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
            and not event.HasAnyModifiers()
            and not isinstance(self.FindFocus(), wx.Button)
        ):
            self.on_calculate(None)
            return
        if keycode == wx.WXK_ESCAPE:
            self.on_close(None)
            return
        event.Skip()

    def _store_engine_result(self, engine, raw_res, display_res):
        if HistoryManager.is_error_result(
            raw_res,
            display_res,
            is_error=getattr(engine, "has_error", None),
        ):
            alert_message(self, str(display_res), tr("ui.form.err_calc_title"))
            return
        has_rows = bool(raw_res or engine.rows)
        self.next_result = (
            raw_res,
            display_res,
            engine.rows if has_rows else (),
            self.GetTitle(),
            engine.meta if has_rows else (),
        )
        self.EndModal(wx.ID_OK)

    def on_back(self, event):
        self._trigger_casio_jump(
            JumpTarget(
                kind="main_menu",
                key="MainMenuDialog",
                label=tr("ui.common.main_menu_label"),
                code="",
            )
        )

    def on_calculate(self, event):
        pass

    def on_close(self, event):
        self.EndModal(wx.ID_CANCEL)


class ExpressionDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.expr.title",
            label_keys=("ui.dlg.expr.f0",),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.evaluate_expression(value(self, self.inputs[0]))
        self._store_engine_result(engine, raw_res, display_res)


class ComplexNumberDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.cplx.title",
            label_keys=("ui.dlg.cplx.f0",),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.analyze_complex_number(value(self, self.inputs[0]))
        self._store_engine_result(engine, raw_res, display_res)


class QuadraticEquationDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.quad.title",
            label_keys=("ui.dlg.coef_a", "ui.dlg.coef_b", "ui.dlg.coef_c"),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.solve_quadratic(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
            value(self, self.inputs[2]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class CubicEquationDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.cubic.title",
            label_keys=("ui.dlg.coef_a", "ui.dlg.coef_b", "ui.dlg.coef_c", "ui.dlg.coef_d"),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.solve_cubic(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
            value(self, self.inputs[2]),
            value(self, self.inputs[3]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class QuarticEquationDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.quartic.title",
            label_keys=(
                "ui.dlg.coef_a",
                "ui.dlg.coef_b",
                "ui.dlg.coef_c",
                "ui.dlg.coef_d",
                "ui.dlg.coef_e",
            ),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.solve_quartic(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
            value(self, self.inputs[2]),
            value(self, self.inputs[3]),
            value(self, self.inputs[4]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class SolveArbitraryDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.solve.title",
            label_keys=("ui.dlg.solve.f0",),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.solve_arbitrary_equation(value(self, self.inputs[0]))
        self._store_engine_result(engine, raw_res, display_res)


class LinearSystem2Dialog(BaseMathDialog):
    grid_columns = 3

    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.lin2.title",
            label_keys=(
                "ui.dlg.lin2.a1",
                "ui.dlg.lin2.b1",
                "ui.dlg.lin2.c1",
                "ui.dlg.lin2.a2",
                "ui.dlg.lin2.b2",
                "ui.dlg.lin2.c2",
            ),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        vals = [value(self, ctrl) for ctrl in self.inputs]
        raw_res, display_res = engine.solve_linear_system_2(*vals)
        self._store_engine_result(engine, raw_res, display_res)


class LinearSystem3Dialog(BaseMathDialog):
    grid_columns = 4

    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.lin3.title",
            label_keys=("a1:", "b1:", "c1:", "d1:", "a2:", "b2:", "c2:", "d2:", "a3:", "b3:", "c3:", "d3:"),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        vals = [value(self, ctrl) for ctrl in self.inputs]
        raw_res, display_res = engine.solve_linear_system_3(*vals)
        self._store_engine_result(engine, raw_res, display_res)


class LinearSystem4Dialog(BaseMathDialog):
    grid_columns = 5

    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.lin4.title",
            label_keys=(
                "a1:", "b1:", "c1:", "d1:", "e1:",
                "a2:", "b2:", "c2:", "d2:", "e2:",
                "a3:", "b3:", "c3:", "d3:", "e3:",
                "a4:", "b4:", "c4:", "d4:", "e4:",
            ),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        vals = [value(self, ctrl) for ctrl in self.inputs]
        raw_res, display_res = engine.solve_linear_system_4(*vals)
        self._store_engine_result(engine, raw_res, display_res)


class InequalityDialog(BaseMathDialog):
    _DEGREES = (2, 3, 4)
    _SIGNS = (">", "<", ">=", "<=")

    def __init__(self, parent, degree=None, sign=None):
        self._preset_degree = degree
        self._preset_sign = sign
        super().__init__(parent, "", mode_code="A", title_key="ui.dlg.ineq.title")

    def _degree_choices(self):
        return [tr("ui.dlg.ineq.deg_item", deg=d) for d in self._DEGREES]

    def _build_form_fields(self):
        self.deg_lbl = wx.StaticText(self, label=tr("ui.dlg.ineq.deg_lbl"))
        self.main_sizer.Add(self.deg_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.degree_cb = wx.ComboBox(
            self,
            name=tr("ui.dlg.ineq.deg_name"),
            choices=self._degree_choices(),
            style=wx.CB_READONLY,
        )
        deg_idx = {2: 0, 3: 1, 4: 2}.get(self._preset_degree, 0)
        self.degree_cb.SetSelection(deg_idx)
        self.main_sizer.Add(self.degree_cb, 0, wx.EXPAND | wx.ALL, 5)

        self.sign_lbl = wx.StaticText(self, label=tr("ui.dlg.ineq.sign_lbl"))
        self.main_sizer.Add(self.sign_lbl, 0, wx.LEFT | wx.TOP, 6)
        sign_choices = list(self._SIGNS)
        self.sign_cb = wx.ComboBox(
            self,
            name=tr("ui.dlg.ineq.sign_name"),
            choices=sign_choices,
            style=wx.CB_READONLY,
        )
        self.sign_cb.SetSelection(
            sign_choices.index(self._preset_sign) if self._preset_sign in sign_choices else 0
        )
        self.main_sizer.Add(self.sign_cb, 0, wx.EXPAND | wx.ALL, 5)

        self.coef_lbl = wx.StaticText(self, label=tr("ui.dlg.ineq.coef_lbl"))
        self.main_sizer.Add(self.coef_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.coef_input = wx.TextCtrl(self, name=tr("ui.dlg.ineq.coef_name"), size=(420, -1))
        self.main_sizer.Add(self.coef_input, 0, wx.EXPAND | wx.ALL, 5)

    def on_casio_setup_changed(self):
        self._refresh_base_labels()
        self.deg_lbl.SetLabel(tr("ui.dlg.ineq.deg_lbl"))
        self.degree_cb.SetName(tr("ui.dlg.ineq.deg_name"))
        sel_deg = max(0, self.degree_cb.GetSelection())
        self.degree_cb.Set(self._degree_choices())
        self.degree_cb.SetSelection(min(sel_deg, len(self._DEGREES) - 1))
        self.sign_lbl.SetLabel(tr("ui.dlg.ineq.sign_lbl"))
        self.sign_cb.SetName(tr("ui.dlg.ineq.sign_name"))
        self.coef_lbl.SetLabel(tr("ui.dlg.ineq.coef_lbl"))
        self.coef_input.SetName(tr("ui.dlg.ineq.coef_name"))
        self.Layout()

    def get_initial_focus_ctrl(self):
        if self._preset_degree is not None and self._preset_sign is not None:
            return self.coef_input
        return self.degree_cb

    def get_reedit_focus_ctrl(self):
        return self.coef_input

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        deg_idx = max(0, min(len(self._DEGREES) - 1, self.degree_cb.GetSelection()))
        deg = self._DEGREES[deg_idx]
        sign_idx = max(0, min(len(self._SIGNS) - 1, self.sign_cb.GetSelection()))
        sign = self._SIGNS[sign_idx]
        raw_coefs = value(self, self.coef_input).replace(";", ",").split(",")
        coefs = [c.strip() for c in raw_coefs if c.strip()]
        while len(coefs) < 5:
            coefs.append("0")
        raw_res, display_res = engine.solve_inequality(deg, sign, *coefs[:5])
        self._store_engine_result(engine, raw_res, display_res)


class Vector3DDialog(BaseMathDialog):
    def __init__(self, parent):
        self._op_codes = ()
        super().__init__(parent, "", mode_code="5-1", title_key="ui.dlg.vec.title")

    def _build_form_fields(self):
        self.v1_lbl = wx.StaticText(self, label=tr("ui.dlg.vec.v1_lbl"))
        self.main_sizer.Add(self.v1_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.v1_input = wx.TextCtrl(self, name=tr("ui.dlg.vec.v1_name"), size=(420, -1))
        self.v1_input.SetValue("1, 2, 3")
        self.main_sizer.Add(self.v1_input, 0, wx.EXPAND | wx.ALL, 5)

        self.v2_lbl = wx.StaticText(self, label=tr("ui.dlg.vec.v2_lbl"))
        self.main_sizer.Add(self.v2_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.v2_input = wx.TextCtrl(self, name=tr("ui.dlg.vec.v2_name"), size=(420, -1))
        self.v2_input.SetValue("4, 5, 6")
        self.main_sizer.Add(self.v2_input, 0, wx.EXPAND | wx.ALL, 5)

        self.op_lbl = wx.StaticText(self, label=tr("ui.dlg.vec.op_lbl"))
        self.main_sizer.Add(self.op_lbl, 0, wx.LEFT | wx.TOP, 6)
        pairs = get_vector_op_choices()
        self._op_codes = tuple(code for code, _ in pairs)
        self.op_cb = wx.ComboBox(
            self,
            name=tr("ui.dlg.vec.op_name"),
            choices=[lbl for _, lbl in pairs],
            style=wx.CB_READONLY,
        )
        self.op_cb.SetSelection(0)
        self.main_sizer.Add(self.op_cb, 0, wx.EXPAND | wx.ALL, 5)

    def get_selected_op_code(self):
        idx = max(0, min(len(self._op_codes) - 1, self.op_cb.GetSelection()))
        return self._op_codes[idx]

    def on_casio_setup_changed(self):
        self._refresh_base_labels()
        self.v1_lbl.SetLabel(tr("ui.dlg.vec.v1_lbl"))
        self.v1_input.SetName(tr("ui.dlg.vec.v1_name"))
        self.v2_lbl.SetLabel(tr("ui.dlg.vec.v2_lbl"))
        self.v2_input.SetName(tr("ui.dlg.vec.v2_name"))
        self.op_lbl.SetLabel(tr("ui.dlg.vec.op_lbl"))
        self.op_cb.SetName(tr("ui.dlg.vec.op_name"))
        sel = max(0, self.op_cb.GetSelection())
        pairs = get_vector_op_choices()
        self._op_codes = tuple(code for code, _ in pairs)
        self.op_cb.Set([lbl for _, lbl in pairs])
        self.op_cb.SetSelection(min(sel, len(self._op_codes) - 1))
        self.Layout()

    def get_initial_focus_ctrl(self):
        return self.v1_input

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.calculate_vector_3d(
            value(self, self.v1_input),
            value(self, self.v2_input),
            self.get_selected_op_code(),
        )
        self._store_engine_result(engine, raw_res, display_res)


class PrimeFactorDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.prime.title",
            label_keys=("ui.dlg.prime.f0",),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.prime_factorization(value(self, self.inputs[0]))
        self._store_engine_result(engine, raw_res, display_res)


class TrigonometryDialog(BaseMathDialog):
    _FUNCS = ("sin", "cos", "tan", "cot", "arcsin", "arccos", "arctan")

    def __init__(self, parent):
        self._unit_codes = ("deg", "rad")
        super().__init__(parent, "", mode_code="4-6", title_key="ui.dlg.trig.title")

    def _build_form_fields(self):
        self.func_lbl = wx.StaticText(self, label=tr("ui.dlg.trig.func_lbl"))
        self.main_sizer.Add(self.func_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.func_cb = wx.ComboBox(
            self,
            name=tr("ui.dlg.trig.func_name"),
            choices=list(self._FUNCS),
            style=wx.CB_READONLY,
        )
        self.func_cb.SetSelection(0)
        self.main_sizer.Add(self.func_cb, 0, wx.EXPAND | wx.ALL, 5)

        self.val_lbl = wx.StaticText(self, label=tr("ui.dlg.trig.val_lbl"))
        self.main_sizer.Add(self.val_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.val_input = wx.TextCtrl(self, name=tr("ui.dlg.trig.val_name"), size=(420, -1))
        self.main_sizer.Add(self.val_input, 0, wx.EXPAND | wx.ALL, 5)

        self.unit_lbl = wx.StaticText(self, label=tr("ui.dlg.trig.unit_lbl"))
        self.main_sizer.Add(self.unit_lbl, 0, wx.LEFT | wx.TOP, 6)
        unit_pairs = get_trig_unit_choices()
        self._unit_codes = tuple(code for code, _ in unit_pairs)
        self.unit_cb = wx.ComboBox(
            self,
            name=tr("ui.dlg.trig.unit_name"),
            choices=[lbl for _, lbl in unit_pairs],
            style=wx.CB_READONLY,
        )
        self.unit_cb.SetSelection(0 if get_angle_unit_code() == "deg" else 1)
        self.main_sizer.Add(self.unit_cb, 0, wx.EXPAND | wx.ALL, 5)

    def get_initial_focus_ctrl(self):
        return self.func_cb

    def get_reedit_focus_ctrl(self):
        return self.val_input

    def on_casio_setup_changed(self):
        self._refresh_base_labels()
        self.func_lbl.SetLabel(tr("ui.dlg.trig.func_lbl"))
        self.func_cb.SetName(tr("ui.dlg.trig.func_name"))
        self.val_lbl.SetLabel(tr("ui.dlg.trig.val_lbl"))
        self.val_input.SetName(tr("ui.dlg.trig.val_name"))
        self.unit_lbl.SetLabel(tr("ui.dlg.trig.unit_lbl"))
        self.unit_cb.SetName(tr("ui.dlg.trig.unit_name"))
        unit_pairs = get_trig_unit_choices()
        self._unit_codes = tuple(code for code, _ in unit_pairs)
        self.unit_cb.Set([lbl for _, lbl in unit_pairs])
        self.unit_cb.SetSelection(0 if get_angle_unit_code() == "deg" else 1)
        self.Layout()

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        f_idx = max(0, min(len(self._FUNCS) - 1, self.func_cb.GetSelection()))
        u_idx = max(0, min(len(self._unit_codes) - 1, self.unit_cb.GetSelection()))
        raw_res, display_res = engine.calculate_trigonometry(
            self._FUNCS[f_idx],
            value(self, self.val_input),
            self._unit_codes[u_idx],
        )
        self._store_engine_result(engine, raw_res, display_res)


class TableModeDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.table.title",
            label_keys=(
                "ui.dlg.table.f0",
                "ui.dlg.table.f1",
                "ui.dlg.table.f2",
                "ui.dlg.table.f3",
            ),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.generate_table(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
            value(self, self.inputs[2]),
            value(self, self.inputs[3]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class DerivativeDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.deriv.title",
            label_keys=("ui.dlg.deriv.f0", "ui.dlg.deriv.f1"),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.calculate_derivative(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class IntegralDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.int.title",
            label_keys=("ui.dlg.int.f0", "ui.dlg.int.f1", "ui.dlg.int.f2"),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.calculate_integral(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
            value(self, self.inputs[2]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class CombinatoricsDialog(BaseMathDialog):
    def __init__(self, parent):
        self._op_codes = ()
        super().__init__(parent, "", mode_code="3-6", title_key="ui.dlg.comb.title")

    def _build_form_fields(self):
        self.op_lbl = wx.StaticText(self, label=tr("ui.dlg.comb.op_lbl"))
        self.main_sizer.Add(self.op_lbl, 0, wx.LEFT | wx.TOP, 6)
        pairs = get_comb_op_choices()
        self._op_codes = tuple(code for code, _ in pairs)
        self.op_cb = wx.ComboBox(
            self,
            name=tr("ui.dlg.comb.op_name"),
            choices=[lbl for _, lbl in pairs],
            style=wx.CB_READONLY,
        )
        self.op_cb.SetSelection(0)
        self.main_sizer.Add(self.op_cb, 0, wx.EXPAND | wx.ALL, 5)

        self.n_lbl = wx.StaticText(self, label=tr("ui.dlg.comb.n_lbl"))
        self.main_sizer.Add(self.n_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.n_input = wx.TextCtrl(self, name="n", size=(420, -1))
        self.main_sizer.Add(self.n_input, 0, wx.EXPAND | wx.ALL, 5)

        self.k_lbl = wx.StaticText(self, label=tr("ui.dlg.comb.k_lbl"))
        self.main_sizer.Add(self.k_lbl, 0, wx.LEFT | wx.TOP, 6)
        self.k_input = wx.TextCtrl(self, name="k", size=(420, -1))
        self.main_sizer.Add(self.k_input, 0, wx.EXPAND | wx.ALL, 5)

    def get_selected_op_code(self):
        idx = max(0, min(len(self._op_codes) - 1, self.op_cb.GetSelection()))
        return self._op_codes[idx]

    def on_casio_setup_changed(self):
        self._refresh_base_labels()
        self.op_lbl.SetLabel(tr("ui.dlg.comb.op_lbl"))
        self.op_cb.SetName(tr("ui.dlg.comb.op_name"))
        sel = max(0, self.op_cb.GetSelection())
        pairs = get_comb_op_choices()
        self._op_codes = tuple(code for code, _ in pairs)
        self.op_cb.Set([lbl for _, lbl in pairs])
        self.op_cb.SetSelection(min(sel, len(self._op_codes) - 1))
        self.n_lbl.SetLabel(tr("ui.dlg.comb.n_lbl"))
        self.k_lbl.SetLabel(tr("ui.dlg.comb.k_lbl"))
        self.Layout()

    def get_initial_focus_ctrl(self):
        return self.op_cb

    def get_reedit_focus_ctrl(self):
        return self.n_input

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.calculate_combinatorics(
            value(self, self.n_input),
            value(self, self.k_input),
            self.get_selected_op_code(),
        )
        self._store_engine_result(engine, raw_res, display_res)


class RegressionDialog(BaseMathDialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            "",
            title_key="ui.dlg.reg.title",
            label_keys=("ui.dlg.reg.f0", "ui.dlg.reg.f1"),
        )

    @adapted
    def on_calculate(self, event):
        engine = MathEngine()
        raw_res, display_res = engine.calculate_regression(
            value(self, self.inputs[0]),
            value(self, self.inputs[1]),
        )
        self._store_engine_result(engine, raw_res, display_res)


class HistoryDialog(wx.Dialog, CasioPadMixin):
    def __init__(self, parent):
        super().__init__(
            parent,
            title=tr("ui.hist.title"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.init_casio_pad(mode_code="H")
        HistoryManager.ensure_loaded()

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.result_ctrl = wx.TextCtrl(
            self,
            name=tr("ui.hist.ctrl_name"),
            style=wx.TE_READONLY | wx.TE_MULTILINE,
            size=(480, 320),
        )
        main_sizer.Add(self.result_ctrl, 1, wx.EXPAND | wx.ALL, 10)

        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.back_btn = wx.Button(self, wx.ID_OK, label=tr("ui.hist.btn_back"))
        self.back_btn.SetDefault()
        self.back_btn.Bind(wx.EVT_BUTTON, self.on_back)

        self.clear_btn = wx.Button(self, wx.ID_ANY, label=tr("ui.hist.btn_clear"))
        self.clear_btn.Bind(wx.EVT_BUTTON, self.on_clear_history)

        self.close_btn = wx.Button(self, wx.ID_CANCEL, label=tr("ui.common.btn_close"))
        self.close_btn.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CANCEL))

        btn_sizer.Add(self.back_btn, 0, wx.ALL, 5)
        btn_sizer.Add(self.clear_btn, 0, wx.ALL, 5)
        btn_sizer.Add(self.close_btn, 0, wx.ALL, 5)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_CENTER | wx.BOTTOM, 5)

        self._refresh_content()
        self.SetSizerAndFit(main_sizer)
        self.CentreOnScreen()
        self.result_ctrl.SetFocus()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)

    def _refresh_content(self):
        is_raw = _get_output_format() == "raw"
        lines = [tr("ui.hist.sec_regs")]
        ans_val = HistoryManager.ans_raw if is_raw else HistoryManager.ans_display
        lines.append(f"Ans = {ans_val or '0'}")
        for reg in STO_REGISTERS:
            reg_val = (
                HistoryManager.registers.get(reg, "0")
                if is_raw
                else format_register_spoken(reg)
            )
            lines.append(f"{reg} = {reg_val}")
        mem_text = HistoryManager.memory_raw if is_raw else HistoryManager.memory_display
        lines.append(tr("ui.hist.mem_m_line", val=mem_text if mem_text else tr("ui.hist.empty_m")))

        lines.append("")
        lines.append(tr("ui.hist.sec_recent"))
        if HistoryManager.history:
            hist_blocks = []
            for idx, item in enumerate(HistoryManager.history, 1):
                chosen = (
                    (item.get("raw") or item.get("display") or "")
                    if is_raw
                    else (item.get("display") or item.get("raw") or "")
                )
                header = f"[{idx}] {item['title']}" if item.get("title") else f"[{idx}]"
                hist_blocks.append(f"{header}\n{chosen}")
            lines.append("\n---\n".join(hist_blocks))
        else:
            lines.append(tr("ui.hist.no_history"))

        self.result_ctrl.ChangeValue("\n".join(lines))
        self.result_ctrl.SetInsertionPoint(0)

    def on_casio_setup_changed(self):
        self.SetTitle(tr("ui.hist.title"))
        self.result_ctrl.SetName(tr("ui.hist.ctrl_name"))
        self.back_btn.SetLabel(tr("ui.hist.btn_back"))
        self.clear_btn.SetLabel(tr("ui.hist.btn_clear"))
        self.close_btn.SetLabel(tr("ui.common.btn_close"))
        self._refresh_content()
        self.Layout()

    def on_casio_ac(self):
        self.on_clear_history(None)

    def on_clear_history(self, event):
        HistoryManager.clear_history()
        self._refresh_content()
        nvda_ui.message(tr("ui.hist.cleared"))

    def on_char_hook(self, event):
        if self.handle_casio_char_hook(event):
            return
        keycode = event.GetKeyCode()
        no_mod = not event.HasAnyModifiers()
        alt_only = event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        if (
            (keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and no_mod and self.FindFocus() == self.result_ctrl)
            or (keycode == wx.WXK_LEFT and alt_only)
        ):
            self.on_back(None)
            return
        if keycode == wx.WXK_ESCAPE and no_mod:
            self.EndModal(wx.ID_CANCEL)
            return
        event.Skip()

    def on_back(self, event):
        self._trigger_casio_jump(
            JumpTarget(
                kind="main_menu",
                key="MainMenuDialog",
                label=tr("ui.common.main_menu_label"),
                code="",
            )
        )

    def on_main_menu(self, event=None):
        self.on_back(event)


class SchoolDialog(BaseMathDialog):
    def __init__(self, parent, key):
        from ..engine.catalog import SCHOOL

        self.key = key
        _, title, self._school_fields = SCHOOL[key]
        super().__init__(parent, title, [])

    def _build_form_fields(self):
        for field in self._school_fields:
            label = field if isinstance(field, str) else field[0]
            lbl_ctrl = wx.StaticText(self, label=label)
            self.main_sizer.Add(lbl_ctrl, 0, wx.LEFT | wx.TOP, 6)
            if isinstance(field, str):
                ctrl = wx.TextCtrl(self, name=label, size=(420, -1))
            else:
                ctrl = wx.Choice(self, name=label, choices=list(field[1]))
                ctrl.SetSelection(0)
            self.main_sizer.Add(ctrl, 0, wx.EXPAND | wx.ALL, 5)
            self._static_labels.append(lbl_ctrl)
            self.inputs.append(ctrl)

    def on_casio_setup_changed(self):
        from ..engine.catalog import SCHOOL

        _, title, fields = SCHOOL[self.key]
        self.SetTitle(title)
        self._school_fields = fields
        for fld, lbl_ctrl, inp_ctrl in zip(fields, self._static_labels, self.inputs):
            label = fld if isinstance(fld, str) else fld[0]
            lbl_ctrl.SetLabel(label)
            inp_ctrl.SetName(label)
            if not isinstance(fld, str) and isinstance(inp_ctrl, wx.Choice):
                sel = max(0, inp_ctrl.GetSelection())
                inp_ctrl.Set(list(fld[1]))
                if sel < inp_ctrl.GetCount():
                    inp_ctrl.SetSelection(sel)
        self._refresh_base_labels()
        self.Layout()

    @adapted
    def on_calculate(self, event):
        from ..engine.catalog import get_school_choice_codes

        values = []
        for idx, c in enumerate(self.inputs):
            if isinstance(c, wx.Choice):
                codes = get_school_choice_codes(self.key, idx)
                sel = max(0, c.GetSelection())
                values.append(codes[sel] if codes and sel < len(codes) else c.GetStringSelection())
            else:
                values.append(value(self, c))
        try:
            MathEngine()._setup_sympy_environment()
            from ..engine.school import TASKS, format_rows

            rows = TASKS[self.key][3](*values)
            raw, speech = format_rows(rows)
        except Exception as error:
            message = (
                tr("ui.form.syntax_hint")
                if isinstance(error, SyntaxError)
                else str(error)
            )
            alert_message(self, message, tr("ui.form.err_calc_title"))
            return
        self.next_result = (raw, speech, rows, self.GetTitle(), ())
        self.EndModal(wx.ID_OK)


LEGACY_DIALOG_CLASSES = {
    "ExpressionDialog": ExpressionDialog,
    "ComplexNumberDialog": ComplexNumberDialog,
    "QuadraticEquationDialog": QuadraticEquationDialog,
    "CubicEquationDialog": CubicEquationDialog,
    "QuarticEquationDialog": QuarticEquationDialog,
    "SolveArbitraryDialog": SolveArbitraryDialog,
    "LinearSystem2Dialog": LinearSystem2Dialog,
    "LinearSystem3Dialog": LinearSystem3Dialog,
    "LinearSystem4Dialog": LinearSystem4Dialog,
    "InequalityDialog": InequalityDialog,
    "Vector3DDialog": Vector3DDialog,
    "PrimeFactorDialog": PrimeFactorDialog,
    "TrigonometryDialog": TrigonometryDialog,
    "TableModeDialog": TableModeDialog,
    "DerivativeDialog": DerivativeDialog,
    "IntegralDialog": IntegralDialog,
    "CombinatoricsDialog": CombinatoricsDialog,
    "RegressionDialog": RegressionDialog,
    "HistoryDialog": HistoryDialog,
}


def build_dialog_for_target(parent, target):
    if target.kind == "main_menu":
        return MainMenuDialog(parent)
    if target.kind == "latex":
        from .latex_dialog import LatexDialog

        return LatexDialog(
            parent,
            initial_source=target.params.get("initial_source", ""),
            auto_run=bool(target.params.get("auto_run", False)),
        )
    if target.kind == "school":
        return SchoolDialog(parent, target.key)
    if target.kind == "legacy":
        cls = LEGACY_DIALOG_CLASSES[target.key]
        if target.params:
            return cls(parent, **target.params)
        return cls(parent)
    raise ValueError(tr("ui.form.unknown_mode", kind=target.kind))


class MainMenuDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            title=tr("ui.menu.title"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.jump_target = None
        self._opening = False
        self._cmd_router = CasioCommandRouter()
        self.catalog_items = iter_menu_catalog()

        groups = self._build_groups()

        box = wx.BoxSizer(wx.VERTICAL)
        self.status_lbl = wx.StaticText(self, label=self._build_status_text())
        box.Add(self.status_lbl, 0, wx.ALL, 6)

        search_row = wx.BoxSizer(wx.HORIZONTAL)
        self.search_lbl = wx.StaticText(self, label=tr("ui.menu.search_lbl"))
        search_row.Add(self.search_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.search_ctrl = wx.TextCtrl(self, name=tr("ui.menu.search_name"))
        search_row.Add(self.search_ctrl, 1, wx.EXPAND)
        box.Add(search_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        group_row = wx.BoxSizer(wx.HORIZONTAL)
        self.group_lbl = wx.StaticText(self, label=tr("ui.menu.group_lbl"))
        group_row.Add(self.group_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.group = wx.Choice(self, name=tr("ui.menu.group_name"), choices=groups)
        self.group.SetSelection(0)
        group_row.Add(self.group, 1, wx.EXPAND)
        box.Add(group_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.list_lbl = wx.StaticText(self, label=tr("ui.menu.list_lbl"))
        box.Add(self.list_lbl, 0, wx.LEFT | wx.RIGHT, 6)
        self.function_list = wx.ListBox(self, name=tr("ui.menu.list_name"), size=(520, 240))
        box.Add(self.function_list, 1, wx.EXPAND | wx.ALL, 6)

        self.SetAffirmativeId(wx.ID_NONE)
        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        self.open_button = wx.Button(self, wx.ID_ANY, label=tr("ui.menu.btn_open"))
        self.open_button.Bind(wx.EVT_BUTTON, self.on_select)
        self.close_btn = wx.Button(self, wx.ID_CANCEL, label=tr("ui.common.btn_close_esc"))
        self.close_btn.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CANCEL))
        btn_row.Add(self.open_button, 0, wx.ALL, 5)
        btn_row.Add(self.close_btn, 0, wx.ALL, 5)
        box.Add(btn_row, 0, wx.ALIGN_CENTER | wx.BOTTOM, 4)

        self.search_ctrl.Bind(wx.EVT_TEXT, self.refresh)
        self.group.Bind(wx.EVT_CHOICE, self.refresh)
        self.function_list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_select)
        self.Bind(wx.EVT_CHAR_HOOK, self.menu_key)

        self.refresh(None)
        self.SetSizerAndFit(box)
        self.CentreOnScreen()
        self.function_list.SetFocus()

    def _build_groups(self):
        return [tr("ui.menu.all_groups")] + list(
            dict.fromkeys(item.category for item in self.catalog_items if item.category)
        )

    def _build_status_text(self):
        return tr("ui.menu.status", unit=get_angle_unit_label())

    def on_casio_setup_changed(self):
        sel_group_idx = max(0, self.group.GetSelection())
        sel_list_idx = self.function_list.GetSelection()
        self.catalog_items = iter_menu_catalog()
        self.SetTitle(tr("ui.menu.title"))
        self.status_lbl.SetLabel(self._build_status_text())
        self.search_lbl.SetLabel(tr("ui.menu.search_lbl"))
        self.search_ctrl.SetName(tr("ui.menu.search_name"))
        self.group_lbl.SetLabel(tr("ui.menu.group_lbl"))
        self.group.SetName(tr("ui.menu.group_name"))
        groups = self._build_groups()
        self.group.Set(groups)
        self.group.SetSelection(min(sel_group_idx, len(groups) - 1))
        self.list_lbl.SetLabel(tr("ui.menu.list_lbl"))
        self.function_list.SetName(tr("ui.menu.list_name"))
        self.open_button.SetLabel(tr("ui.menu.btn_open"))
        self.close_btn.SetLabel(tr("ui.common.btn_close_esc"))
        self.refresh(None)
        if sel_list_idx != wx.NOT_FOUND and 0 <= sel_list_idx < len(self.filtered):
            self.function_list.SetSelection(sel_list_idx)
        self.Layout()

    def refresh(self, event):
        sel_group_idx = self.group.GetSelection()
        selected_group = self.group.GetStringSelection()
        query = normalize_search_text(self.search_ctrl.GetValue().strip())
        raw_query = self.search_ctrl.GetValue().strip().lower()

        filtered = []
        for item in self.catalog_items:
            if not query and sel_group_idx > 0 and item.category != selected_group:
                continue
            if query:
                haystack = normalize_search_text(f"{item.code} {item.label} {item.category}")
                if query not in haystack and raw_query not in item.code.lower():
                    continue
            filtered.append(item)

        self.filtered = filtered
        self.function_list.Set([f"[{item.code}] {item.label}" for item in self.filtered])
        if self.filtered:
            self.function_list.SetSelection(0)

    def _activate_target(self, target):
        if self._opening:
            return
        self._opening = True
        wx.CallAfter(self._after_release, target)

    def _after_release(self, target):
        if not self or self.IsBeingDeleted() or not self.IsModal():
            return
        if wx.GetKeyState(wx.WXK_RETURN):
            wx.CallLater(25, self._after_release, target)
            return
        self.jump_target = target
        self.EndModal(ID_CASIO_JUMP)

    def on_select(self, event):
        index = self.function_list.GetSelection()
        if index == wx.NOT_FOUND or index >= len(self.filtered):
            nvda_ui.message(tr("ui.menu.no_match"))
            return
        self._activate_target(self.filtered[index])

    def menu_key(self, event):
        keycode = event.GetKeyCode()
        focused = self.FindFocus()
        no_mod = not event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        ctrl_only = event.ControlDown() and not event.AltDown() and not event.ShiftDown()
        alt_only = event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        shift_only = event.ShiftDown() and not event.AltDown() and not event.ControlDown()

        if ctrl_only and keycode == ord("F"):
            self._cmd_router.reset()
            self.search_ctrl.SetFocus()
            self.search_ctrl.SelectAll()
            return

        if self._cmd_router.active:
            dispatch_casio_router_key(
                self._cmd_router,
                event,
                on_jump=self._activate_target,
                allow_menu_shortcut=False,
                on_setup_changed=self.on_casio_setup_changed,
            )
            return

        if (alt_only and keycode == ord("G")) or (no_mod and keycode == wx.WXK_F4):
            toggle_angle_unit()
            self.status_lbl.SetLabel(self._build_status_text())
            self.Layout()
            return

        if shift_only and keycode == wx.WXK_F4:
            toggle_output_format()
            return

        if no_mod and keycode == wx.WXK_F1:
            nvda_ui.message(tr("ui.menu.f1_help"))
            return

        if no_mod and keycode == wx.WXK_F2:
            step = self._cmd_router.start_menu()
            cancel_speech()
            key_beep(660, 18)
            nvda_ui.message(step.message)
            return

        if no_mod and keycode == wx.WXK_F8:
            self._cmd_router.reset()
            self.search_ctrl.ChangeValue("")
            self.group.SetSelection(0)
            self.refresh(None)
            self.function_list.SetFocus()
            nvda_ui.message(tr("ui.menu.reset_filter"))
            return

        if focused == self.search_ctrl:
            if no_mod and keycode == wx.WXK_DOWN and self.filtered:
                self.function_list.SetFocus()
                return
            if no_mod and keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
                self.on_select(event)
                return
            if no_mod and keycode == wx.WXK_ESCAPE:
                if self.search_ctrl.GetValue():
                    self.search_ctrl.ChangeValue("")
                    self.function_list.SetFocus()
                else:
                    self.EndModal(wx.ID_CANCEL)
                return
            event.Skip()
            return

        if no_mod and focused != self.search_ctrl:
            ch = keycode_to_casio_char(keycode)
            if ch in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "A", "H"):
                self._cmd_router.start_menu()
                dispatch_casio_router_key(
                    self._cmd_router,
                    event,
                    on_jump=self._activate_target,
                    allow_menu_shortcut=False,
                    on_setup_changed=self.on_casio_setup_changed,
                )
                return

        if (
            no_mod
            and keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
            and focused in (self.function_list, self.open_button)
        ):
            self.on_select(event)
            return

        if no_mod and keycode == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
            return

        event.Skip()


def run_casio_session(parent_frame, initial_target=None):
    current_target = initial_target or JumpTarget(
        kind="main_menu",
        key="MainMenuDialog",
        label=tr("ui.common.main_menu_label"),
        code="",
    )

    while current_target is not None:
        form_dlg = None
        try:
            form_dlg = build_dialog_for_target(parent_frame, current_target)
        except Exception:
            log.exception("Casio FX: failed to construct dialog %r", current_target)
            alert_message(
                parent_frame,
                tr("ui.form.err_open_dialog", label=current_target.label),
                "Casio FX",
            )
            if current_target.kind == "main_menu":
                break
            current_target = JumpTarget(
                kind="main_menu",
                key="MainMenuDialog",
                label=tr("ui.common.main_menu_label"),
                code="",
            )
            continue

        try:
            while True:
                status = form_dlg.ShowModal()
                if status == ID_CASIO_JUMP and getattr(form_dlg, "jump_target", None) is not None:
                    current_target = form_dlg.jump_target
                    break

                if status == wx.ID_OK and getattr(form_dlg, "next_result", None) is not None:
                    res_tuple = form_dlg.next_result
                    form_dlg.next_result = None
                    res_dlg = CasioResultDialog(parent_frame, *res_tuple)
                    try:
                        res_status = res_dlg.ShowModal()
                        if (
                            res_status == ID_CASIO_JUMP
                            and getattr(res_dlg, "jump_target", None) is not None
                        ):
                            current_target = res_dlg.jump_target
                            break
                        if res_status == ID_RESULT_BACK:
                            reedit_fn = getattr(form_dlg, "get_reedit_focus_ctrl", None)
                            first_ctrl = reedit_fn() if callable(reedit_fn) else None
                            if first_ctrl is not None:
                                def _focus_reedit(ctrl=first_ctrl):
                                    if ctrl:
                                        ctrl.SetFocus()
                                        if isinstance(ctrl, wx.TextCtrl):
                                            ctrl.SelectAll()

                                wx.CallAfter(_focus_reedit)
                            continue
                        current_target = None
                        break
                    finally:
                        res_dlg.Destroy()

                current_target = None
                break
        finally:
            if form_dlg:
                form_dlg.Destroy()
