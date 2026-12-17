"""Packaged check: the zoom bar sits directly under the preview."""

def check_zoom_bar(app):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import numpy as np
    from PyQt6.QtCore import QPoint, QSettings, pyqtSignal
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QMainWindow

    from setiastro.saspro.abe import ABEDialog
    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.ghs_dialog_pro import GhsDialogPro
    from setiastro.saspro.wavescale_hdr import WaveScaleHDRDialogPro
    from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar, preview_area

    class Main(QMainWindow):
        currentDocumentChanged = pyqtSignal(object)

    with TemporaryDirectory() as tmp:
        main = Main()
        main.settings = QSettings(str(Path(tmp) / "review.ini"), QSettings.Format.IniFormat)
        main.show()
        x = np.linspace(0, 1, 400, dtype=np.float32)
        img = np.repeat(np.stack([x, x, x], -1)[None], 300, axis=0)
        for tool_cls in (WaveScaleHDRDialogPro, GhsDialogPro, ABEDialog):
            tool = tool_cls(main, ImageDocument(img))
            tool.resize(1100, 750)
            tool.show()
            QTest.qWait(300)
            bars = [b for b in tool.findChildren(PreviewZoomBar) if b.isVisible()]
            assert bars, tool_cls.__name__
            for bar in bars:
                area = preview_area(bar._viewports[0], tool)
                a, b = area.mapTo(tool, QPoint(0, 0)), bar.mapTo(tool, QPoint(0, 0))
                gap = b.y() - (a.y() + area.height())
                assert 0 <= gap <= 10 and a.x() == b.x(), (tool_cls.__name__, gap, a.x(), b.x())
            tool.close()
            tool.deleteLater()
        main.close()
    print("Zoom bar review check passed")
