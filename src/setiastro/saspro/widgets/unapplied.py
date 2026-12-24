# src/setiastro/saspro/widgets/unapplied.py
"""
Ask before a tool window closes with changes that were not applied.

For tools that stay open after Apply. The window's settings are read at the
user's first click or key press, so whatever the tool restores or measures by
itself while it opens does not count as a change, and read again when the
window is about to close (its Close button, the title bar or Escape). When the
two differ, and Apply has not run since, the user is asked first.

widgets/action_bar.py makes one for a tool that passes `settings`.
"""
from __future__ import annotations

from PyQt6 import sip
from PyQt6.QtCore import QCoreApplication, QEvent, QObject, Qt
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QGroupBox, QRadioButton, QWidget

from .factory_reset import snapshot_controls

_INPUT = (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress, QEvent.Type.Wheel,
          QEvent.Type.TouchBegin, QEvent.Type.DragEnter)


def _tr(text: str) -> str:
    return QCoreApplication.translate("UnappliedChanges", text)


def control_values(*roots: QWidget, exclude=()) -> list:
    """The values of the settings under `roots`, to compare with a later call.
    Pass controls that only change the view (auto-stretch, live preview) in
    `exclude`. Checkable push buttons are view switches and never count."""
    values = []
    for root in roots:
        for widget, kind, value in snapshot_controls(root, exclude=exclude):
            if kind == "check" and not isinstance(widget, (QCheckBox, QRadioButton, QGroupBox)):
                continue
            # an image list is renumbered when another image opens
            values.append(widget.currentText() if isinstance(widget, QComboBox) else value)
    return values


class UnappliedChanges(QObject):
    """Guards one tool window. `settings` returns what Apply would use now."""

    def __init__(self, host: QWidget, settings):
        super().__init__(host)
        self._host = host
        self._settings = settings
        self._touched = False
        self._before = None
        self._asking = False
        host.installEventFilter(self)

    def watch(self, window: QWidget) -> None:
        """Notice the user's input in `window`, which must be shown: the tool,
        or a second window that holds some of its settings."""
        handle = window.window().windowHandle()
        if handle is not None:
            handle.installEventFilter(self)     # again is harmless: Qt keeps one

    def reset(self) -> None:
        """Nothing to lose until the user changes something again."""
        self._touched = False
        self._before = None

    def exist(self) -> bool:
        return self._touched and self._settings() != self._before

    def eventFilter(self, obj, event):
        kind = event.type()
        try:
            if obj is not self._host:
                if kind in _INPUT and not self._touched:
                    self._before = self._settings()
                    self._touched = True
            elif kind == QEvent.Type.Close:
                if not self._may_close():
                    event.ignore()
                    return True
            elif (kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape
                    and isinstance(obj, QDialog)):
                return not self._may_close()
        except Exception as e:                  # never keep a window from closing
            import logging
            logging.debug(f"Exception suppressed: {type(e).__name__}: {e}")
        return False

    def _may_close(self) -> bool:
        if self._asking:
            return False
        if not self._host.isVisible() or not self.exist():
            return True
        self._asking = True
        try:
            leave = self._ask()
        finally:
            self._asking = False
        if leave and not sip.isdeleted(self):
            self.reset()                        # a tool may finish a run and close again
        return leave

    def _ask(self) -> bool:
        from .action_prompt import Action, ask_action
        return ask_action(
            self._host, self._host.windowTitle(),
            _tr("Your last changes in this window were not applied. They are lost if you close it."),
            [Action("close", _tr("Close Without Applying"))],
            cancel_label=_tr("Keep Editing")) == "close"
