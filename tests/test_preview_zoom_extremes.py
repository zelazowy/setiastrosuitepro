"""Exercise renderer limits when Fit lies outside the manual zoom range."""
import importlib

import numpy as np
import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow

from conftest import wait_for_preview_workers


@pytest.fixture(scope='module')
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize('module_name,class_name', [
    ('blemish_blaster', 'BlemishBlasterDialogPro'),
    ('clone_stamp', 'CloneStampDialogPro'),
    ('crop_dialog_pro', 'CropDialogPro'),
    ('halobgon', 'HaloBGonDialogPro'),
    ('ghs_dialog_pro', 'GhsDialogPro'),
    ('star_stretch', 'StarStretchDialog'),
    ('texture_clarity', 'TextureClarityDialog'),
    ('fx_module', 'FXDialog'),
    ('curve_editor_pro', 'CurvesDialogPro'),
    ('selective_color', 'SelectiveColorCorrection'),
    ('selective_luma', 'SelectiveLuminanceCorrection'),
    ('signature_insert', 'SignatureInsertDialogPro'),
])
def test_steps_start_from_small_fitted_preview(qapp, tmp_path, monkeypatch,
                                               module_name, class_name):
    from setiastro.saspro.doc_manager import ImageDocument
    module = importlib.import_module('setiastro.saspro.' + module_name)
    if hasattr(module, 'QSettings'):
        monkeypatch.setattr(module, 'QSettings', lambda *a, **kw: QSettings(
            str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat))
    image = np.full((64, 3000, 3), .3, dtype=np.float32)
    main = QMainWindow()
    main.settings = QSettings(str(tmp_path / 'main.ini'), QSettings.Format.IniFormat)
    dialog = getattr(module, class_name)(main, ImageDocument(image))
    dialog.show()
    try:
        QTest.qWait(250)
        wait_for_preview_workers()
        bar = dialog.zoom_bar
        bar._viewport.parentWidget().setFixedSize(64, 100)
        QTest.qWait(50)
        bar.actions_by_name['fit'].trigger()
        fitted = bar._scale()
        assert 0 < fitted < .05
        bar.actions_by_name['in'].trigger()
        assert fitted < bar._scale() <= fitted * 1.26
        bar.actions_by_name['out'].trigger()
        assert bar._scale() == pytest.approx(fitted, rel=.02)
        np.testing.assert_array_equal(image, np.full_like(image, .3))
    finally:
        dialog.close()
        main.close()


@pytest.mark.parametrize('module_name,class_name', [
    ('narrowband_normalization', 'NarrowbandNormalization'),
    ('nbtorgb_stars', 'NBtoRGBStars'),
    ('perfect_palette_picker', 'PerfectPalettePicker'),
])
def test_narrowband_fit_is_not_clipped_to_manual_floor(qapp, module_name, class_name):
    module = importlib.import_module('setiastro.saspro.' + module_name)
    dialog = getattr(module, class_name)()
    dialog._base_pm = QPixmap(3000, 64)
    dialog.show()
    try:
        QTest.qWait(50)
        dialog.scroll.setFixedSize(64, 100)
        QTest.qWait(30)
        dialog._fit_to_preview()
        fitted = dialog._zoom
        assert 0 < fitted < .05
        dialog._zoom_at(1.25)
        assert dialog._zoom == pytest.approx(fitted * 1.25)
        dialog._zoom_at(.8)
        assert dialog._zoom == pytest.approx(fitted)
    finally:
        dialog.close()


@pytest.mark.parametrize('name', ['LivePreviewDialog', 'MaskPreviewDialog', 'MaskCreationDialog'])
def test_mask_fit_below_manual_floor_remains_navigable(qapp, name):
    from setiastro.saspro import mask_creation as module
    dialog = getattr(module, name)(np.full((64, 6000), .3, dtype=np.float32))
    dialog.show()
    try:
        QTest.qWait(50)
        bar = dialog.zoom_bar
        bar._viewport.parentWidget().setFixedSize(64, 100)
        QTest.qWait(30)
        bar.actions_by_name['fit'].trigger()
        fitted = bar._scale()
        assert 0 < fitted < .02
        bar.actions_by_name['in'].trigger()
        assert bar._scale() == pytest.approx(fitted * 1.25)
        bar.actions_by_name['out'].trigger()
        assert bar._scale() == pytest.approx(fitted)
    finally:
        dialog.close()


def test_history_comparison_paints_actual_source_pixels_at_100_percent(qapp):
    from setiastro.saspro.history_explorer import ComparisonSlider
    image = np.ones((64, 1600, 3), dtype=np.float32)
    view = ComparisonSlider(image, image)
    view.setStyleSheet('background-color: black')
    view.resize(800, 400)
    view.show()
    try:
        def white_height():
            QTest.qWait(20)
            capture = view.grab()
            rendered = capture.toImage()
            rows = sum(rendered.pixelColor(20, y).red() > 250 for y in range(rendered.height()))
            return rows / capture.devicePixelRatio()
        view.set_zoom(1)
        assert white_height() == 64
        view.fit_to_view()
        assert view.zoom == pytest.approx(.5)
        assert white_height() == 32
    finally:
        view.close()


@pytest.mark.parametrize('reduction', [1, 10])
def test_survey_limits_use_source_image_scale(qapp, reduction):
    from setiastro.saspro.survey_gradient import _PreviewPane
    render = np.full((4, 10, 3), 120, dtype=np.uint8)
    pane = _PreviewPane()
    pane.set_image(render, img_hw=(4 * reduction, 10 * reduction))
    pane.show()
    try:
        QTest.qWait(20)
        pane.zoom_1_1()
        assert pane.scale / reduction == pytest.approx(1)
        pane.zoom_in()
        assert pane.scale / reduction == pytest.approx(1.25)
        pane.zoom_out()
        assert pane.scale / reduction == pytest.approx(1)
        pane.scale = 8 * reduction
        pane.zoom_in()
        assert pane.scale / reduction == pytest.approx(8)
        pane.scale = .02 * reduction
        pane.zoom_out()
        assert pane.scale / reduction == pytest.approx(.02)
        np.testing.assert_array_equal(render, np.full_like(render, 120))
    finally:
        pane.close()
