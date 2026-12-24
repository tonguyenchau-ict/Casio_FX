# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from inspect import signature
from pathlib import Path
import wx
import ui
from logHandler import log
from ..i18n import tr


def alert_message(parent, message, title="Casio FX"):
    try:
        from gui.message import MessageDialog

        params = signature(MessageDialog.alert).parameters
        kwargs = {}
        if "parent" in params:
            kwargs["parent"] = parent
        MessageDialog.alert(message, title, **kwargs)
        return
    except Exception:
        pass
    wx.MessageBox(message, title, wx.OK | wx.ICON_INFORMATION, parent=parent)


def confirm_message(parent, message, title="Casio FX"):
    try:
        from gui.message import MessageDialog, ReturnCode

        params = signature(MessageDialog.confirm).parameters
        kwargs = {}
        if "parent" in params:
            kwargs["parent"] = parent
        res = MessageDialog.confirm(message, title, **kwargs)
        yes_codes = {wx.YES, wx.ID_YES}
        for attr in ("YES", "OK"):
            code = getattr(ReturnCode, attr, None)
            if code is not None:
                yes_codes.add(code)
        return res in yes_codes
    except Exception:
        pass
    res = wx.MessageBox(message, title, wx.YES_NO | wx.ICON_WARNING, parent=parent)
    return res == wx.YES


def _is_secure_mode():
    try:
        from utils.security import isRunningOnSecureDesktop

        if isRunningOnSecureDesktop():
            return True
    except Exception:
        pass
    return False


def _can_write_files():
    if _is_secure_mode():
        return False
    try:
        import NVDAState

        return bool(NVDAState.shouldWriteToDisk())
    except Exception:
        return True


def save(parent, markup, launch=False):
    if not _can_write_files():
        ui.message(tr("html.err_save_secure"))
        return
    with wx.FileDialog(
        parent,
        tr("html.save_dialog_title"),
        defaultFile=tr("html.default_filename"),
        wildcard="HTML (*.html)|*.html",
        style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
    ) as dlg:
        if dlg.ShowModal() != wx.ID_OK:
            return
        path = Path(dlg.GetPath())
    try:
        path.write_text(markup, encoding="utf-8")
        ui.message(tr("html.saved_msg"))
        if launch and not wx.LaunchDefaultBrowser(path.resolve().as_uri()):
            raise OSError(tr("html.open_saved_manually"))
    except OSError as exc:
        alert_message(parent, str(exc), "Casio FX")


def interact_mathml(parent, mathml_markup):
    if not mathml_markup or not str(mathml_markup).strip():
        ui.message(tr("html.no_mathml"))
        return False
    try:
        import api
        import mathPres

        fn = getattr(mathPres, "interactWithMathMl", None)
        if fn is None:
            provider = getattr(mathPres, "interactionProvider", None)
            if provider is not None:
                fn = getattr(provider, "interactWithMathMl", None)
        if fn is None:
            ui.message(tr("html.mathcat_unavailable"))
            return False

        params = signature(fn).parameters
        kwargs = {}
        if "sourceObj" in params:
            try:
                kwargs["sourceObj"] = api.getFocusObject()
            except Exception:
                pass
        fn(str(mathml_markup), **kwargs)
        return True
    except Exception:
        log.debugWarning("Casio FX: MathCAT interaction failed", exc_info=True)
        ui.message(tr("html.mathcat_failed"))
        return False


def show_outline(parent, title, blocks, html=None, mathml=None):
    dlg = wx.Dialog(
        parent,
        title=title,
        size=(700, 550),
        style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
    )
    try:
        box = wx.BoxSizer(wx.VERTICAL)
        hint = tr("html.outline_hint")
        if mathml:
            hint += tr("html.outline_mathcat_hint")
        hint += tr("html.outline_esc_hint")
        box.Add(wx.StaticText(dlg, label=hint), 0, wx.ALL, 6)

        tree = wx.TreeCtrl(
            dlg,
            name=tr("html.outline_tree_name"),
            style=wx.TR_HAS_BUTTONS | wx.TR_LINES_AT_ROOT | wx.TR_SINGLE,
        )
        root = tree.AddRoot(title)

        def add_branch(parent_item, item):
            text, kids = item
            branch = tree.AppendItem(parent_item, text)
            for child in kids:
                add_branch(branch, child)
            return branch

        nodes = [add_branch(root, b) for b in blocks]
        tree.Expand(root)
        if nodes:
            tree.SelectItem(nodes[0])
            tree.Expand(nodes[0])
        box.Add(tree, 2, wx.EXPAND | wx.ALL, 4)

        if html:
            try:
                from wx.html import HtmlWindow

                view = HtmlWindow(dlg, name=tr("html.outline_html_name"))
                view.SetPage(html)
                box.Add(view, 1, wx.EXPAND | wx.ALL, 4)
            except Exception:
                log.debugWarning("Casio FX: wx.html unavailable; keeping native report", exc_info=True)
                box.Add(
                    wx.StaticText(dlg, label=tr("html.outline_html_fallback")),
                    0,
                    wx.ALL,
                    4,
                )

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        if mathml:
            mc_btn = wx.Button(dlg, label=tr("html.mathcat_btn"))
            mc_btn.Bind(wx.EVT_BUTTON, lambda e: interact_mathml(dlg, mathml))
            btn_row.Add(mc_btn, 0, wx.ALL, 4)
        close = wx.Button(dlg, wx.ID_CANCEL, label=tr("html.back_btn"))
        btn_row.Add(close, 0, wx.ALL, 4)
        box.Add(btn_row, 0, wx.ALIGN_RIGHT | wx.ALL, 4)

        def on_key(evt):
            code = evt.GetKeyCode()
            if mathml and evt.AltDown() and not evt.ControlDown() and code == ord("I"):
                interact_mathml(dlg, mathml)
                return
            if code == wx.WXK_ESCAPE:
                dlg.EndModal(wx.ID_CANCEL)
                return
            evt.Skip()

        dlg.Bind(wx.EVT_CHAR_HOOK, on_key)
        dlg.SetSizer(box)
        dlg.CentreOnScreen()
        wx.CallAfter(tree.SetFocus)
        dlg.ShowModal()
    finally:
        dlg.Destroy()


def open_view(parent, markup, title=None):
    if _is_secure_mode():
        ui.message(tr("html.err_open_secure"))
        return
    resolved_title = title if title is not None else tr("html.default_view_title")
    from ..engine.safe_document import sanitize_html

    try:
        content = sanitize_html(markup)
        fn = ui.browseableMessage
        opts = {"isHtml": True}
        params = signature(fn).parameters
        if "sanitizeHtmlFunc" in params:
            opts["sanitizeHtmlFunc"] = sanitize_html
        if "closeButton" in params:
            opts["closeButton"] = True
        if "copyButton" in params:
            opts["copyButton"] = True
        fn(content, title=resolved_title, **opts)
    except Exception:
        log.exception("Casio FX: NVDA HTML document failed")
        try:
            from ..engine.exam_read import page

            blocks, simple_html = page(markup)
            if blocks:
                show_outline(parent, resolved_title, blocks, html=simple_html)
                return
        except Exception:
            pass
        alert_message(
            parent,
            tr("html.err_open_failed"),
            "Casio FX",
        )
