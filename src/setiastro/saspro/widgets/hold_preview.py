"""Focus-scoped hold-Space input for tool previews."""

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QApplication


class HoldPreview(QObject):
    """Call show_before(bool) while Space is held in an image preview.

    tool         the window that owns the preview; deactivating, hiding or
                 closing it releases the hold.
    preview      the scroll area or graphics view that takes keyboard focus.
    show_before  redraws the preview: True for the cached original, False
                 for the current result, at the same zoom, pan and stretch.
    can_compare  returns True once a processed result and its matching
                 original are available.
    surfaces     extra child widgets that receive clicks (e.g. a QLabel).

    The renderer owns the displayed pair and calls release() before replacing
    its source. Other controls in the tool keep their normal key handling.
    """

    def __init__(self, tool, preview, show_before, can_compare, *, surfaces=()):
        super().__init__(tool)
        self._tool = tool
        self._preview = preview
        self._surfaces = (preview, preview.viewport(), *surfaces)
        self._show_before = show_before
        self._can_compare = can_compare
        self.held = False
        preview.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for surface in self._surfaces:
            surface.installEventFilter(self)
        tool.installEventFilter(self)

    def release(self):
        if self.held:
            self.held = False
            self._show_before(False)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.FocusOut, QEvent.Type.WindowDeactivate,
                    QEvent.Type.Hide, QEvent.Type.Close):
            self.release()
        if obj is self._tool:
            return False
        if kind == QEvent.Type.MouseButtonPress:
            # Preview renderers can consume the click (panning, drawing,
            # sampling), so give the preview focus before forwarding it.
            self._preview.setFocus(Qt.FocusReason.MouseFocusReason)
            return False
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress,
                        QEvent.Type.KeyRelease) or event.key() != Qt.Key.Key_Space:
            return False
        if kind == QEvent.Type.KeyRelease:
            if not self.held:
                return False
            if not event.isAutoRepeat():
                self.release()
        else:
            if (event.modifiers() != Qt.KeyboardModifier.NoModifier
                    or QApplication.focusWidget() not in self._surfaces
                    or not self._tool.isActiveWindow()
                    or not self._preview.isVisible()
                    or not self._can_compare()):
                return False
            if kind == QEvent.Type.KeyPress and not event.isAutoRepeat() and not self.held:
                self.held = True
                self._show_before(True)
        event.accept()
        return True
