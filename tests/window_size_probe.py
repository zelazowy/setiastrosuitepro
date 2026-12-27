"""Open one tool on a 1728x1080 screen and report how large its previews are, then whether a new window keeps the
size the user left the first one at. Prints JSON.

    python tests/window_size_probe.py <module> <class> [screenshot.png]
"""
import json
import os
import sys
import tempfile
from pathlib import Path

screen = Path(tempfile.mkdtemp()) / "screen.json"
screen.write_text(json.dumps({"synchronousWindowSystemEvents": True, "windowFrameMargins": False, "screens": [
    {"name": "test", "x": 0, "y": 0, "width": 1728, "height": 1080, "logicalDpi": 96, "logicalBaseDpi": 96,
     "dpr": 1}]}), encoding="utf-8")
here = Path(__file__).parent
os.chdir(screen.parent)                                   # a Windows path has a colon, which ends the option
NATIVE = bool(os.environ.get("SAS_NATIVE"))              # the platform's own fonts, at the size a large screen gives
if not NATIVE:
    os.environ["QT_QPA_PLATFORM"] = "offscreen:configfile=screen.json"
source = (here / "action_bar_probe.py").read_text(encoding="utf-8")
opened = source.split("bar = next(")[0]                   # the part that opens the tool
sys.path.insert(0, str(here))
exec(compile(opened, str(here / "action_bar_probe.py"), "exec"))

from PyQt6.QtWidgets import QGraphicsView, QLabel  # noqa: E402
from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar  # noqa: E402

if NATIVE:
    win.resize(1400, 900)
QTest.qWait(700)
views = {v for bar in win.findChildren(PreviewZoomBar) if bar.window() is win and bar.isVisible()
         for v in bar._viewports if v.isVisible()}
views |= {v.viewport() for v in win.findChildren(QGraphicsView) if v.window() is win and v.isVisible()
          and type(v).__name__ in ("_PreviewPane", "_PreviewView")}
if cls_name == "RGBAlignManualDialog":
    views = {tool.preview}
if cls_name == "FrequencySeperationTab":
    views = {tool.scrollHF.viewport(), tool.scrollLF.viewport()}
out = {"module": module, "cls": cls_name, "size": [win.width(), win.height()],
       "previews": [[v.width(), v.height()] for v in views]}
if len(sys.argv) > 3:
    win.grab().save(sys.argv[3])
if not NATIVE and views and "restoreGeometry" in Path(mod.__file__).read_text(encoding="utf-8") and tool is win \
        and cls_name != "PaletteAdjustDialog":            # a step of the Palette Picker, which keeps its own size
    win.resize(1250, 850)
    QTest.qWait(50)
    left = [win.width(), win.height()]
    win.close()
    QTest.qWait(200)
    again = attempt()
    again.show()
    QTest.qWait(300)
    out["left"], out["reopened"] = left, [again.width(), again.height()]
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
