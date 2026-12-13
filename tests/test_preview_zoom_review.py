"""Regressions found by independent review of the zoom-only feature."""
import importlib
from types import SimpleNamespace

import numpy as np
import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow

from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar, zoom_step


@pytest.fixture(scope='session')
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize('current,factor,expected', [
    (.05, .8, .05), (.051, .8, .05), (8, 1.25, 8),
    (20, 1.25, 20), (20, .8, 16), (.01, 1.25, .0125), (.01, .8, .008),
    (1, float('nan'), 1), (1, 0, 1),
])
def test_bounds_never_reverse_and_normal_floor_is_respected(current, factor, expected):
    assert zoom_step(current, factor, .05, 8) == pytest.approx(expected)


@pytest.mark.parametrize('module_name,class_name', [
    ('astrospike_python', 'CanvasPreview'), ('layers_dock', '_PreviewCanvas'),
    ('stacking_suite', 'SplitPreviewWidget'),
])
def test_continuous_zoom_from_fit_above_ceiling(qapp, module_name, class_name):
    canvas = getattr(importlib.import_module('setiastro.saspro.' + module_name), class_name)()
    canvas.resize(800, 600)
    if module_name == 'astrospike_python':
        image = QImage(8, 8, QImage.Format.Format_RGB888)
        image.fill(80)
        canvas.set_image(image)
        scale = lambda: canvas.scale
    else:
        canvas.set_images(QPixmap(8, 8), QPixmap(8, 8))
        canvas._fit()
        scale = lambda: canvas._zoom
    try:
        fitted = scale()
        assert fitted > 32
        canvas.zoom_by(1.1)
        assert scale() == pytest.approx(fitted)
        canvas.zoom_by(.8)
        assert scale() == pytest.approx(fitted * .8)
    finally:
        canvas.close()


def test_frequency_fit_above_manual_ceiling(qapp):
    from setiastro.saspro.frequency_separation import FrequencySeperationTab
    dialog = FrequencySeperationTab()
    image = np.full((8, 8, 3), .3, dtype=np.float32)
    dialog.image = image
    dialog.low_freq_image = image.copy()
    dialog.high_freq_image = image.copy()
    dialog._update_previews()
    dialog.show()
    try:
        QTest.qWait(40)
        bar = dialog.zoom_bar
        bar.actions_by_name['fit'].trigger()
        fitted = bar._scale()
        assert fitted > 8
        bar.actions_by_name['in'].trigger()
        assert bar._scale() == fitted
        bar.actions_by_name['out'].trigger()
        assert bar._scale() == pytest.approx(fitted * .8)
    finally:
        dialog.close()


def test_q_preview_actual_size_uses_full_frame_pixels(qapp):
    from setiastro.saspro.continuum_subtract import QPreviewDialog

    full = np.full((200, 400, 3), .25, dtype=np.float32)
    preview = full[::2, ::2].copy()
    entry = {
        'name': 'Synthetic', 'balanced': full, 'green_med': .25,
        'recipe': {}, 'preview': preview,
    }
    dialog = QPreviewDialog([entry])
    dialog.resize(700, 500)
    dialog.show()
    QTest.qWait(50)
    try:
        dialog.zoom_bar.buttons_by_name['actual'].click()
        qapp.processEvents()
        assert abs(dialog._view.transform().m11()) == pytest.approx(2)
        assert dialog.zoom_bar._scale() == pytest.approx(1)
    finally:
        dialog.close()


def test_selective_color_scale_closure_is_bound_to_tool(qapp, tmp_path, monkeypatch):
    from setiastro.saspro import selective_color as module
    from setiastro.saspro.doc_manager import ImageDocument
    monkeypatch.setattr(module, 'QSettings', lambda *a, **kw: QSettings(
        str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat))
    image = np.full((160, 2000, 3), .3, dtype=np.float32)
    doc = ImageDocument(image)
    dialog = module.SelectiveColorCorrection(document=doc)
    dialog.show()
    try:
        QTest.qWait(100)
        bar = dialog.zoom_bar
        bar.refresh()
        bar.actions_by_name['actual'].trigger()
        assert bar._scale() == pytest.approx(1)
        bar.actions_by_name['in'].trigger()
        assert bar._scale() > 1
        np.testing.assert_array_equal(image, np.full_like(image, .3))
    finally:
        dialog.close()


@pytest.mark.parametrize('shape', [(64, 40000), (300, 1600), (8, 8)])
def test_projection_source_scale_survives_resize_and_mode_change(qapp, shape):
    from setiastro.saspro.planetprojection import PlanetProjectionPreviewDialog
    image = np.full((*shape, 3), 120, dtype=np.uint8)
    dialog = PlanetProjectionPreviewDialog()
    dialog.set_frame_u8(image)
    dialog.show()
    try:
        QTest.qWait(40)
        bar = dialog.zoom_bar
        bar.actions_by_name['actual'].trigger()
        assert bar._scale() == pytest.approx(1)
        bar.actions_by_name['in'].trigger()
        assert bar._scale() == pytest.approx(1.25)
        bar.actions_by_name['out'].trigger()
        assert bar._scale() == pytest.approx(1)
        dialog.resize(dialog.width()+80, dialog.height()+40)
        QTest.qWait(30)
        assert bar._scale() == pytest.approx(1)
        dialog.set_stereo_u8(image, image, swap_eyes=False)
        assert bar._scale() == pytest.approx(1)
        dialog.set_frame_u8(image)
        assert bar._scale() == pytest.approx(1)
        np.testing.assert_array_equal(image, np.full_like(image, 120))
    finally:
        dialog.close()


@pytest.mark.parametrize('stereo', [False, True])
def test_projection_capture_matches_zoomed_out_display(qapp, stereo):
    from setiastro.saspro.planetprojection import PlanetProjectionPreviewDialog
    image = np.full((300, 1600, 3), 255, dtype=np.uint8)
    dialog = PlanetProjectionPreviewDialog()
    if stereo:
        dialog.set_stereo_u8(image, image, swap_eyes=False)
    else:
        dialog.set_frame_u8(image)
    dialog.show()
    try:
        QTest.qWait(40)
        dialog.zoom_bar.actions_by_name['fit'].trigger()
        dialog.zoom_bar.actions_by_name['out'].trigger()
        displayed = dialog._get_current_view_canvas_u8()
        pushed = dialog._get_current_view_native_u8()
        display_black = np.mean(np.all(displayed == 0, axis=-1))
        push_black = np.mean(np.all(pushed == 0, axis=-1))
        if stereo:
            np.testing.assert_array_equal(displayed, dialog._last_frame_u8)
        else:
            assert .3 < display_black < .45
            assert push_black == pytest.approx(display_black, abs=.03)
        assert np.all(pushed[0, 0] == 0)
        np.testing.assert_array_equal(image, np.full_like(image, 255))
    finally:
        dialog.close()


def test_history_windows_keep_independent_actual_size_target(qapp):
    from setiastro.saspro.history_explorer import HistoryImagePreview
    image = np.full((160, 1600, 3), .3, dtype=np.float32)
    preview = HistoryImagePreview(image, {}, SimpleNamespace(image=image))
    preview._open_compare()
    first_widget = preview.slider_widget
    first_window = first_widget.parentWidget()
    preview._open_compare()
    second_widget = preview.slider_widget
    second_window = second_widget.parentWidget()
    QTest.qWait(50)
    try:
        first_widget.set_zoom(1.7)
        second_widget.set_zoom(2.3)
        first_bar = first_window.findChild(PreviewZoomBar)
        first_bar.actions_by_name['actual'].trigger()
        assert first_widget.zoom == pytest.approx(1)
        assert second_widget.zoom == pytest.approx(2.3)
    finally:
        first_window.close()
        second_window.close()
        preview.close()


def test_graphics_view_stops_at_manual_floor(qapp):
    from setiastro.saspro.widgets.graphics_views import ZoomableGraphicsView
    view = ZoomableGraphicsView(zoom_min=.05)
    try:
        view.set_zoom(.05)
        view.zoom_out()
        assert view.zoom_level == pytest.approx(.05)
        view.zoom_by(.5)
        assert view.zoom_level == pytest.approx(.05)
    finally:
        view.close()


def test_hidden_controls_do_not_poll_renderer(qapp):
    from PyQt6.QtWidgets import QDialog, QVBoxLayout, QScrollArea
    host = QDialog()
    layout = QVBoxLayout(host)
    area = QScrollArea()
    layout.addWidget(area)
    bar = PreviewZoomBar(host, area.viewport(), zoom_in=lambda: None,
                         zoom_out=lambda: None, actual=lambda: None,
                         fit=lambda: None, scale=lambda: 1)
    layout.addWidget(bar)
    host.show()
    QTest.qWait(20)
    assert bar._timer.isActive()
    host.hide()
    assert not bar._timer.isActive()
    host.show()
    QTest.qWait(20)
    assert bar._timer.isActive()
    host.close()


def test_disabled_controller_ignores_shortcut_action_and_pinch(qapp):
    from PyQt6.QtWidgets import QDialog, QVBoxLayout, QScrollArea
    from test_preview_gestures import pinch
    host = QDialog()
    layout = QVBoxLayout(host)
    area = QScrollArea()
    layout.addWidget(area)
    scale = [1.0]
    bar = PreviewZoomBar(host, area.viewport(),
                         zoom_in=lambda: scale.__setitem__(0, scale[0]*1.25),
                         zoom_out=lambda: scale.__setitem__(0, scale[0]*.8),
                         actual=lambda: None, fit=lambda: None,
                         scale=lambda: scale[0],
                         pinch_zoom=lambda f: scale.__setitem__(0, scale[0]*f))
    layout.addWidget(bar)
    host.show()
    QTest.qWait(20)
    try:
        bar.setEnabled(False)
        bar.actions_by_name['in'].trigger()
        pinch(area.viewport(), .25)
        assert scale == [1.0]
    finally:
        host.close()
