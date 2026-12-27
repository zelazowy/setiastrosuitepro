"""Tests never read or write the user's own settings."""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":        # offscreen Qt has no fonts of its own there and draws wide boxes for letters
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts"))

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tempfile.mkdtemp())

# One application for the whole run, as in SASpro. Kept only by a fixture it was
# destroyed after that module's tests, with widgets still alive: a crash.
_APP = QApplication.instance() or QApplication([])


def pytest_unconfigure(config):
    """Delete the tests' windows while Qt still runs; at interpreter exit the order is arbitrary, and crashes."""
    from PyQt6 import sip
    for window in QApplication.topLevelWidgets():
        if not sip.isdeleted(window) and window.parent() is None:
            sip.delete(window)
    QApplication.sendPostedEvents(None, 0)
