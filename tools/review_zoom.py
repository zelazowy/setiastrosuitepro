"""Render representative real dialogs offscreen with isolated settings."""
import argparse
import importlib
from pathlib import Path
import time

import numpy as np
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(args.output / 'settings'))
app = QApplication([])
app.setOrganizationName('SASZoomQA')
app.setApplicationName('VisualReview')
app.setQuitOnLastWindowClosed(False)
app.setStyle('Fusion')
palette = app.palette()
for role, color in [(QPalette.ColorRole.Window, '#252525'),
                    (QPalette.ColorRole.Base, '#181818'),
                    (QPalette.ColorRole.WindowText, '#eeeeee'),
                    (QPalette.ColorRole.Text, '#eeeeee'),
                    (QPalette.ColorRole.Button, '#333333'),
                    (QPalette.ColorRole.ButtonText, '#eeeeee')]:
    palette.setColor(role, QColor(color))
app.setPalette(palette)
from setiastro.saspro.doc_manager import ImageDocument
from setiastro.saspro.thread_keeper import LIVE_THREADS, thread_running

y, x = np.mgrid[0:256, 0:1600]
image = .03 + .12 * np.exp(-((x-800)/500)**2-((y-128)/120)**2)
for sx, sy in [(200, 80), (480, 155), (800, 100), (1100, 170), (1380, 70)]:
    image += .7 * np.exp(-((x-sx)**2+(y-sy)**2)/16)
image = np.repeat(image[..., None], 3, axis=2).astype(np.float32)
for module_name, class_name in [('curve_editor_pro', 'CurvesDialogPro'),
                                ('clahe', 'CLAHEDialogPro'),
                                ('mask_creation', 'MaskCreationDialog'),
                                ('planetary_stacker', 'PlanetaryStacker')]:
    module = importlib.import_module('setiastro.saspro.' + module_name)
    main = QMainWindow()
    main.settings = QSettings(str(args.output / 'main.ini'), QSettings.Format.IniFormat)
    if module_name == 'mask_creation':
        dialog = getattr(module, class_name)(image)
    elif module_name == 'planetary_stacker':
        from PyQt6.QtGui import QImage
        dialog = getattr(module, class_name)(main)
        pixels = (image*255).astype(np.uint8)
        dialog.canvas.set_image(QImage(pixels.data, 1600, 256, pixels.strides[0],
                                       QImage.Format.Format_RGB888).copy())
    else:
        dialog = getattr(module, class_name)(main, ImageDocument(image))
    dialog.resize(1350, 800)
    dialog.show()
    QTest.qWait(400)
    deadline = time.monotonic()+30
    while any(thread_running(t) for t in list(LIVE_THREADS)):
        assert time.monotonic() < deadline
        QTest.qWait(20)
    dialog.zoom_bar.actions_by_name['fit'].trigger()
    QTest.qWait(100)
    path = args.output / f'{module_name}.png'
    assert dialog.grab().save(str(path))
    print(path, flush=True)
    dialog.close()
    main.close()
    QTest.qWait(100)
