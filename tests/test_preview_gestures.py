"""Touchpad navigation must neither draw masks nor zoom while scrolling."""
import numpy as np
import importlib
import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QNativeGestureEvent, QPointingDevice, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QLabel, QScrollArea, QVBoxLayout, QWidget

from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar


@pytest.fixture(scope='session')
def qapp():
    return QApplication.instance() or QApplication([])


def scroll(widget, pixels, phase=Qt.ScrollPhase.ScrollUpdate,
           modifiers=Qt.KeyboardModifier.NoModifier, angle=QPoint(), inverted=False):
    event = QWheelEvent(QPointF(150, 150), QPointF(150, 150), pixels, angle,
                        Qt.MouseButton.NoButton, modifiers, phase, inverted)
    QApplication.sendEvent(widget, event)


def pinch(widget, value, kind=Qt.NativeGestureType.ZoomNativeGesture):
    event = QNativeGestureEvent(kind, QPointingDevice.primaryPointingDevice(), 2,
                                QPointF(150, 150), QPointF(150, 150),
                                QPointF(150, 150), value, QPointF())
    QApplication.sendEvent(widget, event)


@pytest.mark.parametrize('name', ['LivePreviewDialog', 'MaskPreviewDialog', 'MaskCreationDialog'])
@pytest.mark.parametrize('modifiers', [Qt.KeyboardModifier.NoModifier,
                                     Qt.KeyboardModifier.ControlModifier])
def test_mask_touchpad_pan_and_pinch(qapp, tmp_path, monkeypatch, name, modifiers):
    from setiastro.saspro import mask_creation as module
    image = np.full((900, 1600), .3, dtype=np.float32)
    original = image.copy()
    dialog = getattr(module, name)(image)
    dialog.resize(800, 500)
    dialog.show()
    QTest.qWait(100)
    bar = dialog.zoom_bar
    view = bar._viewport.parentWidget()
    bar.actions_by_name['actual'].trigger()
    qapp.processEvents()
    horizontal, vertical = view.horizontalScrollBar(), view.verticalScrollBar()
    horizontal.setValue(horizontal.maximum() // 2)
    vertical.setValue(vertical.maximum() // 2)
    start = horizontal.value(), vertical.value()
    scene = view.scene() if callable(view.scene) else view.scene
    count = len(scene.items())
    try:
        scroll(bar._viewport, QPoint(23, -31), modifiers=modifiers)
        assert bar._scale() == pytest.approx(1)
        assert horizontal.value() == start[0] - 23
        assert vertical.value() == start[1] + 31
        # Momentum and phase markers never fall through to legacy zoom handlers.
        scroll(bar._viewport, QPoint(0, -9), Qt.ScrollPhase.ScrollMomentum)
        scroll(bar._viewport, QPoint(), Qt.ScrollPhase.ScrollEnd)
        assert bar._scale() == pytest.approx(1)
        assert len(scene.items()) == count
        anchor = view.mapToScene(150, 150)
        pinch(bar._viewport, 0, Qt.NativeGestureType.BeginNativeGesture)
        pinch(bar._viewport, .1)
        assert bar._scale() == pytest.approx(1.1)
        anchored = view.mapToScene(150, 150)
        assert abs(anchored.x() - anchor.x()) < 2
        assert abs(anchored.y() - anchor.y()) < 2
        pinch(bar._viewport, -.1)
        assert bar._scale() == pytest.approx(.99)
        pinch(bar._viewport, 0, Qt.NativeGestureType.EndNativeGesture)
        assert len(scene.items()) == count
        np.testing.assert_array_equal(image, original)
    finally:
        dialog.close()
        qapp.processEvents()


def test_scroll_area_pan_and_existing_pinch_callbacks(qapp):
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    area = QScrollArea(dialog)
    content = QLabel('Image')
    content.resize(1600, 1200)
    area.setWidget(content)
    layout.addWidget(area)
    state = [1.0]
    bar = PreviewZoomBar(
        dialog, area.viewport(),
        zoom_in=lambda: state.__setitem__(0, state[0] * 1.25),
        zoom_out=lambda: state.__setitem__(0, state[0] / 1.25),
        actual=lambda: None, fit=lambda: None, scale=lambda: state[0],
    )
    layout.addWidget(bar)
    dialog.resize(500, 400)
    dialog.show()
    QTest.qWait(30)
    try:
        bar._fit_mode = True
        area.horizontalScrollBar().setValue(200)
        area.verticalScrollBar().setValue(200)
        scroll(content, QPoint(-10, -20))
        assert area.horizontalScrollBar().value() == 210
        assert area.verticalScrollBar().value() == 220
        assert bar._fit_mode
        assert state == [1.0]
        # Phase-only trackpad events use angle deltas; natural-scroll deltas
        # are already signed and must not be inverted a second time.
        position = area.verticalScrollBar().value()
        scroll(area.viewport(), QPoint(), angle=QPoint(0, 120), inverted=True)
        assert area.verticalScrollBar().value() < position
        assert state == [1.0]
        pinch(area.viewport(), .25)
        assert state == [1.25]
        assert not bar._fit_mode
        bar.buttons_by_name['in'].setEnabled(False)
        pinch(area.viewport(), .25)
        assert state == [1.25]
        pinch(area.viewport(), float('nan'))
        pinch(area.viewport(), -1)
        assert state == [1.25]
    finally:
        dialog.close()


@pytest.mark.parametrize('module_name,class_name', [
    ('satchroma_tool', '_SplitPreviewWidget'),
    ('layers_dock', '_PreviewCanvas'),
    ('astrospike_python', 'CanvasPreview'),
    ('stacking_suite', 'SplitPreviewWidget'),
])
def test_custom_canvas_navigation(qapp, module_name, class_name):
    canvas = getattr(importlib.import_module('setiastro.saspro.' + module_name), class_name)()
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    layout.addWidget(canvas)
    scale = (lambda: canvas.scale) if module_name == 'astrospike_python' else (lambda: canvas._zoom)
    bar = PreviewZoomBar(dialog, canvas, zoom_in=lambda: canvas.zoom_by(1.25),
                         zoom_out=lambda: canvas.zoom_by(.8), actual=lambda: None,
                         fit=lambda: None, scale=scale)
    layout.addWidget(bar)
    dialog.show()
    QTest.qWait(30)
    before = scale()
    try:
        scroll(canvas, QPoint(17, -21))
        assert scale() == before
        if module_name == 'astrospike_python':
            assert (canvas.offset_x, canvas.offset_y) == (17, -21)
        else:
            assert canvas._offset == QPoint(17, -21)
        pinch(canvas, .1)
        assert scale() == pytest.approx(before * 1.1)
    finally:
        dialog.close()


def test_main_image_navigation(qapp):
    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.subwindow import ImageSubWindow
    image = np.full((900, 1600), .3, dtype=np.float32)
    view = ImageSubWindow(ImageDocument(image))
    view.resize(700, 500)
    view.show()
    QTest.qWait(100)
    view._zoom_at_anchor(1 / view.scale)
    qapp.processEvents()
    h, v = view.scroll.horizontalScrollBar(), view.scroll.verticalScrollBar()
    h.setValue(h.maximum() // 2)
    v.setValue(v.maximum() // 2)
    initial = h.value(), v.value()
    try:
        scroll(view.scroll.viewport(), QPoint(19, -27))
        assert view.scale == pytest.approx(1)
        assert (h.value(), v.value()) == (initial[0] - 19, initial[1] + 27)
        pinch(view, .1)
        assert view.scale == pytest.approx(1.05)
        np.testing.assert_array_equal(image, np.full_like(image, .3))
    finally:
        view.close()


@pytest.mark.parametrize('module_name,class_name', [
    ('isophote', '_SyncedView'), ('cosmetic_correction', '_PreviewPane'),
    ('widgets.graphics_views', 'ZoomableGraphicsView'),
])
def test_standalone_image_views(qapp, module_name, class_name):
    from PyQt6.QtGui import QPixmap
    view = getattr(importlib.import_module('setiastro.saspro.' + module_name), class_name)()
    if module_name == 'isophote':
        view.setSceneImage(QPixmap(1600, 900), (900, 1600))
    elif module_name == 'cosmetic_correction':
        view.set_image(np.full((900, 1600), .3, dtype=np.float32))
    else:
        from PyQt6.QtWidgets import QGraphicsScene
        scene = QGraphicsScene(view)
        scene.addPixmap(QPixmap(1600, 900))
        view.setScene(scene)
    view.resize(700, 500)
    view.show()
    QTest.qWait(30)
    scale = view.transform().m11()
    try:
        scroll(view.viewport(), QPoint(17, -21))
        assert view.transform().m11() == pytest.approx(scale)
        pinch(view.viewport(), .1)
        assert view.transform().m11() == pytest.approx(scale * 1.1)
    finally:
        view.close()


@pytest.mark.parametrize('kind', ['disk', 'projection'])
def test_planet_preview_pan_keeps_geometry_and_pixels(qapp, kind):
    from setiastro.saspro.planetprojection import (
        PlanetDiskAdjustDialog, PlanetProjectionPreviewDialog,
    )
    image = np.full((300, 400, 3), .3, dtype=np.float32)
    if kind == 'disk':
        dialog = PlanetDiskAdjustDialog(None, image, 200, 150, 80)
    else:
        dialog = PlanetProjectionPreviewDialog()
        dialog.set_frame_u8((image * 255).astype(np.uint8))
    dialog.show()
    QTest.qWait(50)
    bar = dialog.zoom_bar
    try:
        bar.actions_by_name['actual'].trigger()
        bar.actions_by_name['in'].trigger()
        initial = bar._scale()
        source_center = (dialog.cx, dialog.cy, dialog.r) if kind == 'disk' else None
        scroll(dialog.preview, QPoint(21, -15))
        assert bar._scale() == pytest.approx(initial)
        if kind == 'disk':
            assert (dialog.cx, dialog.cy, dialog.r) == source_center
        np.testing.assert_array_equal(image, np.full_like(image, .3))
        pinch(dialog.preview, .1)
        assert bar._scale() > initial
    finally:
        dialog.close()


@pytest.mark.parametrize('phase', [Qt.ScrollPhase.ScrollBegin, Qt.ScrollPhase.ScrollUpdate,
                                  Qt.ScrollPhase.ScrollMomentum, Qt.ScrollPhase.ScrollEnd])
def test_phase_events_never_zoom_at_scroll_boundary(qapp, phase):
    from setiastro.saspro.widgets.preview_gestures import pan_touchpad
    area = QScrollArea()
    area.resize(300, 200)
    area.show()
    QTest.qWait(20)
    event = QWheelEvent(QPointF(30, 30), QPointF(30, 30), QPoint(), QPoint(),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        phase, False)
    try:
        assert pan_touchpad(area.viewport(), event)
        assert event.isAccepted()
    finally:
        area.close()


@pytest.mark.parametrize('modifiers', [Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier])
def test_touchpad_device_with_only_angle_delta_still_pans(qapp, modifiers):
    from PyQt6.QtGui import QInputDevice
    from setiastro.saspro.widgets.preview_gestures import pan_touchpad
    device = QPointingDevice('QA touchpad', 123, QInputDevice.DeviceType.TouchPad,
                             QPointingDevice.PointerType.Finger,
                             QInputDevice.Capability.Position, 2, 0)
    area = QScrollArea()
    area.setWidget(QLabel('QA image'))
    area.widget().setFixedSize(2000, 1600)
    area.resize(400, 300)
    area.show()
    QTest.qWait(20)
    area.verticalScrollBar().setValue(300)
    event = QWheelEvent(QPointF(30, 30), QPointF(30, 30), QPoint(), QPoint(0, 120),
                        Qt.MouseButton.NoButton, modifiers,
                        Qt.ScrollPhase.NoScrollPhase, False, device=device)
    try:
        assert pan_touchpad(area.viewport(), event)
        assert area.verticalScrollBar().value() < 300
    finally:
        area.close()


@pytest.mark.parametrize('module_name,class_name', [
    ('isophote', '_SyncedView'), ('cosmetic_correction', '_PreviewPane'),
])
def test_empty_mouse_wheel_does_not_zoom_standalone_view(qapp, module_name, class_name):
    from PyQt6.QtGui import QPixmap
    view = getattr(importlib.import_module('setiastro.saspro.' + module_name), class_name)()
    if module_name == 'isophote':
        view.setSceneImage(QPixmap(1600, 900), (900, 1600))
    else:
        view.set_image(np.full((900, 1600), .3, dtype=np.float32))
    view.show()
    QTest.qWait(20)
    scale = view.transform().m11()
    try:
        scroll(view.viewport(), QPoint(), phase=Qt.ScrollPhase.NoScrollPhase)
        assert view.transform().m11() == pytest.approx(scale)
    finally:
        view.close()


def test_cocoa_mouse_pixel_delta_does_not_preempt_wheel_zoom(qapp, monkeypatch):
    from types import SimpleNamespace
    from setiastro.saspro.widgets import preview_gestures
    from setiastro.saspro.widgets.graphics_views import ZoomableGraphicsView

    monkeypatch.setattr(preview_gestures, 'sys', SimpleNamespace(platform='darwin'))
    view = ZoomableGraphicsView()
    try:
        scroll(view.viewport(), QPoint(0, 20), Qt.ScrollPhase.NoScrollPhase,
               Qt.KeyboardModifier.ControlModifier, QPoint(0, 120))
        assert view.transform().m11() > 1
    finally:
        view.close()


def middle_drag(widget, start, end):
    middle = Qt.MouseButton.MiddleButton
    for kind, position, button, buttons in (
        (QEvent.Type.MouseButtonPress, start, middle, middle),
        (QEvent.Type.MouseMove, end, Qt.MouseButton.NoButton, middle),
        (QEvent.Type.MouseButtonRelease, end, middle, Qt.MouseButton.NoButton),
    ):
        QApplication.sendEvent(widget, QMouseEvent(
            kind, QPointF(position), QPointF(widget.mapToGlobal(position)),
            button, buttons, Qt.KeyboardModifier.NoModifier,
        ))


def send_drag_event(widget, kind, screen_position, button, buttons, modifiers):
    QApplication.sendEvent(widget, QMouseEvent(
        kind, QPointF(widget.mapFromGlobal(screen_position)), QPointF(screen_position),
        button, buttons, modifiers,
    ))


def assert_pan_tracks_pointer(area, receiver, button, modifiers):
    horizontal, vertical = area.horizontalScrollBar(), area.verticalScrollBar()
    horizontal.setValue(horizontal.maximum() // 2)
    vertical.setValue(vertical.maximum() // 2)
    initial = QPoint(horizontal.value(), vertical.value())
    assert initial.x() > 40 and initial.y() > 40
    start = area.viewport().mapToGlobal(area.viewport().rect().center())
    no_button = Qt.MouseButton.NoButton
    send_drag_event(receiver, QEvent.Type.MouseButtonPress, start, button, button, modifiers)
    for offset in (QPoint(15, 11), QPoint(30, 22), QPoint(30, 22), QPoint(8, -9)):
        send_drag_event(receiver, QEvent.Type.MouseMove, start + offset, no_button, button,
                        modifiers)
        assert QPoint(horizontal.value(), vertical.value()) == initial - offset
    # Releasing the keyboard modifier before the mouse must also end the drag.
    send_drag_event(receiver, QEvent.Type.MouseButtonRelease, start + offset, button, no_button,
                    Qt.KeyboardModifier.NoModifier)
    send_drag_event(receiver, QEvent.Type.MouseMove, start, no_button, no_button,
                    Qt.KeyboardModifier.NoModifier)
    assert QPoint(horizontal.value(), vertical.value()) == initial - offset


@pytest.mark.parametrize('button,modifiers', [
    (Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier),
    (Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier),
], ids=['middle', 'primary-left'])
def test_adbe_drag_tracks_the_pointer_after_the_label_scrolls(qapp, button, modifiers):
    from setiastro.saspro.abe import ABEDialog
    from setiastro.saspro.doc_manager import ImageDocument
    from conftest import wait_until

    dialog = ABEDialog(None, ImageDocument(np.full((1000, 1600), .3, dtype=np.float32)))
    dialog.resize(1000, 650)
    dialog.show()
    try:
        wait_until(lambda: dialog._preview_qimg is not None)
        dialog.zoom_bar.actions_by_name['actual'].trigger()
        assert_pan_tracks_pointer(dialog.preview_scroll, dialog.preview_label, button, modifiers)
        assert dialog.zoom_bar._scale() == pytest.approx(1)
        assert dialog._drawing_poly is None
        assert not dialog._polygons and not dialog._manual_points
    finally:
        dialog.close()


def test_background_neutralization_pan_preserves_the_drawn_box(qapp):
    from setiastro.saspro.backgroundneutral import BackgroundNeutralizationDialog
    from setiastro.saspro.doc_manager import ImageDocument

    image = np.full((1000, 1600, 3), .3, dtype=np.float32)
    dialog = BackgroundNeutralizationDialog(None, ImageDocument(image))
    dialog.show()
    try:
        dialog.zoom_bar.actions_by_name['actual'].trigger()
        view = dialog.graphics_view
        viewport = view.viewport()
        start = viewport.mapToGlobal(viewport.rect().center())
        end = start + QPoint(40, 35)
        left, no_button = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        plain, primary = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier

        assert_pan_tracks_pointer(view, viewport, left, primary)
        assert dialog.selection_item is None
        send_drag_event(viewport, QEvent.Type.MouseButtonPress, start, left, left, plain)
        send_drag_event(viewport, QEvent.Type.MouseMove, end, no_button, left, plain)
        send_drag_event(viewport, QEvent.Type.MouseButtonRelease, end, left, no_button, plain)
        selection = dialog.selection_item
        assert selection is not None
        expected = dialog.current_rect_scene
        assert (expected.width(), expected.height()) == (40, 35)
        assert_pan_tracks_pointer(view, viewport, left, primary)
        assert_pan_tracks_pointer(view, viewport, Qt.MouseButton.MiddleButton, plain)
        assert dialog.selection_item is selection
        assert dialog.current_rect_scene == expected
        assert not dialog.drawing
    finally:
        dialog.close()


def test_survey_gradient_pan_tracks_the_pointer_without_drawing(qapp):
    from setiastro.saspro.survey_gradient import _PreviewPane

    pane = _PreviewPane(drawable=True)
    pane.resize(850, 600)
    pane.show()
    try:
        pane.fit_mode = False
        pane.set_image(np.full((1000, 1600, 3), 77, dtype=np.uint8), img_hw=(1000, 1600))
        assert_pan_tracks_pointer(pane, pane.label, Qt.MouseButton.MiddleButton,
                                  Qt.KeyboardModifier.NoModifier)
        assert_pan_tracks_pointer(pane, pane.label, Qt.MouseButton.LeftButton,
                                  Qt.KeyboardModifier.ControlModifier)
        assert not pane.polygons and pane.pending is None
        h, v = pane.horizontalScrollBar(), pane.verticalScrollBar()
        start = (h.value(), v.value())
        scroll(pane.label, QPoint(-12, -19), angle=QPoint(0, -120))
        assert pane.scale == pytest.approx(1)
        assert (h.value(), v.value()) == (start[0] + 12, start[1] + 19)
        pinch(pane.viewport(), .1)
        assert pane.scale == pytest.approx(1.1)
    finally:
        pane.close()


def test_history_image_preview_left_drag_tracks_the_pointer(qapp):
    from setiastro.saspro.history_explorer import HistoryImagePreview

    image = np.full((1000, 1600, 3), .3, dtype=np.float32)
    preview = HistoryImagePreview(image, {}, None)
    preview.resize(850, 600)
    preview.show()
    try:
        preview.zoom_bar.actions_by_name['actual'].trigger()
        assert_pan_tracks_pointer(preview.scroll, preview.label, Qt.MouseButton.LeftButton,
                                  Qt.KeyboardModifier.NoModifier)
    finally:
        preview.close()


def test_frequency_middle_drag_keeps_both_previews_linked(qapp):
    from setiastro.saspro.frequency_separation import FrequencySeperationTab

    dialog = FrequencySeperationTab()
    image = np.zeros((300, 1600, 3), dtype=np.float32)
    dialog.image = image
    dialog.low_freq_image = image.copy()
    dialog.high_freq_image = image.copy()
    dialog._update_previews()
    dialog.show()
    QTest.qWait(50)
    try:
        dialog.zoom_bar.actions_by_name['actual'].trigger()
        low, high = dialog.scrollLF, dialog.scrollHF
        for area in (low, high):
            area.horizontalScrollBar().setValue(120)
        pane = low.viewport()
        start = pane.rect().center()
        middle_drag(pane, start, start + QPoint(40, 0))
        assert low.horizontalScrollBar().value() == 80
        assert high.horizontalScrollBar().value() == 80
        assert dialog.zoom_bar._scale() == pytest.approx(1)
    finally:
        dialog.close()


def test_image_peeker_preserves_fine_wheel_steps(qapp):
    from PyQt6.QtGui import QImage
    from setiastro.saspro.image_peeker_pro import PreviewPane

    pane = PreviewPane()
    image = QImage(1600, 1000, QImage.Format.Format_RGB888)
    image.fill(0)
    pane.load_qimage(image)
    pane.resize(750, 550)
    pane.show()
    QTest.qWait(30)
    try:
        for modifiers, expected in (
            (Qt.KeyboardModifier.NoModifier, 1.18),
            (Qt.KeyboardModifier.ShiftModifier, 1.05),
            (Qt.KeyboardModifier.ControlModifier, 1.05),
        ):
            pane.zoom_bar.actions_by_name['actual'].trigger()
            scroll(pane.scroll_area.viewport(), QPoint(),
                   Qt.ScrollPhase.NoScrollPhase, modifiers, QPoint(0, 120))
            assert pane.zoom_factor == pytest.approx(expected)
    finally:
        pane.close()


def test_image_peeker_surface_toggle_preserves_exact_zoom(qapp, monkeypatch):
    from PyQt6.QtGui import QPixmap
    from setiastro.saspro import image_peeker_pro

    heatmap = np.full((300, 700, 3), 0.3, dtype=np.float32)
    tick_view = np.full_like(heatmap, 0.7)
    monkeypatch.setattr(image_peeker_pro, '_axis_tick_overlay', lambda *args, **kw: tick_view)
    monkeypatch.setattr(image_peeker_pro.SurfaceDialog, '_make_colorbar',
                        lambda *args: QPixmap())
    dialog = image_peeker_pro.SurfaceDialog('Surface', heatmap, 0, 1,
                                            base_image=heatmap, ticks={})
    dialog.show()
    QTest.qWait(20)
    try:
        pane = dialog._view
        pane.zoom_bar.actions_by_name['actual'].trigger()
        scroll(pane.scroll_area.viewport(), QPoint(), Qt.ScrollPhase.NoScrollPhase,
               angle=QPoint(0, 120))
        scroll(pane.scroll_area.viewport(), QPoint(), Qt.ScrollPhase.NoScrollPhase,
               Qt.KeyboardModifier.ShiftModifier, QPoint(0, 120))
        expected = 1.18 * 1.05
        for array in (tick_view, heatmap):
            dialog._btn_toggle.click()
            QTest.qWait(20)
            assert pane.zoom_factor == pytest.approx(expected)
            np.testing.assert_array_equal(pane._image_array, array)
    finally:
        dialog.close()


def test_supernova_shift_wheel_does_not_zoom(qapp):
    from setiastro.saspro.supernovaasteroidhunter import ResultsDialog

    dialog = ResultsDialog({})
    dialog.view.set_image(np.full((900, 1600, 3), 100, np.uint8))
    dialog.show()
    QTest.qWait(30)
    try:
        bar = dialog.zoom_bar
        bar.actions_by_name['fit'].trigger()
        fitted = bar._scale()
        scroll(bar._viewport, QPoint(), Qt.ScrollPhase.NoScrollPhase,
               Qt.KeyboardModifier.ShiftModifier, QPoint(0, 120))
        assert bar._fit_mode
        assert bar._scale() == fitted
        bar.actions_by_name['actual'].trigger()
        scroll(bar._viewport, QPoint(), Qt.ScrollPhase.NoScrollPhase,
               Qt.KeyboardModifier.ShiftModifier, QPoint(0, 120))
        assert bar._scale() == pytest.approx(1)
        scroll(bar._viewport, QPoint(), Qt.ScrollPhase.NoScrollPhase,
               angle=QPoint(0, 120))
        assert bar._scale() == pytest.approx(1.25)
    finally:
        dialog.close()


def test_additive_pinch_never_reverses_during_one_event(qapp):
    from setiastro.saspro.image_peeker_pro import PreviewPane

    pane = PreviewPane()
    pane.show()
    try:
        pane._set_preview_zoom(.02)
        pinch(pane.zoom_bar._viewport, .21)
        assert pane.zoom_factor == pytest.approx(.12)
        pinch(pane.zoom_bar._viewport, .21)
        assert pane.zoom_factor == pytest.approx(.22)
    finally:
        pane.close()


def test_projection_wheel_keeps_original_step_per_event(qapp):
    from setiastro.saspro.planetprojection import PlanetProjectionPreviewDialog

    dialog = PlanetProjectionPreviewDialog()
    dialog.set_frame_u8(np.full((300, 1600, 3), 100, np.uint8))
    dialog.show()
    QTest.qWait(30)
    try:
        bar = dialog.zoom_bar
        bar.actions_by_name['actual'].trigger()
        step = 2 ** (6 / 50)
        for delta, expected in ((60, step), (240, step ** 2), (-240, step)):
            scroll(bar._viewport, QPoint(), Qt.ScrollPhase.NoScrollPhase,
                   angle=QPoint(0, delta))
            assert bar._scale() == pytest.approx(expected)
        dialog._set_image_zoom(15.5)
        scroll(bar._viewport, QPoint(), Qt.ScrollPhase.NoScrollPhase,
               angle=QPoint(0, 120))
        assert dialog._content_zoom == pytest.approx(16)
    finally:
        dialog.close()


def test_layers_preview_retains_native_pan_on_resize(qapp):
    from PyQt6.QtGui import QPixmap
    from setiastro.saspro.layers_dock import LayersPreviewWindow

    dialog = LayersPreviewWindow()
    image = QPixmap(1600, 850)
    image.fill(Qt.GlobalColor.black)
    dialog.canvas.set_images(image, image)
    dialog.show()
    QTest.qWait(20)
    try:
        canvas = dialog.canvas
        initial = QPoint(canvas._offset)
        start = canvas.rect().center()
        middle_drag(canvas, start, start + QPoint(54, 25))
        panned = QPoint(canvas._offset)
        assert panned - initial == QPoint(54, 25)
        dialog.resize(dialog.width() + 100, dialog.height() + 70)
        QTest.qWait(20)
        assert canvas._offset == panned
    finally:
        dialog.close()


def test_graphics_view_shift_wheel_leaves_fit_tracking_active(qapp):
    from PyQt6.QtWidgets import QGraphicsScene
    from setiastro.saspro.widgets.graphics_views import ZoomableGraphicsView

    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    scene = QGraphicsScene(dialog)
    item = scene.addRect(0, 0, 1500, 800)
    view = ZoomableGraphicsView(scene, dialog)
    layout.addWidget(view)
    bar = PreviewZoomBar(dialog, view.viewport(),
                         zoom_in=view.zoom_in, zoom_out=view.zoom_out,
                         actual=view.reset_zoom, fit=lambda: view.fit_to_item(item),
                         scale=lambda: view.zoom_level)
    layout.addWidget(bar)
    dialog.resize(640, 480)
    dialog.show()
    QTest.qWait(20)
    try:
        start = view.zoom_level
        scroll(view.viewport(), QPoint(), Qt.ScrollPhase.NoScrollPhase,
               Qt.KeyboardModifier.ShiftModifier, QPoint(0, 120))
        assert view.zoom_level == pytest.approx(start)
        dialog.resize(800, 600)
        QTest.qWait(20)
        assert view.zoom_level > start
    finally:
        dialog.close()


def test_image_compare_reuses_one_zoom_bar_when_changing_images(qapp):
    from types import SimpleNamespace

    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.image_compare import ImageCompareWindow

    parent = QWidget()
    image = np.full((800, 1400), .3, dtype=np.float32)
    docs = [ImageDocument(image), ImageDocument(image.copy())]
    parent.docman = SimpleNamespace(all_documents=lambda: docs)
    dialog = ImageCompareWindow(parent)
    dialog.show()
    QTest.qWait(20)
    try:
        bar = dialog.zoom_bar
        slider = dialog._slider
        assert 0 < slider.zoom < 1
        bar.actions_by_name['actual'].trigger()
        middle_drag(slider, slider.rect().center(), slider.rect().center() + QPoint(24, 13))
        dialog.btn_swap.click()
        assert dialog.zoom_bar is bar and dialog._slider is slider
        assert slider.zoom == pytest.approx(1)
        assert (slider.pan_x, slider.pan_y) == (24, 13)
        assert dialog.findChildren(PreviewZoomBar) == [bar]
        old_docs = docs[:]
        docs.clear()
        dialog._refresh_docs()
        assert dialog.zoom_bar is None
        docs.extend(old_docs)
        dialog._refresh_docs()
        QTest.qWait(20)
        assert dialog.findChildren(PreviewZoomBar) == [dialog.zoom_bar]
        assert 0 < dialog._slider.zoom < 1
    finally:
        dialog.close()
        parent.close()
