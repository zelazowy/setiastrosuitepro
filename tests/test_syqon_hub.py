"""SyQon Tools shows one bar for every page; on Starless it drives the embedded dialog."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
from types import SimpleNamespace

import numpy as np
from PyQt6.QtCore import QEvent, QSettings, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMainWindow, QPushButton

from setiastro.saspro.doc_manager import ImageDocument
from setiastro.saspro.widgets.action_bar import ActionBar

SHOT = os.environ.get("SAS_SHOT")


class Main(QMainWindow):
    currentDocumentChanged = pyqtSignal(object)


def test_pages():
    app = QApplication.instance() or QApplication([])
    from setiastro.saspro.syqon_tools import SyQonToolsDialog
    main = Main()
    main.settings = QSettings(tempfile.mktemp(suffix=".ini"), QSettings.Format.IniFormat)
    docs = [ImageDocument(np.full((40, 50, 3), .2, np.float32)) for _ in range(2)]
    dm = SimpleNamespace(get_active_document=lambda: docs[0], all_documents=lambda: docs)
    main.docman = main.doc_manager = dm
    hub = SyQonToolsDialog(main, dm, lambda: docs[0])
    hub.show()
    for family in ("studio", "starless", "denoise", "sharpening", "starless"):
        i = hub.cmb_family.findData(family)
        if i < 0:
            i = hub.cmb_family.count() - 1
        hub.cmb_family.setCurrentIndex(i)
        app.processEvents()
        assert [b for b in hub.findChildren(ActionBar) if b.isVisible()] == [hub.bar], family
        assert hub.btn_launch.isVisible()
        grips = [w for w in hub._page_tools.children() if w.isWidgetType() and w.isVisible()]
        assert grips and type(grips[0]).__name__ == "PresetDragHandle", family
        assert not any(b.autoDefault() or b.isDefault() for b in hub.findChildren(QPushButton)
                       if b.window() is hub), family
        if SHOT:
            hub.grab().save(f"{SHOT}/syqon_{family}.png")
    page = hub.page_starless
    clicks = []
    page._embedded_dlg.btn_process.clicked.disconnect()
    page._embedded_dlg.btn_process.clicked.connect(lambda: clicks.append(1))
    hub.btn_launch.click()
    assert clicks == [1]
    # Another image: the embedded dialog is rebuilt, and so are the grip and help.
    old = page._embedded_dlg
    page.ensure_embedded(main, docs[1])
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert page._embedded_dlg is not old
    assert len([w for w in hub._page_tools.children() if w.isWidgetType()]) == 5, "three page grips, and the embedded dialog's grip and help"
    hub.close()
