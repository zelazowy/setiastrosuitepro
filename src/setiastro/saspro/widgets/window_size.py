"""The size a tool with an image preview opens at the first time."""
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
