"""Packaged check: tools carry the action bar, and OK sits in the corner of dialogs."""

def check_buttons(app):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import numpy as np
    from PyQt6.QtCore import QPoint, QSettings, pyqtSignal
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QDialogButtonBox, QMainWindow, QPushButton

    from setiastro.saspro.abe import ABEDialog
    from setiastro.saspro.clahe import CLAHEDialogPro
    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.ghs_dialog_pro import GhsDialogPro
    from setiastro.saspro.shortcuts import _GHSPresetDialog
    from setiastro.saspro.wavescale_hdr import WaveScaleHDRDialogPro
    from setiastro.saspro.widgets import window_buttons
    from setiastro.saspro.widgets.action_bar import ActionBar

    class Main(QMainWindow):
        currentDocumentChanged = pyqtSignal(object)

    window_buttons.install()
    with TemporaryDirectory() as tmp:
        main = Main()
        main.settings = QSettings(str(Path(tmp) / "review.ini"), QSettings.Format.IniFormat)
        main.show()
        x = np.linspace(0, 1, 400, dtype=np.float32)
        img = np.repeat(np.stack([x, x, x], -1)[None], 300, axis=0)
        for tool_cls in (WaveScaleHDRDialogPro, GhsDialogPro, ABEDialog, CLAHEDialogPro):
            tool = tool_cls(main, ImageDocument(img))
            tool.show()
            QTest.qWait(300)
            bar = tool.findChild(ActionBar)
            primary = bar.primary
            corner = primary.mapTo(tool, QPoint(primary.width(), primary.height()))
            if bar.isAncestorOf(primary):
                assert tool.width() - corner.x() < 24 and tool.height() - corner.y() < 24, tool_cls.__name__
            else:                                   # stays open: Apply is beside the settings, above the bar
                assert primary.isVisible() and corner.y() <= bar.mapTo(tool, QPoint(0, 0)).y(), tool_cls.__name__
            assert not any(b.autoDefault() or b.isDefault() for b in tool.findChildren(QPushButton)
                           if b.window() is tool), tool_cls.__name__
            tool.close()
            tool.deleteLater()
        dialog = _GHSPresetDialog(main)
        dialog.show()
        QTest.qWait(200)
        box = dialog.findChild(QDialogButtonBox)
        buttons = sorted(box.buttons(), key=lambda b: b.x())
        assert box.buttonRole(buttons[-1]) == QDialogButtonBox.ButtonRole.AcceptRole
        assert buttons[-1].styleSheet() and not buttons[0].styleSheet()
        dialog.close()
        main.close()
    print("Buttons review check passed")
