"""The Cosmic Clarity progress window hides with its tool while another app is in front (macOS)."""
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog


def test_progress_window_type():
    from setiastro.saspro.cosmicclarity import WaitDialog
    tool = QDialog()
    wait = WaitDialog("Progress", tool)
    asked = []
    wait.cancelled.connect(lambda: asked.append(1))
    kind = wait.windowFlags() & Qt.WindowType.WindowType_Mask
    assert (kind == Qt.WindowType.Tool) == (sys.platform == "darwin")
    assert wait.windowFlags() & Qt.WindowType.WindowCloseButtonHint
    wait.show()
    wait.request_cancel()
    assert asked == [1] and wait.isVisible(), "cancel waits for the worker"
    wait.finish()
    assert not wait.isVisible()
