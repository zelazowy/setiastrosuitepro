"""Open one tool offscreen and report where its zoom bars sit next to the preview.

Run as: python tests/zoom_bar_probe.py <module> <class>. Prints one JSON line.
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
from PyQt6.QtCore import QPoint, QRect, QSettings, pyqtSignal
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QInputDialog, QMainWindow,
                             QMessageBox, QWidget)

module, cls_name = sys.argv[1], sys.argv[2]
app = QApplication([])
for name in ("warning", "critical", "information", "question"):
    setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
QMessageBox.exec = lambda self: 0
QDialog.exec = lambda self: 0
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))

from setiastro.saspro.widgets import preview_zoom  # noqa: E402

bars = []
_init = preview_zoom.PreviewZoomBar.__init__


def _record(self, *a, **k):
    _init(self, *a, **k)
    bars.append(self)


preview_zoom.PreviewZoomBar.__init__ = _record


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
BUILDERS = {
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
    "ResultsDialog": lambda m: m.ResultsDialog({}, None, main),
    "QPreviewDialog": lambda m: m.QPreviewDialog(
        [{"name": "Ha", "balanced": img, "green_med": 0.3, "recipe": {}, "preview": img}], main),
}

mod = importlib.import_module(module)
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
win = tool.window()
win.resize(1100, 750)
win.show()
QTest.qWait(400)


def rect_in(widget, top):
    return QRect(widget.mapTo(top, QPoint(0, 0)), widget.size())


out = []
for bar in bars:
    if bar.window() is not win:
        continue
    top = bar.window()
    if cls_name == "FrequencySeperationTab":
        # One bar for the pair of previews.
        area_rect = rect_in(tool.scrollHF, top).united(rect_in(tool.scrollLF, top))
        visible = tool.scrollHF.isVisible()
    else:
        area = preview_zoom.preview_area(bar._viewports[0], win)
        area_rect, visible = rect_in(area, top), area.isVisible()
    if not bar.isVisible() or not visible:
        out.append({"placement": "hidden"})
        continue
    b, a = rect_in(bar, top), area_rect
    if b.top() >= a.bottom() - 2:
        placement, gap = "below", b.top() - a.bottom() - 1
    elif b.bottom() <= a.top() + 2:
        placement, gap = "above", a.top() - b.bottom() - 1
    else:
        placement, gap = "beside", None
    out.append({"placement": placement, "gap": gap, "dx_left": b.left() - a.left(),
                "bar": [b.x(), b.y(), b.width(), b.height()],
                "area": [a.x(), a.y(), a.width(), a.height()]})
    if os.environ.get("ZOOM_BAR_SHOT"):
        win.grab().save(os.environ["ZOOM_BAR_SHOT"])
result["status"] = "ok"
result["bars"] = out
print(json.dumps(result))
