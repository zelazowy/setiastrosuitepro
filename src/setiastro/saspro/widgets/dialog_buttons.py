# src/setiastro/saspro/widgets/dialog_buttons.py
"""
OK / Cancel rows of SASpro's dialogs, app-wide.

Qt orders a QDialogButtonBox the way each platform does, so OK is in the corner
on a Mac and Cancel is on Windows. arrange() gives every box the order of the
tool windows' bar (widgets/action_bar.py) on every platform:

    [Help] [Reset]  .........  [other] [Cancel] [OK]

and fills the button that accepts the dialog with the theme's selection colour
when there is another one to mistake it for. Which button Enter presses does
not change.

widgets/window_buttons.py calls it when a dialog is shown. Qt's stock dialogs
(message boxes, file pickers) keep the platform's order.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QDialogButtonBox

from .action_bar import make_primary

_Role = QDialogButtonBox.ButtonRole
_ACCEPT = (_Role.AcceptRole, _Role.YesRole, _Role.ApplyRole)
_LEAVE = (_Role.RejectRole, _Role.NoRole)
_GNOME_LAYOUT = 3       # QDialogButtonBox::GnomeLayout: Cancel, then OK in the corner


def _arrange_box(box: QDialogButtonBox) -> None:
    if box.property("saspro_arranged") or box.orientation() != Qt.Orientation.Horizontal:
        return
    box.setProperty("saspro_arranged", True)
    if not box.styleSheet():
        box.setStyleSheet("QDialogButtonBox { button-layout: %d; }" % _GNOME_LAYOUT)
    roles = [(box.buttonRole(b), b) for b in box.buttons()]
    if not any(role in _LEAVE for role, _ in roles):
        return
    for wanted in _ACCEPT:
        button = next((b for role, b in roles if role == wanted), None)
        if button is not None:
            if not button.styleSheet():
                make_primary(button)
            return


def arrange(dialog: QDialog) -> None:
    """Order and colour the button boxes of a dialog that is being shown."""
    for box in dialog.findChildren(QDialogButtonBox):
        if box.window() is dialog:
            _arrange_box(box)
