"""Separate touchpad scrolling from native pinch zoom in image previews."""
import math
import sys

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QInputDevice
from PyQt6.QtWidgets import QAbstractScrollArea, QGraphicsView


def _scroll_area(widget):
    while widget is not None:
        if isinstance(widget, QAbstractScrollArea):
            return widget
        widget = widget.parentWidget()
    return None


def pan_touchpad(widget, event):
    """Handle two-finger scrolling without invoking any zoom handlers."""
    # Cocoa supplies pixel deltas even for discrete mouse wheels. Precise
    # scrolling is marked as system-synthesized, with phases when available.
    if (sys.platform == 'darwin'
            and event.phase() == Qt.ScrollPhase.NoScrollPhase
            and event.source() == Qt.MouseEventSource.MouseEventNotSynthesized
            and not event.pixelDelta().isNull()):
        return False
    device = event.device()
    phased = event.phase() != Qt.ScrollPhase.NoScrollPhase
    pixels = not event.pixelDelta().isNull()
    if sys.platform == 'darwin' and pixels:
        # Cocoa also supplies pixel deltas for discrete wheels. Use scroll
        # phases to distinguish a continuous gesture from those wheel ticks.
        touchpad = phased or event.angleDelta().isNull()
    else:
        touchpad = (phased or pixels or (device is not None
                    and device.type() == QInputDevice.DeviceType.TouchPad))
    if not touchpad:
        return False
    delta = event.pixelDelta()
    canvas = widget
    while canvas is not None and not isinstance(canvas, QAbstractScrollArea):
        if callable(getattr(canvas, 'pan_by', None)):
            if delta.isNull():
                delta = event.angleDelta() / 8
            if not delta.isNull():
                canvas.pan_by(delta)
            event.accept()
            return True
        canvas = canvas.parentWidget()
    area = _scroll_area(widget)
    if area is not None:
        for axis, scrollbar in (('x', area.horizontalScrollBar()),
                                ('y', area.verticalScrollBar())):
            amount = getattr(delta, axis)()
            if delta.isNull():
                amount = (getattr(event.angleDelta(), axis)() / 120
                          * scrollbar.singleStep() * 3)
            scrollbar.setValue(scrollbar.value() - round(amount))
    event.accept()
    return True


def view_native_gesture(event, zoom_by):
    """Native pinch support for image views without shared toolbar controls."""
    if event.type() != QEvent.Type.NativeGesture:
        return False
    kind = event.gestureType()
    if kind == Qt.NativeGestureType.ZoomNativeGesture:
        value = event.value()
        if math.isfinite(value) and value > -1 and value != 0:
            zoom_by(max(.1, min(10.0, 1.0 + value)))
    elif kind not in (Qt.NativeGestureType.BeginNativeGesture,
                      Qt.NativeGestureType.EndNativeGesture):
        return False
    event.accept()
    return True


def _zoom_at_pointer(obj, event, zoom):
    view = _scroll_area(obj)
    if not isinstance(view, QGraphicsView):
        zoom()
        return
    anchor = view.viewport().mapFromGlobal(obj.mapToGlobal(event.position().toPoint()))
    before = view.mapToScene(anchor)
    zoom()
    shift = view.mapFromScene(before) - anchor
    horizontal = view.horizontalScrollBar()
    vertical = view.verticalScrollBar()
    horizontal.setValue(horizontal.value() + shift.x())
    vertical.setValue(vertical.value() + shift.y())


def handle_preview_gesture(bar, obj, event):
    """Route wheel and touchpad input for a shared preview."""
    if event.type() == QEvent.Type.Wheel:
        if pan_touchpad(obj, event):
            bar._activate()
            if callable(getattr(obj, 'pan_by', None)) and not event.pixelDelta().isNull():
                bar._fit_mode = False
        else:
            delta = event.angleDelta().y()
            if delta:
                bar.refresh()
                action = bar.actions_by_name['in' if delta > 0 else 'out']
                if action.isEnabled():
                    if len(bar._viewports) == 1:
                        _zoom_at_pointer(obj, event, action.trigger)
                    else:
                        action.trigger()
        event.accept()
        return True
    if event.type() != QEvent.Type.NativeGesture:
        return False
    kind = event.gestureType()
    if kind in (Qt.NativeGestureType.BeginNativeGesture,
                Qt.NativeGestureType.EndNativeGesture):
        bar._pinch_pending = 1.0
    elif kind == Qt.NativeGestureType.ZoomNativeGesture:
        value = event.value()
        if not math.isfinite(value) or value == 0 or value <= -1:
            event.accept()
            return True
        factor = max(.1, min(10.0, 1.0 + value))
        bar.refresh()
        action = bar.actions_by_name['in' if factor > 1 else 'out']
        if not action.isEnabled():
            event.accept()
            return True
        if bar._pinch_zoom is None and len(bar._viewports) == 1:
            target = obj.parentWidget() if isinstance(obj.parentWidget(), QGraphicsView) else obj
            if callable(getattr(target, 'zoom_by', None)):
                bar._pinch_zoom = target.zoom_by
        if bar._pinch_zoom is not None:
            _zoom_at_pointer(obj, event,
                             lambda: bar._run(lambda: bar._pinch_zoom(factor), False))
        else:
            # Keep existing rendering/resolution transitions and zoom limits.
            # Renderers without a continuous adapter use their normal buttons.
            pending = bar._pinch_pending * factor
            for _ in range(16):
                name = 'in' if pending >= 1.2 else 'out' if pending <= 1 / 1.2 else None
                if name is None:
                    break
                previous = bar._scale()
                bar.actions_by_name[name].trigger()
                ratio = bar._scale() / previous if previous > 0 else 1
                if ratio == 1:
                    pending = 1.0
                    break
                pending /= ratio
            bar._pinch_pending = pending
        bar.refresh()
    else:
        return False
    event.accept()
    return True
