# src/setiastro/saspro/widgets/result_preview.py
"""An image pane that shows a tool's result before it is applied.

The tool hands over a function that returns (before, after), or (None, after)
when there is nothing to compare with. It runs in a thread, both sides go
through one display stretch, and the pane compares them (BeforeAfterCompare) with the usual zoom bar under the image. Requests made
while one is running are merged: only the newest is worked on next.
"""
from __future__ import annotations

import numpy as np
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel,
    QVBoxLayout, QWidget,
)

from setiastro.saspro.thread_keeper import start_owned_thread
from .before_after import BeforeAfterCompare, apply_display_stretch, display_stretch_params
from .hold_preview import compare_hint
from .preview_zoom import PreviewZoomBar, zoom_step
from .theme_colors import soft_text

_ZOOM_MIN, _ZOOM_MAX = 0.02, 32.0


class _View(QGraphicsView):
    """Wheel zooms about the cursor, drag pans, Fit follows the window."""

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setMinimumSize(320, 240)
        self.setBackgroundBrush(QColor(24, 24, 24))      # around the image, in every theme

    def zoom(self) -> float:
        return float(self.transform().m11())

    def zoom_by(self, factor: float, *, at_mouse: bool = False):
        now = self.zoom()
        if now <= 0:
            return
        new = zoom_step(now, float(factor), _ZOOM_MIN, _ZOOM_MAX)
        anchor = self.transformationAnchor()
        if not at_mouse:
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.scale(new / now, new / now)
        self.setTransformationAnchor(anchor)

    def fit(self):
        rect = self.scene().sceneRect()
        if not rect.isEmpty():
            self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, ev):
        dy = ev.angleDelta().y()
        if dy == 0:
            ev.ignore()
            return
        self.zoom_by(1.25 if dy > 0 else 0.8, at_mouse=True)
        ev.accept()


def _to_qimage(img: np.ndarray) -> QImage:
    a = np.asarray(img, dtype=np.float32)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, axis=2)
    a8 = np.ascontiguousarray((np.clip(np.nan_to_num(a), 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8))
    h, w = a8.shape[:2]
    return QImage(a8.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


class _Worker(QThread):
    ready = pyqtSignal(object, object)       # before, after (QImage)
    failed = pyqtSignal(str)

    def __init__(self, compute, stretch: bool, linked: bool):
        super().__init__()
        self._compute, self._stretch, self._linked = compute, stretch, linked

    def run(self):
        try:
            before, after = self._compute()
            self._compute = None
            if self._stretch:
                params = display_stretch_params(after if before is None else before, linked=self._linked)
                before = None if before is None else apply_display_stretch(before, params)
                after = apply_display_stretch(after, params)
            images = None if before is None else _to_qimage(before), _to_qimage(after)
        except Exception as e:
            self.failed.emit(str(e))
            return
        self.ready.emit(*images)


class ResultPreview(QWidget):
    """Create it, put it in a layout, then call request() whenever a setting changes."""

    ready = pyqtSignal()          # the image now shows the newest request
    failed = pyqtSignal(str)

    def __init__(self, host: QWidget, *, settings_key: str, comparing: bool = True, linked: bool = True):
        """comparing=False: there is no image before (a combination), so no comparison controls.
        linked: one stretch for all channels, which keeps their color balance."""
        super().__init__(host)
        self._worker = None
        self._pending = None
        self._last = None
        self._detached = False
        self._size = None
        self._linked = linked

        self.scene = QGraphicsScene(self)
        self.view = _View(self.scene, self)
        self._after = QGraphicsPixmapItem()
        self._after.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._after.setToolTip(compare_hint(self.tr(
            "The result before it is applied. Mouse wheel zooms, drag pans.")))
        self.scene.addItem(self._after)
        self.compare = BeforeAfterCompare(self.view, self.scene, [self._after],
                                          settings_key=settings_key, host=host)
        self.compare.fitRequested.connect(self.view.fit)
        self.compare.toolbar.setVisible(comparing)

        self.status = QLabel("", self)
        soft_text(self.status)
        self.message = QLabel("", self)          # why there is no preview
        self.message.setWordWrap(True)
        self.message.setVisible(False)
        self.autostretch = QCheckBox(self.tr("Auto-stretch preview"), self)
        self.autostretch.setToolTip(self.tr(
            "Stretch the preview so linear (unstretched) data is visible. Display only: "
            "the image itself is never stretched."))
        self.autostretch.toggled.connect(self._again)

        top = QHBoxLayout()
        top.addWidget(self.compare.toolbar)
        top.addStretch(1)
        top.addWidget(self.status)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addLayout(top)
        box.addWidget(self.message)
        box.addWidget(self.view, 1)
        self.zoom_bar = PreviewZoomBar.under(
            host, self.view.viewport(), area=self.view,
            zoom_out=lambda: self.view.zoom_by(0.8), zoom_in=lambda: self.view.zoom_by(1.25),
            actual=lambda: self.view.zoom_by(1.0 / max(self.view.zoom(), 1e-9)),
            fit=self.view.fit, scale=self.view.zoom, pinch_zoom=self.view.zoom_by)
        self.zoom_bar.add_tools(self.autostretch)

    # ---------------- requests ----------------
    @property
    def busy(self) -> bool:
        return self._worker is not None

    def request(self, compute):
        """Show what compute() returns: (before, after), float images in [0, 1].

        compute runs in a thread, so it must not touch widgets."""
        if self._detached:
            return
        self._last = compute
        if self._worker is not None:
            self._pending = compute
            return
        self._pending = None
        self.status.setText(self.tr("Updating the preview…"))
        worker = _Worker(compute, self.autostretch.isChecked(), self._linked)
        self._worker = worker
        worker.ready.connect(self._on_ready)
        worker.failed.connect(self._on_failed)
        start_owned_thread(worker)

    def _again(self, *_):
        if self._last is not None:
            self.request(self._last)

    def _next(self) -> bool:
        """The worker is done; True when a newer request replaced its result."""
        self._worker = None
        if self._pending is None:
            return False
        self.request(self._pending)
        return True

    def _on_ready(self, before: QImage | None, after: QImage):
        if self._detached or self._next():
            return
        self.status.clear()
        self._say("")
        self._after.setPixmap(QPixmap.fromImage(after))
        size = (after.width(), after.height())
        if size != self._size:
            self._size = size
            self.compare.set_image_size(*size)
        self.compare.set_before(None if before is None else QPixmap.fromImage(before))
        self.ready.emit()

    def _on_failed(self, message: str):
        if self._detached or self._next():
            return
        self.clear(self.tr("No preview: {0}").format(message))
        self.failed.emit(message)

    def _say(self, message: str):
        self.message.setText(message)
        self.message.setVisible(bool(message))

    def clear(self, message: str = ""):
        """Nothing to show; message says why."""
        self._last = self._pending = None
        if self._detached:
            return
        self._after.setPixmap(QPixmap())
        self.compare.set_before(None)
        self.status.clear()
        self._say(message)

    def detach(self):
        """Stop showing results. Call it when the window closes."""
        if self._detached:
            return
        self._last = self._pending = None
        self.compare.detach()
        self._detached = True
        worker, self._worker = self._worker, None
        if worker is not None:           # thread_keeper holds it until it is done
            worker.ready.disconnect(self._on_ready)
            worker.failed.disconnect(self._on_failed)
