"""Reproduce the upstream Space routing on actual Qt tool widgets."""
import numpy as np
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow
from setiastro.saspro.clahe import CLAHEDialogPro
from setiastro.saspro.convo import ConvoDeconvoDialog
from setiastro.saspro.doc_manager import ImageDocument

app = QApplication([])
main = QMainWindow()
doc = ImageDocument(np.linspace(.05, .6, 384 * 256, dtype=np.float32).reshape(256, 384))
for dialog in (CLAHEDialogPro(main, doc), ConvoDeconvoDialog(None, main, doc)):
    if isinstance(dialog, ConvoDeconvoDialog):
        dialog._original_image = doc.image
        dialog._preview_result = np.sqrt(doc.image)
        dialog._refresh_display()
    dialog.show()
    dialog.activateWindow()
    dialog.view.setFocus()
    for _ in range(150):
        QTest.qWait(20)
        if (dialog._pm_before is not None if isinstance(dialog, CLAHEDialogPro)
                else dialog._cmp.has_before):
            break
    held = lambda: dialog._hold_before if isinstance(dialog, CLAHEDialogPro) else dialog._cmp._hold
    # Deliver through Qt's normal propagation.
    QTest.keyPress(dialog.view, Qt.Key.Key_Space)
    before = held()
    app.sendEvent(dialog.view, QEvent(QEvent.Type.FocusOut))
    stuck = held()
    QTest.keyRelease(dialog.view, Qt.Key.Key_Space)
    QTest.keyPress(dialog.view, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
    modified = held()
    QTest.keyRelease(dialog.view, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
    print(type(dialog).__name__, 'plain=', before, 'stuck on focus loss=', stuck,
          'modified Space captured=', modified, flush=True)
    dialog.close()
    app.processEvents()
