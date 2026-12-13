"""Current-dev coverage: initial Fit, async previews and replacement tools."""
import importlib
import sys

import numpy as np
import pytest
from PyQt6.QtCore import QPoint, QSettings, Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QGraphicsScene, QMainWindow, QVBoxLayout

from conftest import wait_for_preview_workers
from setiastro.saspro.widgets.graphics_views import ZoomableGraphicsView
from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar


@pytest.fixture(scope='session')
def qapp():
    return QApplication.instance() or QApplication([])


TOOLS = [
    ('curve_editor_pro', 'CurvesDialogPro'), ('clahe', 'CLAHEDialogPro'),
    ('stat_stretch', 'StatisticalStretchDialog'), ('backgroundneutral', 'BackgroundNeutralizationDialog'),
    ('abe', 'ABEDialog'), ('morphology', 'MorphologyDialogPro'),
    ('wavescalede', 'WaveScaleDarkEnhancerDialogPro'), ('wavescale_hdr', 'WaveScaleHDRDialogPro'),
    ('pedestal', 'RemovePedestalDialog'), ('star_stretch', 'StarStretchDialog'),
    ('ghs_dialog_pro', 'GhsDialogPro'), ('histogram_transform_pro', 'HistogramTransformDialogPro'),
    ('crop_dialog_pro', 'CropDialogPro'), ('blemish_blaster', 'BlemishBlasterDialogPro'),
    ('clone_stamp', 'CloneStampDialogPro'), ('halobgon', 'HaloBGonDialogPro'),
    ('texture_clarity', 'TextureClarityDialog'), ('fx_module', 'FXDialog'),
]


@pytest.mark.parametrize('module_name,class_name', TOOLS)
def test_opening_starts_fitted(qapp, tmp_path, monkeypatch, module_name, class_name):
    from setiastro.saspro.doc_manager import ImageDocument
    module = importlib.import_module('setiastro.saspro.' + module_name)
    if hasattr(module, 'QSettings'):
        monkeypatch.setattr(module, 'QSettings', lambda *a, **kw: QSettings(
            str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat))
    image = np.full((160, 1600, 3), .3, dtype=np.float32)
    main = QMainWindow()
    main.settings = QSettings(str(tmp_path / 'main.ini'), QSettings.Format.IniFormat)
    dialog = getattr(module, class_name)(main, ImageDocument(image))
    dialog.resize(1200, 700)
    dialog.show()
    try:
        QTest.qWait(250)
        wait_for_preview_workers()
        QTest.qWait(100)
        bar = dialog.zoom_bar
        assert bar._fit_mode
        viewport = bar._viewport
        fit = min(viewport.width()/1600, viewport.height()/160)
        assert 0 < bar._scale() <= fit + .025
        assert not hasattr(bar, 'comparison')
        from test_preview_gestures import scroll

        pixels = QPoint(0, 20) if sys.platform == "darwin" else QPoint()
        initial = bar._scale()
        scroll(viewport, pixels, Qt.ScrollPhase.NoScrollPhase,
               angle=QPoint(0, 120))
        assert bar._scale() > initial
        assert not bar._fit_mode
        zoomed = bar._scale()
        scroll(viewport, -pixels, Qt.ScrollPhase.NoScrollPhase,
               angle=QPoint(0, -120))
        assert bar._scale() < zoomed
        if module_name == 'backgroundneutral':
            bar.actions_by_name['actual'].trigger()
            horizontal = dialog.graphics_view.horizontalScrollBar()
            horizontal.setValue(horizontal.maximum() // 2)
            start = horizontal.value()
            point = viewport.rect().center()
            QTest.mousePress(viewport, Qt.MouseButton.MiddleButton, pos=point)
            QTest.mouseMove(viewport, point + QPoint(40, 0))
            QTest.mouseRelease(viewport, Qt.MouseButton.MiddleButton,
                               pos=point + QPoint(40, 0))
            assert horizontal.value() < start
            assert dialog.selection_item is None
        np.testing.assert_array_equal(image, np.full_like(image, .3))
    finally:
        dialog.close()
        main.close()


def test_fit_follows_late_image_but_manual_zoom_does_not(qapp):
    host = QDialog()
    layout = QVBoxLayout(host)
    scene = QGraphicsScene(host)
    view = ZoomableGraphicsView(scene, host)
    item = scene.addPixmap(QPixmap())
    layout.addWidget(view)
    bar = PreviewZoomBar(host, view.viewport(), zoom_in=view.zoom_in,
                         zoom_out=view.zoom_out, actual=view.reset_zoom,
                         fit=lambda: view.fit_to_item(item),
                         scale=lambda: view.transform().m11())
    layout.addWidget(bar)
    host.resize(600, 400)
    host.show()
    try:
        QTest.qWait(20)
        item.setPixmap(QPixmap(1600, 900))
        scene.setSceneRect(item.boundingRect())
        QTest.qWait(40)
        assert 0 < bar._scale() < .5
        bar.actions_by_name['actual'].trigger()
        item.setPixmap(QPixmap(2400, 1200))
        scene.setSceneRect(item.boundingRect())
        QTest.qWait(40)
        assert bar._scale() == 1
    finally:
        host.close()


@pytest.mark.parametrize('module_name,class_name', [
    ('crop_dialog_pro', 'CropDialogPro'), ('blemish_blaster', 'BlemishBlasterDialogPro'),
    ('clone_stamp', 'CloneStampDialogPro'),
])
def test_factory_reset_keeps_one_controller(qapp, tmp_path, monkeypatch, module_name, class_name):
    from setiastro.saspro.doc_manager import ImageDocument
    module = importlib.import_module('setiastro.saspro.' + module_name)
    if hasattr(module, 'QSettings'):
        monkeypatch.setattr(module, 'QSettings', lambda *a, **kw: QSettings(
            str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat))
    main = QMainWindow()
    main.settings = QSettings(str(tmp_path / 'main.ini'), QSettings.Format.IniFormat)
    dialog = getattr(module, class_name)(main, ImageDocument(np.full((160, 1600, 3), .3, dtype=np.float32)))
    dialog.show()
    try:
        QTest.qWait(50)
        bar = dialog.zoom_bar
        bar.actions_by_name['actual'].trigger()
        for _ in range(2):
            dialog._reset_to_factory()
            qapp.processEvents()
            assert dialog.findChildren(PreviewZoomBar) == [bar]
            assert bar._scale() == pytest.approx(1)
    finally:
        dialog.close()
        main.close()


def test_current_planetary_canvas_navigation(qapp, tmp_path, monkeypatch):
    from setiastro.saspro import planetary_stacker as module
    from test_preview_gestures import scroll, pinch
    from PyQt6.QtCore import QPoint
    class IsolatedSettings(QSettings):
        def __init__(self, *args, **kwargs):
            super().__init__(str(tmp_path / 'planet.ini'), QSettings.Format.IniFormat)
    monkeypatch.setattr(module, 'QSettings', IsolatedSettings)
    dialog = module.PlanetaryStacker()
    pixels = np.full((900, 1600, 3), 80, dtype=np.uint8)
    frame = QImage(pixels.data, 1600, 900, pixels.strides[0], QImage.Format.Format_RGB888).copy()
    dialog.canvas.set_image(frame)
    dialog.show()
    try:
        QTest.qWait(80)
        bar, canvas = dialog.zoom_bar, dialog.canvas
        assert canvas.is_fit()
        bar.actions_by_name['actual'].trigger()
        assert canvas.zoom() == 1
        point = canvas.to_image(canvas.rect().center())
        scroll(canvas, QPoint(19, -23))
        assert canvas.zoom() == 1
        moved = canvas.to_image(canvas.rect().center())
        assert moved == pytest.approx((point[0]-19, point[1]+23))
        pinch(canvas, .1)
        assert canvas.zoom() == pytest.approx(1.1)
        dialog.resize(dialog.width()+80, dialog.height()+40)
        QTest.qWait(40)
        assert canvas.zoom() == pytest.approx(1.1)
        bar.actions_by_name['fit'].trigger()
        assert canvas.is_fit()
        np.testing.assert_array_equal(pixels, np.full_like(pixels, 80))
    finally:
        dialog.close()


def test_current_luminance_recombine_controls(qapp, tmp_path, monkeypatch):
    from setiastro.saspro import luminancerecombine_dialog as module
    from setiastro.saspro.doc_manager import ImageDocument
    monkeypatch.setattr(module, 'QSettings', lambda *a, **kw: QSettings(
        str(tmp_path / 'luminance.ini'), QSettings.Format.IniFormat))
    image = np.full((160, 1600, 3), .3, dtype=np.float32)
    doc = ImageDocument(image)
    main = QMainWindow()
    lum = ImageDocument(image[..., 0].copy())
    main._subwindow_docs = lambda: [('Luminance', lum)]
    dialog = module.RecombineLuminanceDialog(main, doc)
    dialog.show()
    try:
        QTest.qWait(400)
        wait_for_preview_workers()
        QTest.qWait(100)
        bar = dialog.zoom_bar
        assert bar._fit_mode
        assert 0 < bar._scale() < 1
        bar.actions_by_name['actual'].trigger()
        assert bar._scale() == pytest.approx(1)
        bar.actions_by_name['in'].trigger()
        assert bar._scale() > 1
        dialog.resize(dialog.width()+80, dialog.height()+40)
        QTest.qWait(40)
        assert bar._scale() > 1
        np.testing.assert_array_equal(image, np.full_like(image, .3))
    finally:
        dialog.close()
        main.close()
