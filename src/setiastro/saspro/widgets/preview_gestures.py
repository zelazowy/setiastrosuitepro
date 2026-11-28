"""Separate touchpad scrolling from native pinch zoom in image previews."""
import math

from PyQt6.QtCore import QEvent, QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QInputDevice, QPainter
from PyQt6.QtWidgets import QAbstractScrollArea, QGraphicsView, QLabel


class PannablePreviewLabel(QLabel):
    """Pan a display pixmap without changing projection/image parameters."""
    panChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pan_offset = QPoint()

    def pan_by(self, delta):
        self.pan_offset += delta
        self.panChanged.emit()
        self.update()

    def reset_pan(self):
        self.pan_offset = QPoint()
        self.panChanged.emit()
        self.update()

    def paintEvent(self, event):
        pixmap = self.pixmap()
        if self.pan_offset.isNull() or pixmap is None or pixmap.isNull():
            return super().paintEvent(event)
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().window())
        ratio = pixmap.devicePixelRatio()
        origin = QPoint(round((self.width() - pixmap.width() / ratio) / 2),
                        round((self.height() - pixmap.height() / ratio) / 2))
        painter.drawPixmap(origin + self.pan_offset, pixmap)


def _scroll_area(widget):
    while widget is not None:
        if isinstance(widget, QAbstractScrollArea):
            return widget
        widget = widget.parentWidget()
    return None


def pan_touchpad(widget, event):
    """Handle two-finger scrolling without invoking any zoom handlers."""
    device = event.device()
    touchpad = (not event.pixelDelta().isNull()
                or event.phase() != Qt.ScrollPhase.NoScrollPhase
                or (device is not None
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


def view_native_gesture(view, event, zoom_by):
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


def handle_preview_gesture(bar, obj, event):
    """Consume touchpad navigation before legacy wheel handlers can zoom."""
    if event.type() == QEvent.Type.Wheel:
        if not pan_touchpad(obj, event):
            return False
        bar._activate()
        if callable(getattr(obj, 'pan_by', None)) and not event.pixelDelta().isNull():
            bar._fit_mode = False
        # Even at a boundary, do not propagate the gesture to a parent that
        # interprets wheel events as zoom. Deltas already reflect natural scroll.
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
            area = _scroll_area(obj)
            anchor = obj.mapTo(area.viewport(), event.position().toPoint()) if (
                isinstance(area, QGraphicsView)) else None
            before = area.mapToScene(anchor) if anchor is not None else None
            bar._run(lambda: bar._pinch_zoom(factor), False)
            if before is not None:
                shift = area.mapFromScene(before) - anchor
                horizontal, vertical = area.horizontalScrollBar(), area.verticalScrollBar()
                horizontal.setValue(horizontal.value() + shift.x())
                vertical.setValue(vertical.value() + shift.y())
        else:
            # Keep existing rendering/resolution transitions and zoom limits.
            # Renderers without a continuous adapter use their normal buttons.
            pending = getattr(bar, '_pinch_pending', 1.0) * factor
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
