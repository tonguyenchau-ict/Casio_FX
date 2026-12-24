# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import importlib
import os
import sys
import threading
import time
import types
import wx
import api
import config
import globalPluginHandler
import globalVars
import gui
import textInfos
import ui as nvda_ui
from gui import guiHelper
from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel
from logHandler import log
from scriptHandler import script
from .i18n import (
    SUPPORTED_LANGUAGES,
    cycle_language,
    detect_nvda_language,
    get_configured_language,
    get_language_display_name,
    register_language_listener,
    set_language,
    tr,
    unregister_language_listener,
)
from .lib import installer

SCRIPT_CATEGORY = "Casio Calculator"
_STARTUP_CHECK_DELAY_MS = 2500
_PREWARM_LOCK = threading.Lock()

CONF_SPEC = {
    "language": "string(default='auto')",
    "angleUnit": "string(default='deg')",
    "outputFormat": "string(default='linear')",
    "decimalPlaces": "integer(default=8, min=2, max=15)",
    "keyBeep": "boolean(default=True)",
}


def _register_config_spec():
    try:
        if "casio_fx" not in config.conf.spec:
            config.conf.spec["casio_fx"] = dict(CONF_SPEC)
        else:
            for k, v in CONF_SPEC.items():
                if k not in config.conf.spec["casio_fx"]:
                    config.conf.spec["casio_fx"][k] = v
    except Exception:
        pass


_register_config_spec()


def _is_secure_screen():
    if getattr(globalVars.appArgs, "secure", False):
        return True
    try:
        from utils.security import isRunningOnSecureDesktop

        if isRunningOnSecureDesktop():
            return True
    except Exception:
        pass
    return False


def _can_write_disk_safe():
    if _is_secure_screen():
        return False
    try:
        import NVDAState

        return bool(NVDAState.shouldWriteToDisk())
    except Exception:
        return True


def _install_stdlib_shims():
    missing_candidates = (
        "timeit",
        "pdb",
        "bdb",
        "doctest",
        "unittest",
        "cProfile",
        "profile",
        "pstats",
        "curses",
        "pydoc",
        "code",
        "cmd",
    )
    for mod_name in missing_candidates:
        if mod_name in sys.modules:
            continue
        try:
            importlib.import_module(mod_name)
            continue
        except ModuleNotFoundError:
            pass

        shim = types.ModuleType(mod_name)
        if mod_name == "timeit":
            shim.default_timer = time.perf_counter

            class _Timer:
                def __init__(self, stmt="pass", setup="pass", timer=time.perf_counter, globals=None):
                    self.timer = timer

                def timeit(self, number=1000000):
                    return 0.0

                def repeat(self, repeat=5, number=1000000):
                    return [0.0] * repeat

                def autorange(self, callback=None):
                    return (1, 0.0)

            shim.Timer = _Timer
            shim.timeit = lambda *a, **kw: 0.0
            shim.repeat = lambda *a, **kw: [0.0] * kw.get("repeat", 5)
        elif mod_name == "pdb":
            shim.set_trace = lambda *a, **kw: None
            shim.post_mortem = lambda *a, **kw: None
        elif mod_name == "doctest":
            shim.testmod = lambda *a, **kw: (0, 0)
            shim.SKIP = 1
            shim.NORMALIZE_WHITESPACE = 2
            shim.ELLIPSIS = 4
            shim.IGNORE_EXCEPTION_DETAIL = 8
        elif mod_name == "unittest":
            class _TestCase:
                pass

            class _SkipTest(Exception):
                pass

            shim.TestCase = _TestCase
            shim.SkipTest = _SkipTest
            shim.skip = lambda reason="": (lambda obj: obj)
            shim.skipIf = lambda cond, reason="": (lambda obj: obj)
            shim.skipUnless = lambda cond, reason="": (lambda obj: obj)
            shim.expectedFailure = lambda obj: obj

        sys.modules[mod_name] = shim


def _ensure_vendor_paths():
    _install_stdlib_shims()
    installer.ensure_lib_path()
    vendor_dir = os.path.join(os.path.dirname(__file__), "engine", "vendor")
    if os.path.isdir(vendor_dir) and vendor_dir not in sys.path:
        sys.path.insert(0, vendor_dir)

    sym_mod = sys.modules.get("sympy")
    if sym_mod is None or not hasattr(sym_mod, "Symbol"):
        for k in list(sys.modules):
            if k == "sympy" or k.startswith("sympy."):
                sys.modules.pop(k, None)


def _extract_selected_text():
    try:
        obj = api.getFocusObject()
        tree_interceptor = getattr(obj, "treeInterceptor", None)
        if (
            tree_interceptor is not None
            and getattr(tree_interceptor, "isReady", False)
            and not getattr(tree_interceptor, "passThrough", False)
        ):
            obj = tree_interceptor
        info = obj.makeTextInfo(textInfos.POSITION_SELECTION)
        if not info.isCollapsed:
            text = (info.text or "").strip()
            if text:
                return text
    except Exception:
        pass
    return ""


class CasioSettingsPanel(SettingsPanel):
    title = SCRIPT_CATEGORY

    def makeSettings(self, settingsSizer):
        _register_config_spec()
        sHelper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)

        detected_name = get_language_display_name(detect_nvda_language())
        self.lang_choices = [("auto", tr("settings.lang_auto", active=detected_name))] + list(
            SUPPORTED_LANGUAGES
        )
        self.lang_cb = sHelper.addLabeledControl(
            tr("settings.language_label"),
            wx.Choice,
            choices=[label for _, label in self.lang_choices],
        )
        cur_lang = get_configured_language()
        lang_idx = next(
            (idx for idx, (code, _) in enumerate(self.lang_choices) if code == cur_lang),
            0,
        )
        self.lang_cb.SetSelection(lang_idx)

        self.angle_choices = [
            ("deg", tr("settings.angle_deg")),
            ("rad", tr("settings.angle_rad")),
        ]
        self.angle_cb = sHelper.addLabeledControl(
            tr("settings.angle_label"),
            wx.Choice,
            choices=[label for _, label in self.angle_choices],
        )
        cur_angle = str(config.conf["casio_fx"]["angleUnit"]).lower()
        self.angle_cb.SetSelection(0 if cur_angle == "deg" else 1)

        self.fmt_choices = [
            ("linear", tr("settings.format_linear")),
            ("raw", tr("settings.format_raw")),
        ]
        self.fmt_cb = sHelper.addLabeledControl(
            tr("settings.format_label"),
            wx.Choice,
            choices=[label for _, label in self.fmt_choices],
        )
        cur_fmt = str(config.conf["casio_fx"]["outputFormat"]).lower()
        self.fmt_cb.SetSelection(0 if cur_fmt == "linear" else 1)

        try:
            cur_dec = int(config.conf["casio_fx"]["decimalPlaces"])
        except Exception:
            cur_dec = 8
        self.dec_spin = sHelper.addLabeledControl(
            tr("settings.decimal_label"),
            wx.SpinCtrl,
            min=2,
            max=15,
            initial=max(2, min(15, cur_dec)),
        )

        self.beep_chk = sHelper.addItem(
            wx.CheckBox(self, label=tr("settings.beep_label"))
        )
        self.beep_chk.SetValue(bool(config.conf["casio_fx"]["keyBeep"]))

        lib_status = (
            tr("settings.lib_status_ready")
            if installer.is_library_ready()
            else tr("settings.lib_status_missing")
        )
        sHelper.addItem(
            wx.StaticText(self, label=tr("settings.lib_status_line", status=lib_status))
        )

        reinstall_btn = sHelper.addItem(
            wx.Button(self, label=tr("settings.reinstall_btn"))
        )
        reinstall_btn.Bind(wx.EVT_BUTTON, self._on_reinstall_libs)

    def _on_reinstall_libs(self, evt):
        if installer.is_installing():
            nvda_ui.message(tr("installer.already_installing"))
            return
        self.onSave()
        top = self.GetTopLevelParent()
        if isinstance(top, wx.Dialog) and top.IsModal():
            top.EndModal(wx.ID_CANCEL)
        wx.CallAfter(installer.download_and_setup_sympy, True, True)

    def onSave(self):
        chosen_lang = self.lang_choices[self.lang_cb.GetSelection()][0]
        config.conf["casio_fx"]["angleUnit"] = self.angle_choices[self.angle_cb.GetSelection()][0]
        config.conf["casio_fx"]["outputFormat"] = self.fmt_choices[self.fmt_cb.GetSelection()][0]
        config.conf["casio_fx"]["decimalPlaces"] = int(self.dec_spin.GetValue())
        config.conf["casio_fx"]["keyBeep"] = bool(self.beep_chk.GetValue())
        set_language(chosen_lang, notify=True)


_LAYER_QUICK_ACTIONS = {
    "M": "open_menu",
    "L": "open_latex_selection",
    "S": "quick_solve_selection",
    "R": "speak_registers",
    "G": "toggle_angle",
    "I": "install_libraries",
}

_SCRIPT_DOC_KEYS = (
    ("script_openCasioMenu", "scripts.open_menu"),
    ("script_activateCasioLayer", "scripts.activate_layer"),
    ("script_openExpressionCalculator", "scripts.open_expr"),
    ("script_openLatexCalculator", "scripts.open_latex"),
    ("script_quickCalculateSelection", "scripts.quick_calc"),
    ("script_speakRegisters", "scripts.speak_registers"),
    ("script_toggleAngleUnit", "scripts.toggle_angle"),
    ("script_openHistory", "scripts.open_history"),
    ("script_installMathLibraries", "scripts.install_libs"),
)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    scriptCategory = SCRIPT_CATEGORY

    def __init__(self):
        super().__init__()
        self._terminated = False
        self._layer_active = False
        self._session_open = False
        self._prompting_install = False
        self._prewarm_started = False
        self._prewarm_ready = False
        self._prewarm_callbacks = []
        self._launch_pending = False
        self._startup_timer = None
        self._quick_lock = threading.Lock()
        self._tools_menu_item = None
        self._cmd_router = None

        if _is_secure_screen():
            return

        _register_config_spec()
        _ensure_vendor_paths()

        from .engine.casio_keys import CasioCommandRouter

        self._cmd_router = CasioCommandRouter()

        if CasioSettingsPanel not in NVDASettingsDialog.categoryClasses:
            NVDASettingsDialog.categoryClasses.append(CasioSettingsPanel)

        try:
            tools_menu = gui.mainFrame.sysTrayIcon.toolsMenu
            self._tools_menu_item = tools_menu.Append(
                wx.ID_ANY,
                tr("tools.menu_label"),
                tr("tools.menu_help"),
            )
            gui.mainFrame.sysTrayIcon.Bind(
                wx.EVT_MENU,
                self._on_tools_menu,
                self._tools_menu_item,
            )
        except Exception:
            log.debugWarning("Casio FX: failed to attach Tools menu item", exc_info=True)

        register_language_listener(self._on_language_changed)
        self._refresh_localized_metadata()
        wx.CallAfter(self._schedule_startup_check)

    def _refresh_localized_metadata(self):
        for attr_name, key in _SCRIPT_DOC_KEYS:
            fn = getattr(GlobalPlugin, attr_name, None)
            if fn is not None:
                try:
                    fn.__doc__ = tr(key)
                except Exception:
                    pass
        if self._tools_menu_item is not None and not self._terminated:
            try:
                self._tools_menu_item.SetItemLabel(tr("tools.menu_label"))
                self._tools_menu_item.SetHelp(tr("tools.menu_help"))
            except Exception:
                pass

    def _on_language_changed(self, _active_lang=None):
        if self._terminated:
            return
        try:
            wx.CallAfter(self._refresh_localized_metadata)
        except Exception:
            self._refresh_localized_metadata()

    def terminate(self):
        self._terminated = True
        unregister_language_listener(self._on_language_changed)
        if self._startup_timer is not None:
            try:
                if self._startup_timer.IsRunning():
                    self._startup_timer.Stop()
            except Exception:
                pass
            self._startup_timer = None
        self._exit_layer(silent=True)
        try:
            if CasioSettingsPanel in NVDASettingsDialog.categoryClasses:
                NVDASettingsDialog.categoryClasses.remove(CasioSettingsPanel)
        except Exception:
            pass
        if self._tools_menu_item is not None:
            try:
                gui.mainFrame.sysTrayIcon.toolsMenu.Remove(self._tools_menu_item)
            except Exception:
                pass
            self._tools_menu_item = None
        super().terminate()

    def _schedule_startup_check(self):
        if self._terminated or _is_secure_screen():
            return
        self._startup_timer = wx.CallLater(_STARTUP_CHECK_DELAY_MS, self._startup_check_and_prewarm)

    def _startup_check_and_prewarm(self):
        self._startup_timer = None
        if self._terminated or _is_secure_screen() or installer.is_installing():
            return
        _ensure_vendor_paths()
        if installer.is_library_ready():
            return
        if _can_write_disk_safe():
            self._show_install_prompt(is_startup=True)

    def _start_prewarm_async(self, on_complete=None):
        if self._terminated:
            if callable(on_complete):
                wx.CallAfter(on_complete, False)
            return

        if self._prewarm_ready:
            if callable(on_complete):
                wx.CallAfter(on_complete, True)
            return

        if callable(on_complete):
            self._prewarm_callbacks.append(on_complete)

        if self._prewarm_started:
            return

        self._prewarm_started = True
        try:
            threading.Thread(
                target=self._prewarm_worker,
                name="CasioFXSympyPrewarm",
                daemon=True,
            ).start()
        except Exception:
            log.exception("Casio FX: could not start library prewarm")
            wx.CallAfter(self._finish_prewarm, False)

    def _prewarm_worker(self):
        success = False
        try:
            with _PREWARM_LOCK:
                if self._terminated:
                    return
                if installer.is_installing():
                    raise RuntimeError("Another library installation is in progress.")

                _ensure_vendor_paths()
                if not installer.is_library_ready():
                    raise ImportError("Missing mpmath or sympy library.")

                import mpmath  # noqa: F401
                import sympy
                if not hasattr(sympy, "Symbol"):
                    raise ImportError("Invalid sympy installation.")

            success = True
        except Exception:
            log.exception("Casio FX: library prewarm failed")
        finally:
            wx.CallAfter(self._finish_prewarm, success)

    def _finish_prewarm(self, success):
        self._prewarm_started = False
        self._prewarm_ready = bool(success) and not self._terminated

        callbacks = self._prewarm_callbacks
        self._prewarm_callbacks = []

        if not success and not self._terminated:
            nvda_ui.message(tr("installer.prewarm_failed"))

        for callback in callbacks:
            try:
                callback(bool(success))
            except Exception:
                log.debugWarning(
                    "Casio FX: prewarm callback failed",
                    exc_info=True,
                )

    def _show_install_prompt(self, is_startup=False):
        if self._terminated or self._prompting_install or self._session_open or installer.is_installing():
            return
        if installer.is_library_ready():
            self._start_prewarm_async()
            return
        if not _can_write_disk_safe():
            if not is_startup:
                nvda_ui.message(tr("installer.cannot_write_secure"))
            return

        self._prompting_install = True
        try:
            from .ui.html_view import alert_message, confirm_message

            gui.mainFrame.prePopup()
            try:
                confirmed = confirm_message(
                    gui.mainFrame,
                    tr("installer.prompt_body"),
                    tr("installer.prompt_title"),
                )
            finally:
                gui.mainFrame.postPopup()

            if confirmed:
                started = installer.download_and_setup_sympy(force=True, auto_restart=True)
                if not started and not installer.is_installing():
                    alert_message(
                        gui.mainFrame,
                        tr("installer.cannot_write_file"),
                        "Casio FX",
                    )
        finally:
            self._prompting_install = False

    def _on_tools_menu(self, evt):
        self._launch_target(None)

    def _ensure_sympy_ready(self, on_ready=None):
        _ensure_vendor_paths()
        if installer.is_installing():
            nvda_ui.message(tr("installer.already_installing"))
            return False
        if installer.is_library_ready():
            if not self._prewarm_ready:
                nvda_ui.message(tr("installer.loading_wait"))
            self._start_prewarm_async(on_complete=on_ready)
            return True
        wx.CallAfter(self._show_install_prompt, False)
        return False

    def _launch_target(self, target=None):
        if _is_secure_screen():
            return
        if self._session_open or self._launch_pending:
            nvda_ui.message(tr("layer.window_busy"))
            return

        def _open_modal():
            self._launch_pending = False
            if self._terminated or _is_secure_screen():
                return
            if self._session_open:
                nvda_ui.message(tr("layer.window_already_open"))
                return

            self._session_open = True
            try:
                _ensure_vendor_paths()
                gui.mainFrame.prePopup()
                try:
                    from .ui.dialogs import run_casio_session

                    run_casio_session(gui.mainFrame, initial_target=target)
                finally:
                    gui.mainFrame.postPopup()
            except Exception:
                log.exception("Casio FX: session error")
                nvda_ui.message(tr("layer.session_error"))
            finally:
                self._session_open = False

        def _on_libraries_loaded(success):
            if not success:
                self._launch_pending = False
                return
            wx.CallAfter(_open_modal)

        self._launch_pending = True
        if not self._ensure_sympy_ready(on_ready=_on_libraries_loaded):
            self._launch_pending = False

    def _exit_layer(self, silent=False, hz=320, msg=""):
        was_active = self._layer_active
        self._layer_active = False
        if self._cmd_router is not None:
            self._cmd_router.reset()
        if was_active and not silent:
            from .ui.casio_pad import cancel_speech, key_beep

            cancel_speech()
            if hz:
                key_beep(hz, 20 if hz >= 300 else 35)
            if msg:
                nvda_ui.message(msg)

    def _gesture_to_layer_token(self, gesture):
        idents = getattr(gesture, "identifiers", ())
        if idents and not any(str(i).startswith(("kb:", "kb(")) for i in idents):
            return ("non_kb", "")
        mods = getattr(gesture, "modifiers", set())
        main_key = getattr(gesture, "mainKeyName", "") or ""
        norm_main = main_key.lower()

        if norm_main in (
            "control", "leftcontrol", "rightcontrol",
            "shift", "leftshift", "rightshift",
            "alt", "leftalt", "rightalt",
            "windows", "leftwindows", "rightwindows",
            "nvda",
        ):
            return ("modifier", "")

        if mods:
            return ("modified", "")

        if norm_main in ("leftarrow", "left"):
            return ("lang_prev", "")
        if norm_main in ("rightarrow", "right"):
            return ("lang_next", "")
        if norm_main == "f1":
            return ("f1", "")
        if norm_main == "escape":
            return ("escape", "")
        if norm_main in ("backspace", "back"):
            return ("backspace", "")
        if norm_main in ("-", "numpadsubtract", "subtract", "_"):
            return ("char", "-")
        if norm_main.startswith("numpad") and len(norm_main) == 7 and norm_main[-1].isdigit():
            return ("char", norm_main[-1])
        if len(norm_main) == 1 and (norm_main.isdigit() or norm_main.isalpha()):
            return ("char", norm_main.upper())
        return ("invalid", "")

    def getScript(self, gesture):
        if not self._layer_active:
            return super().getScript(gesture)

        base_script = super().getScript(gesture)
        if base_script is not None and getattr(base_script, "__func__", None) in (
            GlobalPlugin.script_activateCasioLayer,
            GlobalPlugin.script_openCasioMenu,
        ):
            return base_script

        kind, ch = self._gesture_to_layer_token(gesture)
        if kind in ("modifier", "non_kb"):
            return base_script

        def _layer_runner(g):
            self._handle_layer_input(kind, ch)

        return _layer_runner

    def _handle_layer_input(self, kind, ch):
        from .ui.casio_pad import cancel_speech, key_beep

        try:
            if self._cmd_router is None or not self._cmd_router.active:
                self._exit_layer(silent=True)
                return

            if kind in ("lang_prev", "lang_next") and not self._cmd_router.path:
                step_dir = -1 if kind == "lang_prev" else 1
                _, lang_label = cycle_language(step_dir)
                cancel_speech()
                key_beep(740, 18)
                nvda_ui.message(tr("layer.language_switched", language=lang_label))
                return

            if kind == "f1":
                hint = tr("layer.root_hint") if not self._cmd_router.path else ""
                msg = self._cmd_router.help_message(extra_root_hint=hint)
                cancel_speech()
                key_beep(580, 15)
                if msg:
                    nvda_ui.message(msg)
                return

            if kind == "escape":
                self._exit_layer(silent=False, hz=320, msg=tr("layer.exited"))
                return

            if kind == "backspace":
                step = self._cmd_router.backspace()
                if not self._cmd_router.active:
                    self._exit_layer(silent=False, hz=320, msg=tr("layer.exited"))
                else:
                    cancel_speech()
                    key_beep(440, 15)
                    if not self._cmd_router.path:
                        nvda_ui.message(tr("layer.activated"))
                    elif step.message:
                        nvda_ui.message(step.message)
                return

            if kind != "char" or not ch:
                self._exit_layer(silent=False, hz=240, msg=tr("layer.invalid_key"))
                return

            if not self._cmd_router.path and ch in _LAYER_QUICK_ACTIONS:
                action = _LAYER_QUICK_ACTIONS[ch]
                self._exit_layer(silent=True)
                cancel_speech()
                if action != "toggle_angle":
                    key_beep(840, 20)
                if action == "open_menu":
                    nvda_ui.message(tr("layer.open_main_menu"))
                    self._launch_target(None)
                elif action == "open_latex_selection":
                    self.script_openLatexCalculator(None)
                elif action == "quick_solve_selection":
                    self.script_quickCalculateSelection(None)
                elif action == "speak_registers":
                    self.script_speakRegisters(None)
                elif action == "toggle_angle":
                    self.script_toggleAngleUnit(None)
                elif action == "install_libraries":
                    self.script_installMathLibraries(None)
                return

            step = self._cmd_router.feed_key(ch)
            if step.status == "noop":
                return

            if step.status == "branch":
                cancel_speech()
                key_beep(620, 15)
                nvda_ui.message(step.message)
                return

            if step.status == "leaf" and step.target is not None:
                target = step.target
                self._exit_layer(silent=True)
                cancel_speech()
                key_beep(840, 20)
                nvda_ui.message(step.message)
                self._launch_target(target)
                return

            self._exit_layer(
                silent=False,
                hz=240,
                msg=tr("layer.invalid_key"),
            )
        except Exception:
            log.exception("Casio FX: error in command layer")
            self._exit_layer(silent=False, hz=240, msg=tr("layer.exited"))

    @script(
        description=tr("scripts.open_menu"),
        gesture="kb:NVDA+shift+c",
        category=SCRIPT_CATEGORY,
    )
    def script_openCasioMenu(self, gesture):
        self._exit_layer(silent=True)
        self._launch_target(None)

    @script(
        description=tr("scripts.activate_layer"),
        gesture="kb:NVDA+alt+c",
        category=SCRIPT_CATEGORY,
    )
    def script_activateCasioLayer(self, gesture):
        if _is_secure_screen():
            return
        if self._session_open:
            nvda_ui.message(tr("layer.window_already_open"))
            return
        if self._layer_active:
            self._exit_layer(silent=False, hz=320, msg=tr("layer.exited"))
            return
        from .ui.casio_pad import cancel_speech, key_beep

        self._layer_active = True
        self._cmd_router.start_menu()
        cancel_speech()
        key_beep(660, 18)
        nvda_ui.message(tr("layer.activated"))
        if not installer.is_installing() and installer.is_library_ready():
            self._start_prewarm_async()

    @script(
        description=tr("scripts.open_expr"),
        category=SCRIPT_CATEGORY,
    )
    def script_openExpressionCalculator(self, gesture):
        from .engine.casio_keys import MENU_TREE

        self._exit_layer(silent=True)
        self._launch_target(MENU_TREE["1"])

    @script(
        description=tr("scripts.open_latex"),
        category=SCRIPT_CATEGORY,
    )
    def script_openLatexCalculator(self, gesture):
        from .engine.casio_keys import JumpTarget

        self._exit_layer(silent=True)
        selected = _extract_selected_text()
        target = JumpTarget(
            kind="latex",
            key="LatexDialog",
            label=tr("layer.latex_target_label"),
            code="0",
            params={"initial_source": selected, "auto_run": False},
        )
        self._launch_target(target)

    @script(
        description=tr("scripts.quick_calc"),
        category=SCRIPT_CATEGORY,
    )
    def script_quickCalculateSelection(self, gesture):
        self._exit_layer(silent=True)
        if _is_secure_screen():
            return
        selected = _extract_selected_text()
        if not selected:
            nvda_ui.message(tr("layer.select_before_quick"))
            return
        if not self._quick_lock.acquire(False):
            nvda_ui.message(tr("layer.quick_busy"))
            return

        def _worker():
            try:
                with _PREWARM_LOCK:
                    _ensure_vendor_paths()
                    from .engine.calculator import HistoryManager, MathEngine

                    sp = MathEngine()._setup_sympy_environment()
                from .engine import latex_math as lm
                from .engine.exam_calc import solve as solve_latex
                from .engine.interchange import latex_input, marked
                from .ui.latex_dialog import _extract_numeric_from_latex

                use_latex = (
                    selected.lstrip().startswith("<")
                    or marked(selected)
                    or "=" in selected
                )
                if use_latex:
                    tex_src = latex_input(selected)
                    mode = (
                        lm.MODES[2]
                        if "=" in tex_src
                        and not tex_src.lstrip().startswith((r"\sum", r"\prod", r"\lim"))
                        else lm.MODES[0]
                    )
                    rep = solve_latex(tex_src, mode)
                    ans_val = (
                        rep.exact_value
                        if rep.exact_value is not None
                        else _extract_numeric_from_latex(rep.latex, sp)
                    )
                    HistoryManager.add(
                        rep.latex,
                        rep.spoken,
                        title=tr("layer.quick_history_title"),
                        ans_value=ans_val,
                    )
                    wx.CallAfter(
                        nvda_ui.message,
                        tr("layer.quick_result", result=rep.spoken),
                    )
                    return

                engine = MathEngine()
                raw_res, disp_res = engine.evaluate_expression(selected)
                if not HistoryManager.is_error_result(raw_res, disp_res):
                    ans_val = engine.rows[0][1] if engine.rows else None
                    HistoryManager.add(
                        raw_res,
                        disp_res,
                        title=tr("layer.quick_history_title"),
                        ans_value=ans_val,
                    )
                wx.CallAfter(
                    nvda_ui.message,
                    tr("layer.quick_result", result=disp_res) if raw_res else disp_res,
                )
            except Exception as exc:
                wx.CallAfter(nvda_ui.message, tr("layer.quick_error", error=exc))
            finally:
                self._quick_lock.release()

        def _on_libraries_loaded(success):
            if not success or self._terminated:
                self._quick_lock.release()
                return
            try:
                threading.Thread(target=_worker, daemon=True).start()
            except Exception as exc:
                self._quick_lock.release()
                log.exception("Casio FX: failed to start quick calculation worker")
                nvda_ui.message(tr("layer.quick_start_error", error=exc))

        if not self._ensure_sympy_ready(on_ready=_on_libraries_loaded):
            self._quick_lock.release()

    @script(
        description=tr("scripts.speak_registers"),
        category=SCRIPT_CATEGORY,
    )
    def script_speakRegisters(self, gesture):
        self._exit_layer(silent=True)
        if _is_secure_screen():
            return
        from .ui.casio_pad import speak_all_registers

        speak_all_registers()

    @script(
        description=tr("scripts.toggle_angle"),
        category=SCRIPT_CATEGORY,
    )
    def script_toggleAngleUnit(self, gesture):
        self._exit_layer(silent=True)
        if _is_secure_screen():
            return
        from .ui.casio_pad import toggle_angle_unit

        toggle_angle_unit()

    @script(
        description=tr("scripts.open_history"),
        category=SCRIPT_CATEGORY,
    )
    def script_openHistory(self, gesture):
        from .engine.casio_keys import MENU_TREE

        self._exit_layer(silent=True)
        self._launch_target(MENU_TREE["H"])

    @script(
        description=tr("scripts.install_libs"),
        category=SCRIPT_CATEGORY,
    )
    def script_installMathLibraries(self, gesture):
        self._exit_layer(silent=True)
        if _is_secure_screen():
            return
        if self._session_open:
            nvda_ui.message(tr("installer.close_before_install"))
            return
        installer.download_and_setup_sympy(force=True, auto_restart=True)
