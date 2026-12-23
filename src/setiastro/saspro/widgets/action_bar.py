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

A tool without its own Cancel gets one that closes the window. Say Cancel where
leaving drops settings or a preview that were not applied, and Close where
nothing is lost. Take the labels from common_tr.Buttons, so they read the same,
and are translated, in every tool.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QBoxLayout, QFrame, QHBoxLayout, QMainWindow, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

from setiastro.saspro.common_tr import Buttons

from .theme_colors import CONTROL_RADIUS, keep_themed, theme_colors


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
                 help=None, grip=None, left=(), right=(), accent=True):
        """`preview` is one button, or several steps in order. Pass accent=False
        when the tool colours its own steps."""
        super().__init__(host)
        # Spare height goes to the tool, never to the bar.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._host = host
        self.primary = apply
        if cancel is None:
            cancel = QPushButton(Buttons.cancel(), self)
            cancel.clicked.connect(host.close)
        self.cancel = cancel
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
        for button in (grip, help, reset, *left):
            if button is not None:
                row.addWidget(button)
        row.addStretch(1)
        for button in (*right, cancel, *steps, apply):
            if button is not None:
                row.addWidget(button)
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
        # A minimum size set by the tool replaces the one Qt works out, and may
        # be too narrow for the buttons (in longer languages above all).
        if self._host.isWindow():
            margins = self.parentWidget().layout().contentsMargins()
            need = self.minimumSizeHint().width() + margins.left() + margins.right()
            if self._host.minimumWidth() < need:
                self._host.setMinimumWidth(need)
