# src/setiastro/saspro/widgets/action_bar.py
"""
The row of action buttons along the bottom of every tool window.

Always the same place and order, on every platform:

    [grip] [?] [Reset] [other]  .........  [other] [Cancel] [Preview] [Apply]

Apply (or Run, or whatever the tool's one main action is) sits in the
bottom-right corner and is the only button filled with the theme's selection
colour, so it is not mistaken for Cancel. The bar spans the whole window, below
any scrolling settings panel, so it is always visible.

A tool makes and connects its own buttons, builds its layout without them, and
then, once its layout is set, hands them over:

    ActionBar.dock(self, apply=self.btn_apply, preview=self.btn_preview,
                   cancel=self.btn_close, reset=self.btn_reset,
                   help=self.btn_help, grip=self.preset_drag_handle)

Say Cancel where Apply also closes the window: leaving without it is the other
way out. Say Close where the window stays open after Apply, and pass `settings`,
so that closing asks first when something was changed and not applied (see
widgets/unapplied.py):

    self.action_bar = ActionBar.dock(self, ..., settings=self.get_preset)
    ...
    self.action_bar.applied()       # where Apply has succeeded

A window that stays open is used again and again: change something, Apply, change
the next thing. Its Apply belongs where the mouse already is, so pass `beside`,
the layout of the settings and the position in it. Reset, Undo, Preview and Apply
then go there, and the bar keeps the grip, the help and Close:

    ActionBar.dock(self, ..., beside=(panel_layout, 2))

A tool without its own button gets the right one of the two. Take the labels
from common_tr.Buttons, so they read the same, and are translated, in every
tool.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QBoxLayout, QFrame, QHBoxLayout, QMainWindow, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

from setiastro.saspro.common_tr import Buttons

from .theme_colors import CONTROL_RADIUS, keep_themed, theme_colors
from .unapplied import UnappliedChanges


def primary_sheet() -> str:
    """Style of a window's one main button."""
    c = theme_colors()
    return (
        f"QPushButton {{ background-color: {c.accent.name()}; color: {c.on_accent.name()};"
        f" border: 1px solid {c.accent.name()}; border-radius: {CONTROL_RADIUS}px;"
        f" padding: 4px 18px; font-weight: 600; }}"
        f"QPushButton:hover {{ background-color: {c.accent_hover.name()}; }}"
        f"QPushButton:pressed {{ background-color: {c.accent.darker(115).name()}; }}"
        f"QPushButton:focus {{ border-color: {c.text.name()}; }}"
        f"QPushButton:disabled {{ background-color: {c.raised.name()}; color: {c.muted.name()};"
        f" border-color: {c.line.name()}; }}"
    )


def make_primary(button: QPushButton) -> QPushButton:
    """Fill `button` with the theme's selection colour, in every theme."""
    return keep_themed(button, primary_sheet)


class ActionBar(QWidget):
    """The bottom row of a tool window. Build it with dock()."""

    def __init__(self, host: QWidget, *, apply, preview=None, cancel=None, reset=None,
                 help=None, grip=None, left=(), right=(), accent=True,
                 settings=None, beside=None):
        """`preview` is one button, or several steps in order. Pass accent=False
        when the tool colours its own steps. `left` and `right` are only for
        controls such as Undo and Stop, and other ways to apply or save the
        result; a tool's own buttons go next to what they act on. `settings` returns what Apply would
        use now, as something that compares with ==. `beside` is a (layout, index)
        of the settings where the buttons used for each change go."""
        super().__init__(host)
        # Spare height goes to the tool, never to the bar.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._host = host
        self.primary = apply
        if cancel is None:
            cancel = QPushButton(Buttons.close() if settings else Buttons.cancel(), self)
            cancel.clicked.connect(host.close)
        self.cancel = cancel
        self.unapplied = UnappliedChanges(host, settings) if settings else None
        steps = preview if isinstance(preview, (tuple, list)) else (preview,)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        line = QFrame(self)
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        box.addWidget(line)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        box.addLayout(row)
        work = row
        if beside is not None:
            work = QHBoxLayout()
            beside[0].insertLayout(beside[1], work)
        for place, buttons in ((row, (grip, help)), (work, (reset, *left))):
            for button in buttons:
                if button is not None:
                    place.addWidget(button)
        row.addStretch(1)
        if work is not row:
            row.addWidget(cancel)
            cancel = None
            work.addStretch(1)
        for button in (*right, cancel, *steps, apply):
            if button is not None:
                work.addWidget(button)
        if accent:
            make_primary(apply)

    @classmethod
    def dock(cls, host: QWidget, **buttons) -> "ActionBar":
        """Put the buttons in a bar along the bottom of `host`, whose layout
        must be set already."""
        bar = cls(host, **buttons)
        area = host.centralWidget() if isinstance(host, QMainWindow) else host
        layout = area.layout()
        if layout is None:
            raise ValueError("ActionBar.dock: the window has no layout yet")
        if not (isinstance(layout, QBoxLayout)
                and layout.direction() == QBoxLayout.Direction.TopToBottom):
            # Setting a layout on another widget moves it there with all it holds.
            body = QWidget(area)
            margins, spacing = layout.contentsMargins(), layout.spacing()
            body.setLayout(layout)
            layout.setContentsMargins(0, 0, 0, 0)
            layout = QVBoxLayout(area)
            layout.setContentsMargins(margins)
            if spacing >= 0:
                layout.setSpacing(spacing)
            layout.addWidget(body, 1)
        if layout.contentsMargins().isNull():   # the tool runs to the window's edge; the buttons must not
            bar.layout().setContentsMargins(8, 0, 8, 8)
        layout.addWidget(bar)
        return bar

    def applied(self) -> None:
        """The current settings are in the image now: closing loses nothing."""
        if self.unapplied is not None:
            self.unapplied.reset()

    def ignore_enter(self) -> None:
        """Enter in a number field must not press a button: Qt would otherwise
        pick any auto-default button of the dialog, and change the image."""
        for button in self._host.findChildren(QPushButton):
            if button.window() is self.window():
                button.setDefault(False)
                button.setAutoDefault(False)

    def showEvent(self, event):
        self.ignore_enter()
        super().showEvent(event)
        if self.unapplied is not None:
            self.unapplied.watch(self._host)
        # A minimum size set by the tool replaces the one Qt works out, and may
        # be too narrow for the buttons (in longer languages above all).
        if self._host.isWindow():
            margins = self.parentWidget().layout().contentsMargins()
            need = self.minimumSizeHint().width() + margins.left() + margins.right()
            if self._host.minimumWidth() < need:
                self._host.setMinimumWidth(need)
