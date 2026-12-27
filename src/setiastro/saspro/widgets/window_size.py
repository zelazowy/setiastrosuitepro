"""The size of tool windows: large with an image preview, as tall as the settings without one."""
from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QWidget

LARGEST = QSize(1400, 900)
SCREEN_SHARE = 0.9


def open_large(window: QWidget) -> None:
    """Give `window` most of its screen, up to LARGEST, so that the preview is
    larger than the controls beside it.

    Call it before the remembered geometry is restored: a size the user chose
    wins. Tools without a preview keep the size of their controls."""
    parent = window.parentWidget()
    screen = (parent.window() if parent is not None else window).screen()
    size = LARGEST
    if screen is not None:
        size = size.boundedTo(screen.availableGeometry().size() * SCREEN_SHARE)
    window.resize(size)


def fit_height(window: QWidget) -> None:
    """Make a window that holds only settings as tall as the ones now showing
    need, never past the screen. Its place and width stay as the user left them."""
    if window.isMaximized() or window.isFullScreen():
        return
    # What was just shown or hidden reaches the outer layouts one event later per
    # level: tell them now, innermost first.
    for child in reversed(window.findChildren(QWidget)):
        if child.layout() is not None and not child.isWindow():
            child.layout().activate()
            child.updateGeometry()
    layout = window.layout()
    layout.activate()
    need = window.minimumSizeHint()
    width = max(window.width(), need.width())
    height = layout.totalHeightForWidth(width) if layout.hasHeightForWidth() else need.height()
    screen = window.screen()
    if screen is not None:
        height = min(height, screen.availableGeometry().height())
    window.resize(width, height)
