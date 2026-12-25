# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
import os
import config
from logHandler import log

SECTION_NAME = "casio_fx"
SECTION_SPEC = {
    "language": 'string(default="auto")',
    "outputFormat": 'string(default="linear")',
    "angleUnit": 'string(default="deg")',
    "decimalPlaces": "integer(default=8, min=2, max=15)",
    "keyBeep": "boolean(default=True)",
}
STATE_FILENAME = "casio_fx_state.json"


def _get_config_dir():
    try:
        import NVDAState
        if not NVDAState.shouldWriteToDisk():
            return None
        return NVDAState.WritePaths.configDir
    except Exception:
        import globalVars
        return getattr(globalVars.appArgs, "configPath", None)


def onInstall():
    try:
        from config import configSections
        configSections.registerSection(SECTION_NAME, dict(SECTION_SPEC))
    except ImportError:
        config.conf.spec[SECTION_NAME] = dict(SECTION_SPEC)
    except Exception:
        log.warning("casio_fx: Failed to register config section during install.", exc_info=True)


def onUninstall():
    try:
        from config import configSections
        configSections.unregisterSection(SECTION_NAME)
    except ImportError:
        pass
    except Exception:
        log.warning("casio_fx: Failed to unregister config section during uninstall.", exc_info=True)

    config_dir = _get_config_dir()
    if config_dir:
        state_path = os.path.join(config_dir, STATE_FILENAME)
        if os.path.isfile(state_path):
            try:
                os.remove(state_path)
            except OSError:
                log.warning("casio_fx: Failed to remove state file during uninstall.", exc_info=True)
