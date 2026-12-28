"""Open one tool and report its action buttons, optionally with a screenshot.

Run as: python tests/action_bar_probe.py <module> <class> [shot.png]. Prints one JSON line.
Modal dialogs and file pickers are stubbed so nothing blocks.
"""
import importlib
import json
import os
import sys
import tempfile
import traceback
from types import SimpleNamespace

import numpy as np
from PyQt6.QtCore import QObject, QPoint, QRect, Qt, QSettings, pyqtSignal
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QInputDialog, QMainWindow,
                             QMessageBox, QWidget)

module, cls_name = sys.argv[1], sys.argv[2]
app = QApplication([])
QSettings.setDefaultFormat(QSettings.Format.IniFormat)      # never the user's own settings
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tempfile.mkdtemp())
for name in ("warning", "critical", "information", "question"):
    setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
QMessageBox.exec = lambda self: 0
QDialog.exec = lambda self: 0
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))



class Main(QMainWindow):
    currentDocumentChanged = pyqtSignal(object)


main = Main()
main.settings = QSettings(tempfile.mktemp(suffix=".ini"), QSettings.Format.IniFormat)
main.resize(900, 600)
main.show()

from setiastro.saspro.doc_manager import ImageDocument  # noqa: E402

x, y = np.meshgrid(np.linspace(0, 1, 800), np.linspace(0, 1, 500))
img = np.stack([.12 + .45 * x, .14 + .3 * x + .08 * y, .11 + .35 * x], axis=-1).astype(np.float32)
img8 = (img * 255).astype(np.uint8)
doc = ImageDocument(img)
dm = SimpleNamespace(get_active_document=lambda: doc, all_documents=lambda: [doc],
                     documents=lambda: [doc])
tif = tempfile.mktemp(suffix=".tif")
import tifffile  # noqa: E402

tifffile.imwrite(tif, img)


def _palette_owner(mod):
    for args in ((main, doc), (None, main, doc), (main,), ()):
        try:
            return mod.PerfectPalettePicker(*args)
        except Exception:
            pass
    raise RuntimeError("cannot open PerfectPalettePicker")


# Tools whose constructor needs more than (main, doc).
def _sasp():
    from setiastro.saspro.resources import sasp_data_path
    return sasp_data_path


class Documents(QObject):
    documentAdded = pyqtSignal(object)
    documentRemoved = pyqtSignal(object)


def _with_images(cls):
    """A tool that lists the open images by name: Ha and OIII are open, SII is not yet."""
    documents = Documents(main)
    documents.views = []

    def add(title, array):
        opened_doc = ImageDocument(array)
        documents.views.append((title, SimpleNamespace(widget=lambda: SimpleNamespace(document=opened_doc))))
        documents.documentAdded.emit(opened_doc)
        return opened_doc

    documents.add = add
    add("M42 color", img)
    documents.ha = add("M42_Ha_7nm", img[..., 0])
    add("M42_OIII_starless", img[..., 1] * 0.5)
    add("M42_OIII", img[..., 1])
    cls._list_open_views = lambda self: documents.views
    opened_tool = cls(documents)
    opened_tool.documents = documents
    return opened_tool


BUILDERS = {
    "PerfectPalettePicker": lambda m: _with_images(m.PerfectPalettePicker),
    "NBtoRGBStars": lambda m: _with_images(m.NBtoRGBStars),
    "SFCCDialog": lambda m: m.SFCCDialog(dm, _sasp(), main),
    "SSSCDialog": lambda m: m.SSSCDialog(dm, _sasp(), main),
    "NBExtractDialog": lambda m: m.NBExtractDialog(dm, _sasp(), main),
    "PlateSolverDialog": lambda m: m.PlateSolverDialog(main.settings, main),
    "DebayerDialog": lambda m: m.DebayerDialog(main, dm, ImageDocument(img[..., 0])),
    "SyQonToolsDialog": lambda m: m.SyQonToolsDialog(main, dm, lambda: doc),
    "StellarAlignmentDialog": lambda m: m.StellarAlignmentDialog(main, main.settings, dm, lambda: [doc]),
    "AstroSpikeWindow": lambda m: m.AstroSpikeWindow(
        img8, img, SimpleNamespace(log=print, get_image=lambda: img)),
    "CometCentroidPreview": lambda m: m.CometCentroidPreview([tif], {tif: (400.0, 250.0)}, main),
    "ReferenceOverlayDialog": lambda m: m.ReferenceOverlayDialog(
        img[..., 0], [(100, 100), (300, 200)], 0.3, main),
    "FullImageAnnotatedDialog": lambda m: m.FullImageAnnotatedDialog(
        main, img8, np.zeros(img.shape[:2], bool), QRect(10, 10, 50, 50)),
    "MagnitudeRegionDialog": lambda m: m.MagnitudeRegionDialog(main, dm),
    "RegionPickerDialog": lambda m: m.RegionPickerDialog(main, dm),
    "MaskPreviewDialog": lambda m: m.MaskPreviewDialog(img[..., 0], main),
    "PaletteAdjustDialog": lambda m: m.PaletteAdjustDialog(
        img, "SHO", img[..., 0], img[..., 1], img[..., 2], _palette_owner(m)),
    "PlanetDiskAdjustDialog": lambda m: m.PlanetDiskAdjustDialog(main, img, 400.0, 250.0, 100.0),
    "_AnchorPickerDialog": lambda m: m._AnchorPickerDialog(main, img[..., 0]),
    "FlatStrengthPreviewDialog": lambda m: m.FlatStrengthPreviewDialog(
        main, "G", img, img, False, lambda a, *k, **kw: a),
    "ReferenceFrameReviewDialog": lambda m: m.ReferenceFrameReviewDialog(
        tif, {"star_count": 10, "eccentricity": 0.1, "mean": 0.3}, main),
    "RGBCombinationDialogPro": lambda m: m.RGBCombinationDialogPro(main, lambda c=[
        (f"M31_{n}", ImageDocument(img[..., i])) for i, n in enumerate("RGB")] + [
        ("M31_L", ImageDocument(img.mean(axis=2)))]: c, dm),
    "ResultsDialog": lambda m: m.ResultsDialog({}, None, main),
    "QPreviewDialog": lambda m: m.QPreviewDialog(
        [{"name": "Ha", "balanced": img, "green_med": 0.3, "recipe": {}, "preview": img}], main),
}

mod = importlib.import_module(module)
if hasattr(mod, "_cc_models_installed"):   # without the AI models Cosmic Clarity closes before it has a layout
    mod._cc_models_installed = lambda kind="core": (True, "")
tool, errors = None, []
if cls_name in BUILDERS:
    attempts = [lambda: BUILDERS[cls_name](mod)]
else:
    cls = getattr(mod, cls_name)
    attempts = [lambda a=a: cls(*a)
                for a in ((main, doc), (None, main, doc), (main,), (), (doc,), (img,), (img, main))]
for attempt in attempts:
    try:
        tool = attempt()
        break
    except Exception as e:
        errors.append(f"{type(e).__name__}: {str(e)[:200]}")
        errors.append(traceback.format_exc()[-800:])

result = {"module": module, "cls": cls_name}
if tool is None or not isinstance(tool, QWidget):
    result["status"] = "construct-failed"
    result["errors"] = errors
    print(json.dumps(result))
    sys.exit(0)
if tool.window() is main:                  # the app gives it a window of its own
    tool.setWindowFlag(Qt.WindowType.Window, True)
win = tool.window()
win.show()
QTest.qWait(500)
from PyQt6.QtWidgets import QPushButton  # noqa: E402


def rect(w):
    p = w.mapTo(win, QPoint(0, 0))
    return [p.x(), p.y(), w.width(), w.height()]


result.update(status="ok", size=[win.width(), win.height()],
              minimum=[win.minimumSizeHint().width(), win.minimumSizeHint().height()])
result["auto_default"] = [b.text() for b in win.findChildren(QPushButton)
                          if b.window() is win and (b.isDefault() or b.autoDefault())]


def covered():
    """Visible controls that another widget lies on and takes the clicks of."""
    from PyQt6.QtWidgets import QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox, QLineEdit, QTabBar
    bad = []
    for w in win.findChildren(QWidget):
        if (not isinstance(w, (QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox, QLineEdit))
                or w.window() is not win or w.visibleRegion().isEmpty() or isinstance(w.parent(), QTabBar)):
            continue
        r = w.visibleRegion().boundingRect()
        for part in (.1, .5, .9):
            top = win.childAt(w.mapTo(win, QPoint(int(r.x() + r.width() * part), r.center().y())))
            if top is not None and top is not w and not w.isAncestorOf(top):
                bad.append(f"{type(w).__name__} {w.text() if hasattr(w, 'text') else ''} under {type(top).__name__}")
                break
    return bad


kept = win.size()
win.resize(kept.expandedTo(win.minimumSizeHint()))        # the small test screen squeezes some windows
QTest.qWait(100)
result["covered"] = covered()
win.resize(kept)
QTest.qWait(100)
bar = next((w for w in win.findChildren(QWidget) if type(w).__name__ == "ActionBar"), None)
if bar is not None:
    def widgets(row):
        return [row.itemAt(i).widget() for i in range(row.count()) if row.itemAt(i).widget()]

    def holding(layout, widget):
        """The row the widget is in, at any depth."""
        for i in range(layout.count()):
            if layout.itemAt(i).widget() is widget:
                return layout
            inner = layout.itemAt(i).layout()
            found = holding(inner, widget) if inner is not None else None
            if found is not None:
                return found

    def shown(row_items):
        return [[type(w).__name__, w.text() if hasattr(w, "text") else "", rect(w)] for w in row_items if not w.isHidden()]

    items = widgets(bar.layout().itemAt(1).layout())
    beside = [] if bar.isAncestorOf(bar.primary) else widgets(holding(bar.primary.parentWidget().layout(), bar.primary))
    from setiastro.saspro.process_console import button_kind
    result["console"] = button_kind(bar.primary)
    result["bar"] = {"rect": rect(bar), "visible": bar.isVisible(),
                     "primary": bar.primary.text(), "primary_rect": rect(bar.primary),
                     "clipped": [w.text() for w in items + beside if not w.isHidden() and isinstance(w, QPushButton)
                                 and w.width() < w.minimumSizeHint().width()],
                     "items": shown(items), "beside": shown(beside)}
guard = getattr(bar, "unapplied", None)
if os.environ.get("SAS_CLOSE_TEST") and guard is not None:
    from close_probe import check  # noqa: E402
    result["close"] = check(app, tool, win, bar, guard)
    print(json.dumps(result))
    sys.stdout.flush()
    os._exit(0)
if hasattr(tool, "_set_running") and hasattr(tool, "run_btn"):
    tool._set_running(True)              # a run must not be joined by a second one from the grip
    result["live_in_run"] = [type(w).__name__ + ":" + (w.text() if hasattr(w, "text") else "")
                             for w in items if w.isEnabled()]
    tool._set_running(False)
if len(sys.argv) > 3:
    win.grab().save(sys.argv[3])
print(json.dumps(result), flush=True)
os._exit(0)
