"""The shared bar: layouts it docks to, signals, Enter, themes, and the Process Console labels."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtCore import QEvent, Qt, QTranslator
from PyQt6.QtGui import QColor, QKeyEvent, QPalette
from PyQt6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel,
                             QLineEdit, QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from setiastro.saspro.widgets import window_buttons
from setiastro.saspro.widgets.action_bar import ActionBar


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    window_buttons.install()
    return a


def make(layout=QVBoxLayout, host=QDialog, **kw):
    w = host()
    area = QWidget() if host is QMainWindow else w
    lay = layout(area)
    lay.addWidget(QLineEdit())
    lay.addWidget(QLabel("body"))
    if host is QMainWindow:
        w.setCentralWidget(area)
    bar = ActionBar.dock(w, apply=QPushButton("Apply"), **kw)
    w.resize(500, 300)
    w.show()
    QApplication.processEvents()
    return w, bar


@pytest.mark.parametrize("host", [QDialog, QWidget, QMainWindow])
@pytest.mark.parametrize("layout", [QVBoxLayout, QHBoxLayout, QGridLayout])
def test_docks_under_any_layout(app, layout, host):
    w, bar = make(layout, host)
    p = bar.primary.mapTo(w, bar.primary.rect().bottomRight())
    assert w.width() - p.x() < 20 and w.height() - p.y() < 20
    assert w.findChild(QLineEdit).isVisible()


def test_order_and_automatic_cancel(app):
    w, bar = make(preview=(QPushButton("One"), QPushButton("Two")), reset=QPushButton("Reset"),
                  left=(QPushButton("L"),), right=(QPushButton("R"),))
    texts = [b.text() for b in sorted(bar.findChildren(QPushButton), key=lambda b: b.x())]
    assert texts == ["Reset", "L", "R", "Cancel", "One", "Two", "Apply"]
    bar.cancel.click()
    assert not w.isVisible()


def test_no_layout_is_an_error(app):
    with pytest.raises(ValueError):
        ActionBar.dock(QDialog(), apply=QPushButton("Apply"))


def test_enter_does_not_apply_and_space_does(app):
    w, bar = make()
    clicks = []
    bar.primary.clicked.connect(lambda: clicks.append(1))
    # Events go straight to the widgets of this offscreen process, never to the desktop.
    for target in (w.findChild(QLineEdit), w):
        for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            app.sendEvent(target, QKeyEvent(kind, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier, "\r"))
    assert not clicks and w.isVisible()
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(bar.primary, QKeyEvent(kind, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " "))
    assert clicks == [1]


def test_accent_follows_the_theme(app):
    w, bar = make()
    old = app.palette()
    try:
        for name in ("#c02040", "#208040"):
            pal = QPalette(old)
            pal.setColor(QPalette.ColorRole.Highlight, QColor(name))
            app.setPalette(pal)
            app.processEvents()
            assert QColor(name).name() in bar.primary.styleSheet()
        assert not bar.cancel.styleSheet()
    finally:
        app.setPalette(old)


def test_message_boxes_keep_the_platform_order(app):
    box = QMessageBox()
    box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    box.show()
    app.processEvents()
    inner = box.findChild(QDialogButtonBox)
    assert not inner.styleSheet() and not any(b.styleSheet() for b in inner.buttons())
    box.hide()


def test_console_recognises_the_shared_labels_in_every_language(app):
    from setiastro.saspro import process_console
    from setiastro.saspro.common_tr import Buttons

    class Fake(QTranslator):
        def translate(self, context, text, disambiguation=None, n=-1):
            return "Zastosuj" if (context, text) == ("Common", "Apply") else ""

    fake = Fake()
    app.installTranslator(fake)
    try:
        w = QDialog()
        QVBoxLayout(w)
        bar = ActionBar.dock(w, apply=QPushButton(Buttons.apply()))
        assert bar.primary.text() == "Zastosuj"
        assert process_console.button_kind(bar.primary) == "action"
    finally:
        app.removeTranslator(fake)

