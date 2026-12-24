"""Tests never read or write the user's own settings."""
import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tempfile.mkdtemp())

# One application for the whole run, as in SASpro. Kept only by a fixture it was
# destroyed after that module's tests, with widgets still alive: a crash.
_APP = QApplication.instance() or QApplication([])
