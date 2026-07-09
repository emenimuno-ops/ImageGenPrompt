"""Path helpers that work both in dev and inside a PyInstaller one-file exe.

- resource_path(): read-only bundled data (presets.json, models.json, theme.qss).
  Under PyInstaller these are unpacked to sys._MEIPASS.
- app_dir(): the writable directory that lives *next to the exe* (or the project
  root in dev). Models and user config are stored here so they persist.
"""

import os
import sys


def resource_path(*parts: str) -> str:
    """Absolute path to a bundled read-only resource."""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def app_dir() -> str:
    """Writable base directory next to the executable (or project root in dev)."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return base


def models_dir() -> str:
    d = os.path.join(app_dir(), "models")
    os.makedirs(d, exist_ok=True)
    return d


def user_config_path(name: str) -> str:
    """Path to a writable user config file next to the exe (e.g. custom_models.json)."""
    return os.path.join(app_dir(), name)
