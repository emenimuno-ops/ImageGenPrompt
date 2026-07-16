"""ImageGenPrompt — entry point."""

import os
import sys


class _NullStream:
    """A no-op text stream.

    In a PyInstaller ``--windowed`` (no-console) build, ``sys.stdout`` and
    ``sys.stderr`` are ``None``. Libraries that write to them — notably tqdm,
    which powers Hugging Face download and model-loading progress bars — then
    crash with ``AttributeError: 'NoneType' object has no attribute 'write'``.
    Replacing the missing streams keeps every such library working.
    """

    def write(self, *args, **kwargs):
        return 0

    def flush(self, *args, **kwargs):
        pass

    def isatty(self):
        return False


# Must run before importing anything that may write to std streams.
if sys.stdout is None:
    sys.stdout = _NullStream()
if sys.stderr is None:
    sys.stderr = _NullStream()

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtGui import QFont, QIcon  # noqa: E402

# Ensure the project root is importable both in dev and when frozen.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.paths import resource_path  # noqa: E402
from ui.mainwindow import MainWindow  # noqa: E402
from i18n import set_locale  # noqa: E402


def load_stylesheet() -> str:
    qss_path = resource_path("ui", "theme.qss")
    try:
        with open(qss_path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def app_icon() -> QIcon:
    for name in ("icon.ico", "icon_256.png", "icon.png"):
        path = resource_path("assets", name)
        if os.path.exists(path):
            return QIcon(path)
    return QIcon()


def _set_windows_app_id():
    """Make Windows show our icon (not python's) in the taskbar."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ImageGenPrompt.App")
    except Exception:
        pass


def main():
    # locale can later be driven by settings; default English
    set_locale(os.environ.get("QWENVL_LOCALE", "en"))

    _set_windows_app_id()

    app = QApplication(sys.argv)
    app.setApplicationName("ImageGenPrompt")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(load_stylesheet())
    app.setWindowIcon(app_icon())

    win = MainWindow()
    win.setWindowIcon(app_icon())
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
