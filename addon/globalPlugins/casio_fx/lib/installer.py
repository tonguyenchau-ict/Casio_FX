import hashlib
import importlib
import importlib.util
import json
import os
import shutil
import sys
import threading
import urllib.error
import urllib.request
import zipfile
import wx
import config
import ui as nvda_ui
from logHandler import log
from ..i18n import tr

_PACKAGES = ("mpmath", "sympy")
_INSTALL_LOCK = threading.Lock()
_NETWORK_TIMEOUT = 25
_CHUNK_SIZE = 65536
_USER_AGENT = "NVDA-CasioFX-Addon/2027.1"


def get_lib_dir():
    return os.path.dirname(os.path.abspath(__file__))


def ensure_lib_path():
    lib_dir = get_lib_dir()
    if os.path.isdir(lib_dir) and lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    return lib_dir


def is_installing():
    return _INSTALL_LOCK.locked()


def is_library_ready():
    lib_dir = ensure_lib_path()
    importlib.invalidate_caches()
    for pkg in _PACKAGES:
        pkg_init = os.path.join(lib_dir, pkg, "__init__.py")
        if os.path.isfile(pkg_init):
            continue
        if importlib.util.find_spec(pkg) is None:
            return False
    return True


def _can_write_to_disk():
    try:
        import globalVars

        if getattr(globalVars.appArgs, "secure", False):
            return False
    except Exception:
        pass
    try:
        from utils.security import isRunningOnSecureDesktop

        if isRunningOnSecureDesktop():
            return False
    except Exception:
        pass
    try:
        import NVDAState

        return bool(NVDAState.shouldWriteToDisk())
    except Exception:
        return True


def _should_beep():
    try:
        return bool(config.conf["casio_fx"]["keyBeep"])
    except Exception:
        return True


def _safe_beep(hz, length):
    if not _should_beep():
        return
    try:
        import tones

        tones.beep(hz, length)
    except Exception:
        pass


def _progress_beep_worker(stop_event):
    while not stop_event.wait(0.9):
        _safe_beep(440, 20)


def _fetch_wheel_metadata(package_name):
    url = f"https://pypi.org/pypi/{package_name}/json"
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=_NETWORK_TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    urls = data.get("urls") or []
    best = None
    for item in urls:
        if item.get("packagetype") != "bdist_wheel" or item.get("yanked", False):
            continue
        filename = item.get("filename", "")
        if filename.endswith("py3-none-any.whl"):
            best = item
            break
        if best is None and filename.endswith("none-any.whl"):
            best = item

    if best is None:
        raise RuntimeError(tr("installer.wheel_not_found", package=package_name))

    dl_url = best.get("url", "")
    sha256_hex = (best.get("digests") or {}).get("sha256", "").lower()
    filename = best.get("filename") or f"{package_name}.whl"
    if not dl_url or not sha256_hex:
        raise RuntimeError(tr("installer.missing_metadata", package=package_name))
    return dl_url, sha256_hex, filename


def _download_wheel(url, expected_sha256, dest_file):
    hasher = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=_NETWORK_TIMEOUT) as resp, open(dest_file, "wb") as out_f:
        while True:
            chunk = resp.read(_CHUNK_SIZE)
            if not chunk:
                break
            out_f.write(chunk)
            hasher.update(chunk)

    actual_sha256 = hasher.hexdigest().lower()
    if actual_sha256 != expected_sha256:
        raise RuntimeError(tr("installer.sha256_mismatch"))


def _remove_old_package_dirs(lib_dir, package_name):
    prefix_dist = f"{package_name}-"
    for entry in os.listdir(lib_dir):
        full_path = os.path.join(lib_dir, entry)
        if not os.path.isdir(full_path):
            continue
        low = entry.lower()
        if low == package_name.lower() or (
            low.startswith(prefix_dist.lower()) and low.endswith(".dist-info")
        ):
            shutil.rmtree(full_path, ignore_errors=True)


def _extract_wheel_safely(wheel_path, lib_dir):
    abs_lib = os.path.abspath(lib_dir)
    with zipfile.ZipFile(wheel_path, "r") as zf:
        for member in zf.infolist():
            target_path = os.path.abspath(os.path.join(abs_lib, member.filename))
            if os.path.commonpath([abs_lib, target_path]) != abs_lib:
                raise RuntimeError(tr("installer.unsafe_extract_path", filename=member.filename))
        zf.extractall(abs_lib)


def _format_install_error(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return tr("installer.http_error", code=exc.code)
    if isinstance(exc, urllib.error.URLError):
        return tr("installer.network_error")
    if isinstance(exc, TimeoutError):
        return tr("installer.timeout_error")
    if isinstance(exc, OSError):
        return tr("installer.disk_io_error", error=exc)
    return str(exc) or type(exc).__name__


def _restart_nvda():
    try:
        import core

        core.restart()
    except Exception:
        log.exception("Casio FX: failed to restart NVDA after installing libraries")
        nvda_ui.message(tr("installer.restart_failed"))


def _finish_on_main_thread(success, error_msg, auto_restart, on_complete):
    if success:
        _safe_beep(760, 35)
        _safe_beep(1020, 60)
        if auto_restart:
            nvda_ui.message(tr("installer.success_restarting"))
        else:
            nvda_ui.message(tr("installer.success"))
        if callable(on_complete):
            try:
                on_complete(True, "")
            except Exception:
                log.debugWarning("Casio FX: on_complete callback error", exc_info=True)
        if auto_restart:
            wx.CallLater(2800, _restart_nvda)
        return

    _safe_beep(240, 90)
    spoken_err = tr("installer.failed", error=error_msg)
    nvda_ui.message(spoken_err)
    if callable(on_complete):
        try:
            on_complete(False, error_msg)
        except Exception:
            log.debugWarning("Casio FX: on_complete callback error", exc_info=True)


def download_and_setup_sympy(force=False, auto_restart=True, on_complete=None):
    if not _can_write_to_disk():
        wx.CallAfter(
            nvda_ui.message,
            tr("installer.cannot_write_secure"),
        )
        return False

    if not force and is_library_ready():
        wx.CallAfter(nvda_ui.message, tr("installer.already_ready"))
        return True

    if not _INSTALL_LOCK.acquire(False):
        wx.CallAfter(
            nvda_ui.message,
            tr("installer.already_installing"),
        )
        return False

    wx.CallAfter(
        nvda_ui.message,
        tr("installer.starting"),
    )

    def _worker():
        lib_dir = get_lib_dir()
        staging_dir = os.path.join(lib_dir, "_staging_wheels")
        stop_event = threading.Event()
        beep_thread = threading.Thread(
            target=_progress_beep_worker,
            args=(stop_event,),
            name="CasioFXInstallBeep",
            daemon=True,
        )
        success = False
        error_msg = ""

        beep_thread.start()
        try:
            os.makedirs(lib_dir, exist_ok=True)
            shutil.rmtree(staging_dir, ignore_errors=True)
            os.makedirs(staging_dir, exist_ok=True)

            downloaded_wheels = []
            for pkg in _PACKAGES:
                dl_url, sha256_hex, wheel_name = _fetch_wheel_metadata(pkg)
                wheel_path = os.path.join(staging_dir, wheel_name)
                _download_wheel(dl_url, sha256_hex, wheel_path)
                downloaded_wheels.append((pkg, wheel_path))

            for pkg, wheel_path in downloaded_wheels:
                _remove_old_package_dirs(lib_dir, pkg)
                _extract_wheel_safely(wheel_path, lib_dir)

            ensure_lib_path()
            importlib.invalidate_caches()
            success = True
        except Exception as exc:
            log.exception("Casio FX: failed to download/install mpmath and sympy")
            error_msg = _format_install_error(exc)
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)
            stop_event.set()
            beep_thread.join(timeout=1.5)
            _INSTALL_LOCK.release()

        wx.CallAfter(_finish_on_main_thread, success, error_msg, auto_restart, on_complete)

    threading.Thread(target=_worker, name="CasioFXLibraryInstaller", daemon=True).start()
    return True

