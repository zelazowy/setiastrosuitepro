"""Dialogs with a hand-made OK / Cancel row: OK is in the corner, coloured, and Enter still accepts."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication, QDialog, QPushButton


def protect(m):
    return m._ProtectPreviewDialog(None, np.full((40, 60), .3, np.float32))


CASES = [("save_options", "ExportDialog", None), ("shortcuts", "_HaloBGonPresetDialog", None),
         ("shortcuts", "_StarSpikesPresetDialog", None), ("multiscale_decomp", "_MultiScaleDecompPresetDialog", None),
         ("abe", "_ProtectPreviewDialog", protect), ("gaia_database", "_WedgeDialog", lambda m: m._WedgeDialog("Star", 1.0, 2.0, 5.0, 5.0))]


@pytest.mark.parametrize("module,name,build", CASES, ids=[c[1] for c in CASES])
def test_enter_accepts(module, name, build):
    app = QApplication.instance() or QApplication([])
    mod = __import__("setiastro.saspro." + module, fromlist=[name])
    dlg, errors = None, []
    for attempt in ([build] if build else [lambda m, a=a: getattr(m, name)(*a) for a in
                    ((None,), (None, {}), (None, "tif", "32-bit floating point"), (), ("tif", None))]):
        try:
            dlg = attempt(mod)
            break
        except Exception as e:
            errors.append(repr(e))
    assert isinstance(dlg, QDialog), errors
    dlg.show()
    app.processEvents()
    default = [b for b in dlg.findChildren(QPushButton) if b.isDefault()]
    assert len(default) == 1 and "font-weight: 600" in default[0].styleSheet(), [b.text() for b in default]
    corner = default[0].mapTo(dlg, default[0].rect().bottomRight())
    assert dlg.width() - corner.x() < 24 and dlg.height() - corner.y() < 24
    if name != "ExportDialog":                     # its Export button checks the options first
        done = []
        dlg.finished.connect(done.append)
        for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            app.sendEvent(dlg, QKeyEvent(kind, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
        assert done == [1]
    dlg.hide()
