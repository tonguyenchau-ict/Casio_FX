# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import wx
import config
import ui as nvda_ui
from logHandler import log
from ..engine.calculator import HistoryManager, MathEngine
from ..engine.casio_keys import (
    CasioCommandRouter,
    JumpTarget,
    OPTN_SNIPPETS,
    STO_REGISTERS,
    get_code_for_key,
)
from ..engine.formatter import VietnameseFormatter
from ..i18n import cycle_language, get_language_display_name, tr
from .form_io import clear_dialog_inputs, insert_snippet
from .html_view import interact_mathml, show_outline

ID_CASIO_JUMP = wx.ID_HIGHEST + 580

_MODIFIER_KEYS = frozenset({
    wx.WXK_SHIFT,
    wx.WXK_ALT,
    wx.WXK_CONTROL,
    getattr(wx, "WXK_WINDOWS_LEFT", -1),
    getattr(wx, "WXK_WINDOWS_RIGHT", -1),
    getattr(wx, "WXK_RAW_CONTROL", -1),
})

_MINUS_KEYS = frozenset({
    ord("-"),
    ord("_"),
    getattr(wx, "WXK_SUBTRACT", -1),
    getattr(wx, "WXK_NUMPAD_SUBTRACT", -1),
})

_LINEAR_SNIPPET_SPECS = (
    ("1", "optn.lin.sqrt", "sqrt()"),
    ("2", "optn.lin.cbrt", "root(, 3)"),
    ("3", "optn.lin.frac", "()/"),
    ("4", "optn.lin.pow", "^"),
    ("5", "optn.lin.abs", "Abs()"),
    ("6", "optn.lin.log10", "log(, 10)"),
    ("7", "optn.lin.pi", "pi"),
    ("8", "optn.lin.ans", "Ans"),
)


def get_linear_snippets():
    return tuple((code, tr(label_key), snip) for code, label_key, snip in _LINEAR_SNIPPET_SPECS)


def cancel_speech():
    try:
        import speech

        speech.cancelSpeech()
    except Exception:
        pass


def key_beep(hz=620, length=15):
    try:
        if not config.conf["casio_fx"]["keyBeep"]:
            return
        import tones

        tones.beep(hz, length)
    except Exception:
        pass


def keycode_to_casio_char(keycode):
    if ord("0") <= keycode <= ord("9"):
        return chr(keycode)
    if wx.WXK_NUMPAD0 <= keycode <= wx.WXK_NUMPAD9:
        return str(keycode - wx.WXK_NUMPAD0)
    if ord("A") <= keycode <= ord("Z"):
        return chr(keycode)
    if ord("a") <= keycode <= ord("z"):
        return chr(keycode).upper()
    if keycode in _MINUS_KEYS:
        return "-"
    return ""


def get_angle_unit_code():
    try:
        unit = str(config.conf["casio_fx"]["angleUnit"]).lower()
    except Exception:
        unit = "deg"
    return "deg" if unit == "deg" else "rad"


def get_angle_unit_label():
    return tr("pad.angle_deg") if get_angle_unit_code() == "deg" else tr("pad.angle_rad")


def get_output_format_label():
    try:
        fmt = str(config.conf["casio_fx"]["outputFormat"]).lower()
    except Exception:
        fmt = "linear"
    return tr("pad.format_raw") if fmt == "raw" else tr("pad.format_linear")


def toggle_angle_unit():
    try:
        cur = str(config.conf["casio_fx"]["angleUnit"]).lower()
        nxt = "rad" if cur == "deg" else "deg"
        config.conf["casio_fx"]["angleUnit"] = nxt
    except Exception:
        nxt = "rad"
    label = tr("pad.angle_deg") if nxt == "deg" else tr("pad.angle_rad")
    key_beep(700, 18)
    nvda_ui.message(tr("pad.angle_switched", unit=label))
    return nxt


def toggle_output_format():
    try:
        cur = str(config.conf["casio_fx"]["outputFormat"]).lower()
        nxt = "raw" if cur == "linear" else "linear"
        config.conf["casio_fx"]["outputFormat"] = nxt
    except Exception:
        nxt = "linear"
    label = tr("pad.format_linear") if nxt == "linear" else tr("pad.format_raw")
    key_beep(700, 18)
    nvda_ui.message(tr("pad.format_switched", fmt=label))
    return nxt


def copy_text_to_clipboard(text, success_msg=None):
    if not text or not str(text).strip():
        nvda_ui.message(tr("pad.clip_empty"))
        return False
    msg = success_msg if success_msg is not None else tr("pad.clip_copied")
    payload = str(text)
    try:
        import api

        if api.copyToClip(payload):
            nvda_ui.message(msg)
            return True
    except Exception:
        pass
    if wx.TheClipboard.Open():
        try:
            wx.TheClipboard.SetData(wx.TextDataObject(payload))
            wx.TheClipboard.Flush()
        finally:
            wx.TheClipboard.Close()
        nvda_ui.message(msg)
        return True
    nvda_ui.message(tr("pad.clip_error"))
    return False


def format_register_spoken(reg_name):
    HistoryManager.ensure_loaded()
    raw = HistoryManager.registers.get(reg_name, "0") or "0"
    if raw == "0":
        return "0"
    try:
        sp = MathEngine()._setup_sympy_environment()
        val = HistoryManager.get_symbol_value(reg_name, sp)
        return VietnameseFormatter().format_expression(val)
    except Exception:
        return raw


def speak_all_registers():
    HistoryManager.ensure_loaded()
    ans_spoken = HistoryManager.ans_display or "0"
    parts = [tr("pad.reg_item", name="Ans", value=ans_spoken)]
    for reg in STO_REGISTERS:
        parts.append(tr("pad.reg_item", name=reg, value=format_register_spoken(reg)))
    if HistoryManager.memory_display:
        parts.append(tr("pad.reg_item", name="M", value=HistoryManager.memory_display))
    nvda_ui.message("; ".join(parts))


def dispatch_casio_router_key(
    router,
    event,
    on_jump,
    on_sto=None,
    on_clear_pending=None,
    allow_menu_shortcut=True,
    root_help_hint="",
    on_setup_changed=None,
):
    keycode = event.GetKeyCode()
    if keycode in _MODIFIER_KEYS:
        return True

    no_mod = not event.AltDown() and not event.ControlDown() and not event.ShiftDown()

    if not no_mod:
        router.reset()
        if on_clear_pending is not None:
            on_clear_pending()
        cancel_speech()
        key_beep(240, 35)
        nvda_ui.message(tr("layer.invalid_key"))
        return True

    if (
        router.mode == "menu"
        and not router.path
        and keycode in (wx.WXK_LEFT, wx.WXK_RIGHT)
    ):
        step_dir = -1 if keycode == wx.WXK_LEFT else 1
        _, lang_label = cycle_language(step_dir)
        cancel_speech()
        key_beep(740, 18)
        nvda_ui.message(tr("layer.language_switched", language=lang_label))
        if callable(on_setup_changed):
            on_setup_changed()
        return True

    if keycode == wx.WXK_F1:
        msg = router.help_message(extra_root_hint=root_help_hint)
        cancel_speech()
        key_beep(580, 15)
        if msg:
            nvda_ui.message(msg)
        return True

    if keycode == wx.WXK_ESCAPE:
        router.cancel()
        if on_clear_pending is not None:
            on_clear_pending()
        cancel_speech()
        key_beep(320, 20)
        nvda_ui.message(tr("layer.exited"))
        return True

    if keycode == wx.WXK_BACK:
        step = router.backspace()
        if not router.active and on_clear_pending is not None:
            on_clear_pending()
        cancel_speech()
        key_beep(440 if router.active else 320, 15)
        if not router.active:
            nvda_ui.message(tr("layer.exited"))
        elif not router.path:
            nvda_ui.message(tr("layer.activated"))
        elif step.message:
            nvda_ui.message(step.message)
        return True

    ch = keycode_to_casio_char(keycode)

    if (
        allow_menu_shortcut
        and router.mode == "menu"
        and not router.path
        and (keycode == wx.WXK_F2 or ch == "M")
    ):
        router.reset()
        if on_clear_pending is not None:
            on_clear_pending()
        cancel_speech()
        key_beep(840, 20)
        nvda_ui.message(tr("layer.open_main_menu"))
        on_jump(
            JumpTarget(
                kind="main_menu",
                key="MainMenuDialog",
                label=tr("ui.common.main_menu_label"),
                code="",
            )
        )
        return True

    if not ch:
        router.reset()
        if on_clear_pending is not None:
            on_clear_pending()
        cancel_speech()
        key_beep(240, 35)
        nvda_ui.message(tr("layer.invalid_key"))
        return True

    if router.mode == "sto" and ch == "M" and on_sto is not None:
        router.reset()
        cancel_speech()
        on_sto("M")
        return True

    step = router.feed_key(ch)
    if step.status == "noop":
        return True

    cancel_speech()

    if step.status == "branch":
        key_beep(620, 15)
        nvda_ui.message(step.message)
        return True

    if step.status == "leaf" and step.target is not None:
        key_beep(840, 20)
        nvda_ui.message(step.message)
        on_jump(step.target)
        return True

    if step.status == "sto_commit":
        if on_sto is not None:
            on_sto(step.register)
        return True

    if on_clear_pending is not None:
        on_clear_pending()
    key_beep(240, 35)
    nvda_ui.message(step.message or tr("layer.invalid_key"))
    return True


class CasioPadMixin:
    def init_casio_pad(self, mode_code="", is_latex=False):
        ident_key = getattr(self, "key", type(self).__name__)
        self.jump_target = None
        self._cmd_router = CasioCommandRouter()
        self._sto_pending_value = None
        self._pad_mode_code = mode_code or get_code_for_key(ident_key)
        self._pad_is_latex = bool(is_latex)

    def on_before_casio_jump(self):
        return True

    def on_casio_sd(self):
        nvda_ui.message(tr("pad.no_sd_result"))

    def on_casio_ac(self):
        clear_dialog_inputs(self)

    def on_casio_setup_changed(self):
        pass

    def _switch_language_from_optn(self, return_ctrl=None):
        _, lang_label = cycle_language(1)
        key_beep(740, 18)
        nvda_ui.message(tr("layer.language_switched", language=lang_label))
        self.on_casio_setup_changed()
        if return_ctrl is not None and hasattr(return_ctrl, "SetFocus"):
            return_ctrl.SetFocus()

    def has_casio_result(self):
        return getattr(self, "answer", None) is not None or getattr(self, "report", None) is not None

    def get_active_row_index(self):
        idx = getattr(self, "read_row", None)
        if isinstance(idx, int) and idx >= 0:
            return idx
        return None

    def get_casio_scalar(self):
        ans = getattr(self, "answer", None)
        if ans is not None:
            return ans.primary_scalar(row_index=self.get_active_row_index())
        return None

    def get_casio_integer(self):
        ans = getattr(self, "answer", None)
        if ans is not None:
            return ans.primary_integer(row_index=self.get_active_row_index())
        return None

    def get_casio_meta_speech(self):
        ans = getattr(self, "answer", None)
        if ans is not None:
            return ans.meta_speech()
        return ""

    def get_casio_mathml(self):
        ans = getattr(self, "answer", None)
        if ans is not None:
            try:
                return ans.mathml()
            except Exception:
                return ""
        return ""

    def on_casio_outline(self):
        mathml = self.get_casio_mathml()
        if not mathml:
            nvda_ui.message(tr("pad.no_outline_formula"))
            return
        try:
            from xml.etree import ElementTree as ET
            from ..engine.exam_read import outline

            blocks = [outline(ET.fromstring(mathml))]
            show_outline(self, tr("pad.outline_title", title=self.GetTitle()), blocks, mathml=mathml)
        except Exception:
            nvda_ui.message(tr("pad.outline_error"))

    def _trigger_casio_jump(self, target):
        if not self.on_before_casio_jump():
            return
        self.jump_target = target
        if self.IsModal():
            self.EndModal(ID_CASIO_JUMP)
        else:
            self.Close()

    def speak_casio_help(self):
        code_part = tr("pad.help_code", code=self._pad_mode_code) if self._pad_mode_code else ""
        angle_part = tr("pad.help_angle", unit=get_angle_unit_label())
        guide = tr("pad.help_keys")
        if self.has_casio_result():
            guide += tr("pad.help_result_keys")
        nvda_ui.message(f"{self.GetTitle()}. {code_part}{angle_part}{guide}")

    def speak_casio_meta(self):
        speech_text = self.get_casio_meta_speech()
        if speech_text:
            nvda_ui.message(speech_text)
        else:
            nvda_ui.message(tr("pad.no_meta"))

    def speak_registers_summary(self):
        speak_all_registers()

    def run_casio_fact(self):
        int_val = self.get_casio_integer()
        if int_val is None:
            focused = self.FindFocus()
            if isinstance(focused, wx.TextCtrl) and focused.GetValue().strip():
                raw_txt = focused.GetValue().strip()
                _, disp = MathEngine().prime_factorization(raw_txt)
                nvda_ui.message(disp)
                return
            nvda_ui.message(tr("pad.fact_int_only"))
            return
        _, disp = MathEngine().prime_factorization(str(int_val))
        nvda_ui.message(disp)

    def start_casio_sto(self):
        scalar_val = self.get_casio_scalar()
        can_mem = self.has_casio_result() and hasattr(self, "on_memory")
        if scalar_val is None and not can_mem:
            nvda_ui.message(tr("pad.sto_no_result"))
            return
        self._sto_pending_value = scalar_val
        self._cmd_router.start_sto()
        cancel_speech()
        key_beep(680, 18)
        if scalar_val is not None and can_mem:
            nvda_ui.message(tr("pad.sto_prompt_all"))
        elif scalar_val is not None:
            nvda_ui.message(tr("pad.sto_prompt_abcd"))
        else:
            nvda_ui.message(tr("pad.sto_prompt_m"))

    def _commit_sto_register(self, reg_name):
        val = self._sto_pending_value
        self._sto_pending_value = None
        if reg_name == "M":
            if hasattr(self, "on_memory"):
                key_beep(840, 20)
                self.on_memory(None)
            elif val is not None:
                spoken = VietnameseFormatter().format_expression(val)
                HistoryManager.set_memory(str(val), spoken)
                key_beep(840, 20)
                nvda_ui.message(tr("pad.sto_saved_m_val", val=spoken))
            else:
                nvda_ui.message(tr("pad.sto_no_m_result"))
            return
        if val is not None:
            spoken_val = HistoryManager.store_register(reg_name, val)
            key_beep(840, 20)
            nvda_ui.message(tr("pad.sto_saved_reg", val=spoken_val, reg=reg_name))
        else:
            nvda_ui.message(tr("pad.sto_numeric_only"))

    def _clear_sto_pending(self):
        self._sto_pending_value = None

    def open_casio_sto_dialog(self):
        if getattr(self, "_optn_open", False):
            return
        if not self or (hasattr(self, "IsBeingDeleted") and self.IsBeingDeleted()):
            return
        self._optn_open = True
        chosen_cb = None
        try:
            HistoryManager.ensure_loaded()
            scalar_val = None
            try:
                scalar_val = self.get_casio_scalar()
            except Exception:
                log.debugWarning("Casio FX: get_casio_scalar failed in STO dialog", exc_info=True)

            sto_items = []
            if scalar_val is not None:
                for reg in STO_REGISTERS:
                    cur_spoken = format_register_spoken(reg)
                    sto_items.append((
                        tr("pad.sto_item_reg", reg=reg, val=cur_spoken),
                        lambda r=reg, v=scalar_val: self._store_direct_register(r, v),
                    ))
            if self.has_casio_result() and hasattr(self, "on_memory"):
                mem_spoken = HistoryManager.memory_display or tr("pad.sto_empty")
                sto_items.append((
                    tr("pad.sto_item_m", val=mem_spoken),
                    lambda: (key_beep(840, 20), self.on_memory(None)),
                ))
            if not sto_items:
                nvda_ui.message(tr("pad.sto_no_result"))
                return

            key_beep(680, 15)
            dlg = _OptnMenuDialog(self, tr("pad.sto_dialog_title"), sto_items)
            try:
                if dlg.ShowModal() == wx.ID_OK:
                    chosen_cb = dlg.selected_callback
            finally:
                dlg.Destroy()
        except Exception:
            log.exception("Casio FX: failed to open STO dialog")
            nvda_ui.message(tr("pad.sto_dialog_err"))
        finally:
            self._optn_open = False

        if callable(chosen_cb):
            wx.CallAfter(chosen_cb)

    def _store_direct_register(self, reg_name, val):
        spoken_val = HistoryManager.store_register(reg_name, val)
        key_beep(840, 20)
        nvda_ui.message(tr("pad.sto_saved_reg", val=spoken_val, reg=reg_name))

    def _collect_optn_items(self, editable_ctrl, force_result_menu):
        items = []

        def add_item(label, callback):
            items.append((label, callback))

        cur_lang_name = get_language_display_name()
        if editable_ctrl is not None and not force_result_menu:
            if self._pad_is_latex:
                snippet_list = [(k, lbl, tex_s) for k, lbl, _, tex_s in OPTN_SNIPPETS]
            else:
                snippet_list = list(get_linear_snippets())
            for key_num, label, snip in snippet_list:
                add_item(
                    tr("pad.optn_insert_snip", num=key_num, label=label),
                    lambda s=snip, ctrl=editable_ctrl: (insert_snippet(ctrl, s), ctrl.SetFocus()),
                )
            for reg in STO_REGISTERS:
                cur_spoken = format_register_spoken(reg)
                add_item(
                    tr("pad.optn_insert_reg", reg=reg, val=cur_spoken),
                    lambda r=reg, ctrl=editable_ctrl: (insert_snippet(ctrl, r), ctrl.SetFocus()),
                )
            add_item(tr("pad.optn_speak_regs"), self.speak_registers_summary)
            add_item(
                tr("pad.optn_switch_lang", language=cur_lang_name),
                lambda ctrl=editable_ctrl: self._switch_language_from_optn(ctrl),
            )
            return tr("pad.optn_input_title"), items

        has_res = self.has_casio_result()
        mathml = ""
        meta_speech = ""
        scalar_val = None
        if has_res:
            try:
                mathml = self.get_casio_mathml() or ""
            except Exception:
                log.debugWarning("Casio FX: get_casio_mathml failed in OPTN", exc_info=True)
            try:
                meta_speech = self.get_casio_meta_speech() or ""
            except Exception:
                log.debugWarning("Casio FX: get_casio_meta_speech failed in OPTN", exc_info=True)
            try:
                scalar_val = self.get_casio_scalar()
            except Exception:
                log.debugWarning("Casio FX: get_casio_scalar failed in OPTN", exc_info=True)

        raw_items = []
        if has_res and hasattr(self, "preview"):
            raw_items.append((tr("pad.optn_html"), self.preview))
        if mathml:
            raw_items.append((tr("pad.optn_mathcat"), lambda m=mathml: interact_mathml(self, m)))
        if has_res:
            raw_items.append((tr("pad.optn_outline"), self.on_casio_outline))
        if hasattr(self, "explore_source"):
            raw_items.append((tr("pad.optn_explore_src"), self.explore_source))
        if has_res and meta_speech:
            raw_items.append((tr("pad.optn_speak_meta"), self.speak_casio_meta))
        if has_res and hasattr(self, "replay_result"):
            raw_items.append((tr("pad.optn_replay"), self.replay_result))

        if has_res:
            if hasattr(self, "copy_result_text"):
                raw_items.append((tr("pad.optn_copy_text"), self.copy_result_text))
            if hasattr(self, "copy_code"):
                raw_items.append((tr("pad.optn_copy_latex"), self.copy_code))
            if hasattr(self, "copy_mathml"):
                raw_items.append((tr("pad.optn_copy_mathml"), self.copy_mathml))
            elif mathml:
                raw_items.append((
                    tr("pad.optn_copy_mathml"),
                    lambda m=mathml: copy_text_to_clipboard(m, tr("pad.optn_copied_mathml")),
                ))
            if hasattr(self, "copy_full"):
                raw_items.append((tr("pad.optn_copy_full"), self.copy_full))
            if hasattr(self, "export"):
                raw_items.append((tr("pad.optn_save_html"), self.export))

        if has_res and (scalar_val is not None or hasattr(self, "on_memory")):
            raw_items.append((tr("pad.optn_sto"), self.open_casio_sto_dialog))
        raw_items.append((tr("pad.optn_speak_regs"), self.speak_registers_summary))
        raw_items.append((
            tr("pad.optn_switch_lang", language=cur_lang_name),
            self._switch_language_from_optn,
        ))
        if hasattr(self, "on_main_menu"):
            raw_items.append((tr("pad.optn_main_menu"), lambda: self.on_main_menu(None)))

        for idx, (lbl, cb) in enumerate(raw_items, 1):
            add_item(f"{idx}. {lbl}", cb)
        return tr("pad.optn_title"), items

    def _show_optn_dialog(self, editable_ctrl, force_result_menu):
        if getattr(self, "_optn_open", False):
            return
        if not self or (hasattr(self, "IsBeingDeleted") and self.IsBeingDeleted()):
            return
        self._optn_open = True
        chosen_cb = None
        try:
            HistoryManager.ensure_loaded()
            title, items = self._collect_optn_items(editable_ctrl, force_result_menu)
            if not items:
                nvda_ui.message(tr("pad.optn_none"))
                return
            key_beep(660, 15)
            dlg = _OptnMenuDialog(self, title, items)
            try:
                if dlg.ShowModal() == wx.ID_OK:
                    chosen_cb = dlg.selected_callback
            finally:
                dlg.Destroy()
        except Exception:
            log.exception("Casio FX: failed to open OPTN menu")
            nvda_ui.message(tr("pad.optn_err"))
        finally:
            self._optn_open = False

        if callable(chosen_cb):
            wx.CallAfter(chosen_cb)

    def open_casio_optn_menu(self, force_result_menu=False):
        focused = self.FindFocus()
        editable_ctrl = focused if isinstance(focused, wx.TextCtrl) and focused.IsEditable() else None
        wx.CallAfter(self._show_optn_dialog, editable_ctrl, bool(force_result_menu))

    def handle_casio_char_hook(self, event):
        if not hasattr(self, "_cmd_router"):
            self.init_casio_pad()

        if self._cmd_router.active:
            return dispatch_casio_router_key(
                self._cmd_router,
                event,
                on_jump=self._trigger_casio_jump,
                on_sto=self._commit_sto_register,
                on_clear_pending=self._clear_sto_pending,
                allow_menu_shortcut=True,
                root_help_hint=tr("pad.root_menu_hint"),
                on_setup_changed=self.on_casio_setup_changed,
            )

        keycode = event.GetKeyCode()
        alt_only = event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        no_mod = not event.AltDown() and not event.ControlDown() and not event.ShiftDown()
        shift_only = event.ShiftDown() and not event.AltDown() and not event.ControlDown()

        if alt_only:
            if keycode == ord("G"):
                toggle_angle_unit()
                self.on_casio_setup_changed()
                return True
            if keycode == ord("B"):
                self.speak_casio_meta()
                return True
            if keycode == ord("I"):
                mathml = self.get_casio_mathml()
                if mathml:
                    interact_mathml(self, mathml)
                    return True
            if keycode == ord("T") and self.has_casio_result():
                self.on_casio_outline()
                return True
            return False

        if shift_only and keycode == wx.WXK_F4:
            toggle_output_format()
            self.on_casio_setup_changed()
            return True

        if not no_mod:
            return False

        if keycode == wx.WXK_F1:
            self.speak_casio_help()
            return True

        if keycode == wx.WXK_F2:
            if not self.on_before_casio_jump():
                return True
            step = self._cmd_router.start_menu()
            cancel_speech()
            key_beep(660, 18)
            nvda_ui.message(step.message)
            return True

        if keycode == wx.WXK_F3:
            self.open_casio_optn_menu()
            return True

        if keycode == wx.WXK_F4:
            toggle_angle_unit()
            self.on_casio_setup_changed()
            return True

        if keycode == wx.WXK_F5:
            self.on_casio_sd()
            return True

        if keycode == wx.WXK_F6:
            self.run_casio_fact()
            return True

        if keycode == wx.WXK_F7:
            self.start_casio_sto()
            return True

        if keycode == wx.WXK_F8:
            self.on_casio_ac()
            return True

        return False


class _OptnMenuDialog(wx.Dialog):
    def __init__(self, parent, title, items):
        super().__init__(
            parent,
            title=title,
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self._items = list(items)
        self.selected_callback = None

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(
            wx.StaticText(self, label=tr("pad.optn_dlg_prompt")),
            0,
            wx.ALL,
            8,
        )
        self.listbox = wx.ListBox(
            self,
            name=tr("pad.optn_dlg_list_name"),
            choices=[label for label, _ in self._items],
            size=(460, 260),
        )
        if self._items:
            self.listbox.SetSelection(0)
        sizer.Add(self.listbox, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        ok_btn = wx.Button(self, wx.ID_OK, label=tr("pad.optn_dlg_ok"))
        ok_btn.SetDefault()
        ok_btn.Bind(wx.EVT_BUTTON, self._on_confirm)

        cancel_btn = wx.Button(self, wx.ID_CANCEL, label=tr("ui.common.btn_close_esc"))
        cancel_btn.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CANCEL))

        btn_row.Add(ok_btn, 0, wx.ALL, 4)
        btn_row.Add(cancel_btn, 0, wx.ALL, 4)
        sizer.Add(btn_row, 0, wx.ALIGN_CENTER | wx.ALL, 6)

        self.listbox.Bind(wx.EVT_LISTBOX_DCLICK, self._on_confirm)
        self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)

        self.SetSizerAndFit(sizer)
        self.CentreOnScreen()
        wx.CallAfter(self.listbox.SetFocus)

    def _on_confirm(self, event=None):
        idx = self.listbox.GetSelection()
        if idx != wx.NOT_FOUND and 0 <= idx < len(self._items):
            self.selected_callback = self._items[idx][1]
            self.EndModal(wx.ID_OK)

    def _on_char_hook(self, event):
        keycode = event.GetKeyCode()
        no_mod = not event.HasAnyModifiers()
        if no_mod and keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_SPACE):
            if self.FindFocus() == self.listbox:
                self._on_confirm()
                return
        if no_mod and keycode == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
            return
        event.Skip()
