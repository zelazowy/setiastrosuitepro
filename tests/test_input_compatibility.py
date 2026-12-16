"""Navigation and sampling checks that run on both base and candidate."""
import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QNativeGestureEvent, QPointingDevice, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from conftest import wait_until
from test_hold_space import (ABEDialog, CLAHEDialogPro, ConvoDeconvoDialog,
                             CurvesDialogPro, StatisticalStretchDialog, focus, setup_tool)


def send_scroll(target, point, *, pixels=QPoint(), angle=QPoint(),
                phase=Qt.ScrollPhase.NoScrollPhase, mods=Qt.KeyboardModifier.NoModifier):
    event = QWheelEvent(QPointF(point), QPointF(target.mapToGlobal(point)), pixels, angle,
                        Qt.MouseButton.NoButton, mods, phase, False)
    QApplication.sendEvent(target, event)


def send_mouse(target, kind, global_pos, button, buttons):
    local = target.mapFromGlobal(global_pos)
    QApplication.sendEvent(target, QMouseEvent(kind, QPointF(local), QPointF(global_pos),
                                                button, buttons, Qt.KeyboardModifier.NoModifier))


@pytest.mark.parametrize("cls", [CurvesDialogPro, StatisticalStretchDialog, ABEDialog])
def test_scroll_and_drag_sequences(setup_tool, cls):
    tool, _, _ = setup_tool(cls)
    if cls is ABEDialog:
        wait_until(lambda: tool._preview_qimg is not None)
        view, surface = tool.preview_scroll, tool.preview_label
        zoom = lambda: tool._preview_scale
    elif cls is StatisticalStretchDialog:
        view = tool.preview_scroll
        surface = view.viewport()
        zoom = lambda: tool._preview_scale
    else:
        view, surface = tool.scroll, tool.scroll.viewport()
        zoom = lambda: tool._zoom
    focus(tool, view)
    pos = view.viewport().rect().center()
    for _ in range(10):
        send_scroll(view.viewport(), pos, angle=QPoint(0, 120))
    wheel_scale = zoom()

    # Upstream (since the unified zoom PR) pans on touchpad pixel deltas,
    # momentum included, and leaves the zoom alone.
    horizontal = view.horizontalScrollBar()
    horizontal.setValue(horizontal.maximum() // 2)
    for phase in (Qt.ScrollPhase.ScrollUpdate, Qt.ScrollPhase.ScrollUpdate,
                  Qt.ScrollPhase.ScrollMomentum):
        prev = horizontal.value()
        send_scroll(view.viewport(), pos, pixels=QPoint(3, -11), phase=phase)
        assert horizontal.value() < prev
        assert zoom() == wheel_scale
    scale = zoom()
    pinch = QNativeGestureEvent(Qt.NativeGestureType.ZoomNativeGesture,
                                QPointingDevice.primaryPointingDevice(), 2,
                                QPointF(pos), QPointF(pos),
                                QPointF(view.viewport().mapToGlobal(pos)), .12, QPointF())
    QApplication.sendEvent(view.viewport(), pinch)
    assert zoom() == scale  # Baseline on these scroll areas.

    horizontal = view.horizontalScrollBar()
    horizontal.setValue(horizontal.maximum() // 2)
    start = horizontal.value()
    assert start > 100
    point = view.viewport().mapToGlobal(pos)
    button = Qt.MouseButton.LeftButton if cls is CurvesDialogPro else Qt.MouseButton.MiddleButton
    send_mouse(surface, QEvent.Type.MouseButtonPress, point, button, button)
    offsets = []
    for dx in (13, 30, 48):
        send_mouse(surface, QEvent.Type.MouseMove, point + QPoint(dx, 0),
                   Qt.MouseButton.NoButton, button)
        offsets.append(start - horizontal.value())
    send_mouse(surface, QEvent.Type.MouseButtonRelease, point + QPoint(48, 0),
               button, Qt.MouseButton.NoButton)
    if cls is ABEDialog and offsets == [13, 17, 31]:
        pytest.xfail("Upstream ADBE measures drag deltas in the moving label")
    assert offsets == [13, 30, 48]


def test_convolution_sampling_across_tabs(setup_tool):
    tool, doc, _ = setup_tool(ConvoDeconvoDialog)
    tool._original_image = doc.image
    tool._refresh_display()
    focus(tool, tool.view)
    view = tool.view
    for index in range(tool.tabs.count()):
        tool.tabs.setCurrentIndex(index)
        QTest.qWait(20)
        assert view.isVisible()
        for source in (QPointF(400, 100), QPointF(455, 122), QPointF(470, 140)):
            point = view.mapFromScene(source)
            target = view.mapToScene(point)
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.ShiftModifier, point)
            assert view.ls_center == (target.x(), target.y())
            assert all(item.isVisible() for item in view.cross_items)


def test_clahe_divider_drag_through_several_moves(setup_tool):
    tool, _, _ = setup_tool(CLAHEDialogPro)
    wait_until(lambda: tool._pm_after is not None)
    tool.grp_mode.button(2).click()
    focus(tool, tool.view)
    view = tool.view
    size = tool.pix.pixmap().size()
    if not tool.btn_split_axis.isChecked():
        tool.btn_split_axis.click()
    tool.s_split.setValue(500)
    start = view.mapFromScene(QPointF(size.width() / 2, size.height() / 2))
    viewport = view.viewport()
    point = viewport.mapToGlobal(start)
    button = Qt.MouseButton.LeftButton
    send_mouse(viewport, QEvent.Type.MouseButtonPress, point, button, button)
    for dy in (8, 24, 40):
        send_mouse(viewport, QEvent.Type.MouseMove, point + QPoint(0, dy),
                   Qt.MouseButton.NoButton, button)
        expected = view.mapToScene(start + QPoint(0, dy)).y() / size.height()
        assert tool._split_frac == pytest.approx(expected)
    send_mouse(viewport, QEvent.Type.MouseButtonRelease, point + QPoint(0, 40),
               button, Qt.MouseButton.NoButton)
    assert not tool._drag_split


def test_adbe_sample_point_and_exclusion_surfaces(setup_tool):
    tool, _, _ = setup_tool(ABEDialog)
    wait_until(lambda: tool._preview_qimg is not None)
    label = tool.preview_label
    focus(tool, tool.preview_scroll)
    sample_mode = tool.cmb_sample_mode
    for index in range(sample_mode.count()):
        sample_mode.setCurrentIndex(index)
        if tool._manual_mode():
            break
    assert tool._manual_mode()
    center = label.rect().center()
    for delta in (-55, -10, 40):
        pos = center + QPoint(delta, 0)
        expected = tool._label_to_image_coords(QPointF(pos))
        assert expected is not None
        QTest.mouseClick(label, Qt.MouseButton.LeftButton, pos=pos)
        assert tool._manual_points[-1] == expected
    for index in range(sample_mode.count()):
        sample_mode.setCurrentIndex(index)
        if not tool._manual_mode():
            break
    assert not tool._manual_mode()
    point = label.mapToGlobal(center)
    button = Qt.MouseButton.LeftButton
    send_mouse(label, QEvent.Type.MouseButtonPress, point, button, button)
    for dx, dy in ((42, 0), (42, 25), (3, 25)):
        send_mouse(label, QEvent.Type.MouseMove, point + QPoint(dx, dy),
                   Qt.MouseButton.NoButton, button)
    send_mouse(label, QEvent.Type.MouseButtonRelease, point, button, Qt.MouseButton.NoButton)
    assert len(tool._polygons[-1]) >= 3
