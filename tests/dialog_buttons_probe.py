"""Open every SASpro dialog that has an OK / Cancel box and report the box.

Run as: python tests/dialog_buttons_probe.py [shot dir]. Prints one JSON line per dialog. Dialogs that need
real data to open are reported as "skipped".
"""
import ast
import importlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PyQt6.QtCore import QPoint, QSettings
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFileDialog, QMainWindow,
                             QMessageBox)

import setiastro.saspro as pkg

ROOT = Path(pkg.__path__[0])
SKIP_FILES = re.compile(r"wimi|wims|stacking|planetary|surface_mosaic|live_|star_alignment|exoplanet|blink|start_panel")
app = QApplication([])
for name in ("warning", "critical", "information", "question"):
    setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
QMessageBox.exec = QDialog.exec = lambda self: 0
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tempfile.mkdtemp())
try:
    from setiastro.saspro.widgets import dialog_buttons  # noqa: F401  (absent before the change)
except ImportError:
    pass
from setiastro.saspro.widgets import window_buttons  # noqa: E402

if "--no-filter" not in sys.argv:
    window_buttons.install()
shots = next((Path(a) for a in sys.argv[1:] if not a.startswith("--")), None)
main = QMainWindow()
main.resize(900, 600)
main.show()
from setiastro.saspro.doc_manager import ImageDocument  # noqa: E402

img = np.full((60, 80, 3), 0.3, np.float32)
doc = ImageDocument(img)
dm = SimpleNamespace(get_active_document=lambda: doc, all_documents=lambda: [doc], documents=lambda: [doc])
main.docman = main.doc_manager = dm
main.settings = QSettings()

for path in sorted(ROOT.rglob("*.py")):
    source = path.read_text(encoding="utf-8")
    if "QDialogButtonBox" not in source or SKIP_FILES.search(path.stem):
        continue
    names = [n.name for n in ast.walk(ast.parse(source)) if isinstance(n, ast.ClassDef)
             and "QDialogButtonBox(" in ast.unparse(n) and "Dialog" in n.name]
    if not names:
        continue
    module = importlib.import_module("setiastro.saspro." + ".".join(path.relative_to(ROOT).with_suffix("").parts))
    for name in names:
        cls, dlg, error = getattr(module, name, None), None, ""
        for args in ((main,), (main, {}), (main, doc), (dm, main), (None, main), (main, dm), (main, None, None), ()):
            try:
                dlg = cls(*args)
                break
            except Exception as e:
                error = f"{type(e).__name__}: {e}"[:120]
        if not isinstance(dlg, QDialog):
            print(json.dumps({"cls": name, "status": "skipped", "error": error}))
            continue
        dlg.setModal(False)
        dlg.show()
        QTest.qWait(60)
        boxes = []
        for box in dlg.findChildren(QDialogButtonBox):
            if box.window() is dlg and box.isVisible():
                buttons = sorted((b for b in box.buttons() if b.isVisible()),
                                 key=lambda b: b.mapTo(dlg, QPoint()).x())
                boxes.append([{"text": b.text(), "role": box.buttonRole(b).name, "default": b.isDefault(),
                               "accent": "font-weight: 600" in b.styleSheet(),
                               "right_gap": box.width() - b.geometry().right() - 1,
                               "clipped": b.width() < b.minimumSizeHint().width()} for b in buttons])
        print(json.dumps({"cls": name, "status": "ok", "size": [dlg.width(), dlg.height()], "boxes": boxes}), flush=True)
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
            dlg.grab().save(str(shots / f"{name}.png"))
        dlg.hide()
os._exit(0)
