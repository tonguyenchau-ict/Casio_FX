# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import re
import threading
from xml.etree import ElementTree as ET
import wx
import api
import ui as nvui
from logHandler import log
from ..engine.calculator import HistoryManager, MathEngine
from ..engine.casio_keys import JumpTarget
from ..engine.catalog import get_modes
from ..i18n import tr
from .casio_pad import CasioPadMixin, get_angle_unit_label, key_beep
from .form_io import recall_memory_into_focused
from .html_view import alert_message, interact_mathml, open_view, save, show_outline

_WORK = threading.Lock()
_MODE_CODES = ("eval", "simplify", "solve_real")


def html_document(report):
    from ..engine.latex_math import html_document as render

    return render(report)


def _wait_beep_worker(stop_event):
    if not stop_event.wait(0.75):
        key_beep(380, 20)
    while not stop_event.wait(0.85):
        key_beep(380, 20)


def _extract_numeric_from_latex(tex, sp):
    head = (tex or "").split(r"\quad", 1)[0].strip()
    if re.fullmatch(r"[+-]?\d+", head):
        return sp.Integer(int(head))
    if re.fullmatch(r"[+-]?\d+\.\d+", head):
        return sp.Float(head)
    m_single = re.fullmatch(r"x\s*\\in\s*\\left\\\{\s*(.+?)\s*\\right\\\}", head)
    if m_single:
        inner = m_single.group(1).strip()
        if "," not in inner and ";" not in inner:
            try:
                from ..engine import latex_math as lm

                val = lm.evaluate_tree(lm.Parser(inner).parse(), [], angle_unit="rad")
                if isinstance(val, sp.Expr) and val.is_number and val.is_finite is True:
                    return val
            except Exception:
                pass
    return None


class LatexDialog(wx.Dialog, CasioPadMixin):
    def __init__(self, parent, initial_source="", auto_run=False):
        super().__init__(
            parent,
            title=tr("latex_ui.win_title"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.init_casio_pad(mode_code="0", is_latex=True)
        self.original = None
        self.report = None
        self.serial = 0
        self.busy = False
        self._stop_beep = threading.Event()

        self.body = wx.BoxSizer(wx.VERTICAL)
        self.note = wx.StaticText(self, label=self._build_note_label())
        self.body.Add(self.note, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

        self.input_box = wx.StaticBoxSizer(wx.VERTICAL, self, label=tr("latex_ui.problem_box"))
        self.source_lbl, self.source = self._add_field(
            self.input_box,
            tr("latex_ui.source_label"),
            readonly=False,
            multiline=False,
        )
        self.mode_lbl = wx.StaticText(self, label=tr("latex_ui.mode_label"))
        self.input_box.Add(self.mode_lbl, 0, wx.LEFT | wx.TOP, 4)
        self.mode = wx.Choice(self, name=tr("latex_ui.mode_label"), choices=list(get_modes()))
        self.mode.SetSelection(0)
        self.input_box.Add(self.mode, 0, wx.EXPAND | wx.ALL, 4)
        self.body.Add(self.input_box, 0, wx.EXPAND | wx.ALL, 8)

        self.result_box = wx.StaticBoxSizer(wx.VERTICAL, self, label=tr("latex_ui.result_box"))
        self.linear_lbl, self.linear = self._add_field(
            self.result_box,
            tr("latex_ui.linear_label"),
            readonly=True,
            multiline=True,
        )
        self.body.Add(self.result_box, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        self.calc = wx.Button(self, label=tr("latex_ui.btn_calc"))
        self.calc.Bind(wx.EVT_BUTTON, self.run)

        self.switch = wx.Button(self, label=tr("latex_ui.btn_decimal"))
        self.switch.Disable()
        self.switch.Bind(wx.EVT_BUTTON, self.toggle_decimal)

        self.optn_btn = wx.Button(self, label=tr("latex_ui.btn_optn"))
        self.optn_btn.Bind(wx.EVT_BUTTON, lambda e: self.open_casio_optn_menu(force_result_menu=True))

        self.close_btn = wx.Button(self, wx.ID_CANCEL, label=tr("ui.common.btn_close_esc"))
        self.close_btn.Bind(wx.EVT_BUTTON, lambda e: self.Close())

        for btn in (self.calc, self.switch, self.optn_btn, self.close_btn):
            btn_row.Add(btn, 0, wx.ALL, 4)
        self.body.Add(btn_row, 0, wx.ALIGN_CENTER | wx.BOTTOM, 8)

        self.SetSizerAndFit(self.body)
        self.CentreOnScreen()
        self.display_state(False)
        self.Bind(wx.EVT_CHAR_HOOK, self.key)
        self.Bind(wx.EVT_CLOSE, self.close)
        self.source.Bind(wx.EVT_TEXT, self.edit)
        self.mode.Bind(wx.EVT_CHOICE, self.edit)

        if initial_source and str(initial_source).strip():
            init_txt = str(initial_source).strip()
            self.source.ChangeValue(init_txt)
            self.source.SetInsertionPointEnd()
            if "=" in init_txt and not init_txt.lstrip().startswith("<"):
                self.mode.SetSelection(2)
            if auto_run:
                wx.CallAfter(self.run, None)
        self.source.SetFocus()

    def _add_field(self, sizer, label, readonly, multiline=False):
        lbl_ctrl = wx.StaticText(self, label=label)
        sizer.Add(lbl_ctrl, 0, wx.LEFT | wx.TOP, 4)
        style = (wx.TE_READONLY if readonly else 0) | (wx.TE_MULTILINE if multiline else 0)
        ctrl = wx.TextCtrl(self, name=label, style=style, size=(520, 120 if multiline else -1))
        sizer.Add(ctrl, 1 if multiline else 0, wx.EXPAND | wx.ALL, 4)
        return lbl_ctrl, ctrl

    def _build_note_label(self):
        return tr("latex_ui.note", unit=get_angle_unit_label())

    def on_before_casio_jump(self):
        self.serial += 1
        self._stop_beep.set()
        return True

    def on_casio_setup_changed(self):
        self.SetTitle(tr("latex_ui.win_title"))
        self.note.SetLabel(self._build_note_label())
        self.input_box.GetStaticBox().SetLabel(tr("latex_ui.problem_box"))
        self.source_lbl.SetLabel(tr("latex_ui.source_label"))
        self.source.SetName(tr("latex_ui.source_label"))
        self.mode_lbl.SetLabel(tr("latex_ui.mode_label"))
        self.mode.SetName(tr("latex_ui.mode_label"))
        sel_idx = max(0, self.mode.GetSelection())
        self.mode.Set(list(get_modes()))
        if sel_idx < self.mode.GetCount():
            self.mode.SetSelection(sel_idx)
        self.result_box.GetStaticBox().SetLabel(tr("latex_ui.result_box"))
        self.linear_lbl.SetLabel(tr("latex_ui.linear_label"))
        self.linear.SetName(tr("latex_ui.linear_label"))
        self.calc.SetLabel(tr("latex_ui.btn_calc"))
        is_dec = bool(self.report and self.original and self.report is not self.original)
        self.switch.SetLabel(tr("latex_ui.btn_exact") if is_dec else tr("latex_ui.btn_decimal"))
        self.optn_btn.SetLabel(tr("latex_ui.btn_optn"))
        self.close_btn.SetLabel(tr("ui.common.btn_close_esc"))
        self.Layout()

    def on_casio_sd(self):
        if self.original and self.original.exact_value is not None:
            self.toggle_decimal(None)
        else:
            nvui.message(tr("latex_ui.no_sd_result"))

    def on_casio_ac(self):
        self.serial += 1
        self._stop_beep.set()
        self.busy = False
        self.calc.Enable()
        self.report = None
        self.source.ChangeValue("")
        self.linear.ChangeValue("")
        self.display_state(False)
        self.source.SetFocus()
        nvui.message(tr("latex_ui.cleared"))

    def get_casio_scalar(self):
        if not self.report:
            return None
        if self.original and self.original.exact_value is not None:
            from ..engine.result_view import get_decimal_places

            val = self.original.exact_value
            return val.evalf(get_decimal_places()) if self.report is not self.original else val
        try:
            sp = MathEngine()._setup_sympy_environment()
            return _extract_numeric_from_latex(self.report.latex, sp)
        except Exception:
            return None

    def get_casio_integer(self):
        val = self.get_casio_scalar()
        if val is None:
            return None
        try:
            sp = MathEngine()._setup_sympy_environment()
            if isinstance(val, sp.Integer):
                return int(val)
            simp = sp.simplify(val)
            if isinstance(simp, sp.Integer):
                return int(simp)
        except Exception:
            pass
        return None

    def get_casio_mathml(self):
        if self.report:
            return self.report.clipboard_mathml()
        raw = self.source.GetValue().strip()
        if not raw:
            return ""
        try:
            MathEngine()._setup_sympy_environment()
            from ..engine.exam_read import source_xml

            return source_xml(raw)
        except Exception:
            return ""

    def interact_current_math(self, e=None):
        ml = self.get_casio_mathml()
        if not ml:
            nvui.message(tr("latex_ui.no_mathcat_formula"))
            return
        interact_mathml(self, ml)

    def toggle_decimal(self, event):
        if not self.original or self.original.exact_value is None:
            return
        decimal = self.report is self.original
        self.report = self.original.approximate() if decimal else self.original
        self.switch.SetLabel(tr("latex_ui.btn_exact") if decimal else tr("latex_ui.btn_decimal"))
        self.linear.ChangeValue(self.report.spoken)
        self.Layout()
        self.replay_result()

    def display_state(self, on):
        if not on:
            self.original = None
        self.switch.SetLabel(tr("latex_ui.btn_decimal"))
        self.switch.Enable(bool(on and self.original and self.original.exact_value is not None))

    def edit(self, e):
        self.serial += 1
        self.report = None
        self.linear.ChangeValue("")
        self.display_state(False)
        e.Skip()

    def run(self, e):
        if self.busy or not _WORK.acquire(False):
            nvui.message(tr("latex_ui.busy_wait"))
            return
        raw_source = self.source.GetValue()
        if not raw_source.strip():
            _WORK.release()
            nvui.message(tr("latex_ui.enter_formula"))
            self.source.SetFocus()
            return

        self.busy = True
        self.calc.Disable()
        self.display_state(False)
        self.report = None
        self.linear.ChangeValue(tr("latex_ui.calculating"))
        self.serial += 1
        serial = self.serial
        sel_idx = max(0, min(len(_MODE_CODES) - 1, self.mode.GetSelection()))
        mode_code = _MODE_CODES[sel_idx]
        is_xml_input = raw_source.lstrip().startswith("<")

        self._stop_beep = threading.Event()
        stop_ev = self._stop_beep
        threading.Thread(target=_wait_beep_worker, args=(stop_ev,), daemon=True).start()

        def work():
            r = error = None
            try:
                MathEngine()._setup_sympy_environment()
                from ..engine.exam_calc import solve as calculate
                from ..engine.interchange import latex_input
                from ..engine.latex_math import InputError

                try:
                    r = calculate(latex_input(raw_source), mode_code)
                except InputError as ex:
                    err_pos = None if is_xml_input else ex.pos
                    err_msg = ex.raw_message if is_xml_input else str(ex)
                    error = (err_msg, err_pos)
                except ValueError as ex:
                    error = (str(ex), None)
            except Exception as exc:
                log.exception("Casio FX: LaTeX calculation or output failed")
                error = (
                    tr("latex_ui.internal_err", err_type=type(exc).__name__),
                    None,
                )
            finally:
                stop_ev.set()
                _WORK.release()
            wx.CallAfter(self.finish, serial, r, error)

        threading.Thread(target=work, daemon=True).start()

    def finish(self, serial, r, error):
        if not self or self.IsBeingDeleted():
            return
        self.busy = False
        self.calc.Enable()
        if serial != self.serial:
            return
        if error:
            text, pos = error
            self.linear.ChangeValue(text)
            self.source.SetFocus()
            if pos is not None:
                last_pos = self.source.GetLastPosition()
                safe_pos = max(0, min(pos, last_pos))
                self.source.SetSelection(safe_pos, min(safe_pos + 1, last_pos))
            nvui.message(text)
            return

        self.original = self.report = r
        self.linear.ChangeValue(r.spoken)
        self.linear.SetInsertionPoint(0)
        self.display_state(True)

        ans_scalar = r.exact_value
        if ans_scalar is None:
            try:
                sp = MathEngine()._setup_sympy_environment()
                ans_scalar = _extract_numeric_from_latex(r.latex, sp)
            except Exception:
                ans_scalar = None

        HistoryManager.add(r.latex, r.spoken, title=f"LaTeX ({r.mode})", ans_value=ans_scalar)
        self.linear.SetFocus()
        wx.CallAfter(self.replay_result, None)

    def replay_result(self, e=None):
        if self and self.report:
            nvui.message(tr("latex_ui.replay_prefix", spoken=self.report.spoken))

    replay = replay_result

    def copy_result_text(self, e=None):
        if self.report:
            nvui.message(
                tr("latex_ui.copied_result")
                if api.copyToClip(self.report.spoken)
                else tr("latex_ui.copy_failed")
            )

    def copy_full(self, e=None):
        if self.report:
            text = tr(
                "latex_ui.full_template",
                src=self.source.GetValue(),
                spoken=self.report.spoken,
                tex=self.report.latex,
            )
            nvui.message(
                tr("latex_ui.copied_full") if api.copyToClip(text) else tr("latex_ui.copy_failed")
            )

    def copy_mathml(self, e=None):
        if self.report:
            nvui.message(
                tr("latex_ui.copied_mathml")
                if api.copyToClip(self.report.clipboard_mathml())
                else tr("latex_ui.copy_failed")
            )

    copy_ml = copy_mathml

    def copy_code(self, e=None):
        if self.report:
            nvui.message(
                tr("latex_ui.copied_latex")
                if api.copyToClip(self.report.latex)
                else tr("latex_ui.copy_failed")
            )

    copy = copy_code

    def on_memory(self, e=None):
        if not self.report:
            nvui.message(tr("pad.sto_no_m_result"))
            return
        scalar_val = self.get_casio_scalar()
        raw_to_save = str(scalar_val) if scalar_val is not None else self.report.latex
        HistoryManager.set_memory(raw_to_save, self.report.spoken)
        nvui.message(tr("latex_ui.saved_m"))

    def on_main_menu(self, e=None):
        self._trigger_casio_jump(
            JumpTarget(
                kind="main_menu",
                key="MainMenuDialog",
                label=tr("ui.common.main_menu_label"),
                code="",
            )
        )

    def explore_source(self, e=None):
        self.math(False)

    def on_casio_outline(self):
        self.math(True)

    def math(self, answer):
        if answer and not self.report:
            nvui.message(tr("latex_ui.no_result"))
            return
        try:
            from ..engine.exam_read import outline, source_xml

            if answer:
                ml = self.report.clipboard_mathml()
                cond_lbl = tr("latex.label_condition")
                blocks = [outline(ET.fromstring(self.report.result_math))] + [
                    outline(ET.fromstring(m), cond_lbl) for _, m in self.report.conditions
                ]
            else:
                MathEngine()._setup_sympy_environment()
                raw = self.source.GetValue().strip()
                if not raw:
                    nvui.message(tr("latex_ui.no_source"))
                    return
                ml = source_xml(raw)
                blocks = [outline(ET.fromstring(ml))]
            show_outline(
                self,
                tr("latex_ui.explore_result") if answer else tr("latex_ui.explore_source"),
                blocks,
                mathml=ml,
            )
        except Exception as ex:
            log.debugWarning("Casio FX: exploration failed", exc_info=True)
            alert_message(self, str(ex), tr("latex_ui.err_explore_title"))

    def preview(self, e=None):
        if not self.report:
            nvui.message(tr("latex_ui.no_html_preview"))
            return
        open_view(self, html_document(self.report), title=tr("latex_ui.html_title"))

    def export(self, e=None):
        if not self.report:
            nvui.message(tr("latex_ui.no_html_save"))
            return
        save(self, html_document(self.report))

    def key(self, e):
        if self.handle_casio_char_hook(e):
            return
        k = e.GetKeyCode()
        ctrl_shift = e.ControlDown() and e.ShiftDown() and not e.AltDown()
        if ctrl_shift and k == ord("C"):
            if self.report:
                self.copy_mathml()
            else:
                nvui.message(tr("latex_ui.no_result"))
            return
        if ctrl_shift and k == ord("T"):
            if self.report:
                self.copy_result_text()
            else:
                nvui.message(tr("latex_ui.no_result"))
            return
        if e.ControlDown() and not e.AltDown() and not e.ShiftDown() and k in (
            wx.WXK_RETURN,
            wx.WXK_NUMPAD_ENTER,
        ):
            self.run(None)
            return
        if e.AltDown() and not e.ControlDown() and not e.ShiftDown():
            if k == ord("I"):
                self.interact_current_math()
                return
            if k == ord("M") and self.FindFocus() == self.source:
                recall_memory_into_focused(self)
                return
            if k in map(ord, "RCDTHS"):
                if not self.report and k != ord("D"):
                    nvui.message(tr("latex_ui.no_result"))
                    return
                {
                    "R": self.replay_result,
                    "C": self.copy_code,
                    "D": lambda: self.math(False),
                    "T": lambda: self.math(True),
                    "H": self.preview,
                    "S": self.export,
                }[chr(k)]()
                return
        if k == wx.WXK_ESCAPE:
            if self.busy:
                self.serial += 1
                self._stop_beep.set()
                self.busy = False
                self.calc.Enable()
                msg = tr("latex_ui.cancelled")
                self.linear.ChangeValue(msg)
                nvui.message(msg)
                return
            self.Close()
            return
        e.Skip()

    def close(self, e):
        self.serial += 1
        self._stop_beep.set()
        if self.IsModal():
            self.EndModal(wx.ID_CANCEL)
        else:
            self.Destroy()
