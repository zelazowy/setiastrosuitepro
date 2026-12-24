"""Closing a tool that stays open after Apply: asked only when something was not applied."""
import time

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QGroupBox, QRadioButton

from setiastro.saspro.widgets import action_prompt
from setiastro.saspro.widgets.factory_reset import snapshot_controls


def change(tool, guard):
    """Change one setting the way the user could; its name, or None."""
    name = type(tool).__name__
    if name == "PerfectPalettePicker":
        tool.current_palette = "HOO" if tool.current_palette != "HOO" else "SHO"
        return "palette"
    if name == "SignatureInsertDialogPro":
        from PyQt6.QtWidgets import QGraphicsTextItem
        item = QGraphicsTextItem("text")
        tool.scene.addItem(item)
        tool.text_inserts.append(item)
        return "text"
    if name == "CurvesDialogPro":
        tool._curves_store["R"] = [(0.0, 0.0), (.4, .6), (1.0, 1.0)]
        return "curve"
    for w, kind, value in snapshot_controls(tool):
        if not w.isEnabled() or not w.isVisible():
            continue
        if kind == "value":
            step = w.singleStep() if hasattr(w, "singleStep") else 1
            w.setValue(value + step)
            if w.value() == value:
                w.setValue(value - step)
        elif isinstance(w, (QCheckBox, QRadioButton, QGroupBox)):
            w.setChecked(not value)
        elif isinstance(w, QComboBox) and w.count() > 1:
            w.setCurrentIndex((w.currentIndex() + 1) % w.count())
        else:
            continue
        if guard.exist():
            return f"{type(w).__name__} {w.objectName()}"
    return None


def check(app, tool, win, bar, guard):
    asked, answer = [], [None]

    def ask(parent, title, text, actions, **kw):
        asked.append((title, text, [a.label for a in actions], kw.get("cancel_label")))
        return answer[0]

    action_prompt.ask_action = ask
    out = {"label": bar.cancel.text()}

    def touch():
        # The event goes to this offscreen window only.
        QTest.mousePress(win.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(2, 2))
        QTest.mouseRelease(win.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(2, 2))

    def escape():
        app.sendEvent(win, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))

    touch()
    out["noticed"] = guard._touched
    QTest.qWait(300)
    out["same_after_click"] = not guard.exist()
    out["changed"] = change(tool, guard)
    QTest.qWait(300)
    out["exists"] = guard.exist()
    bar.cancel.click()                          # Keep Editing
    out["kept_by_button"] = win.isVisible() and len(asked) == 1
    win.close()
    out["kept_by_title_bar"] = win.isVisible() and len(asked) == 2
    if isinstance(win, QDialog):
        escape()
        out["kept_by_escape"] = win.isVisible() and len(asked) == 3
    out["question"] = asked[-1] if asked else None

    bar.primary.click()
    end = time.monotonic() + 15
    while guard.exist() and time.monotonic() < end:
        QTest.qWait(50)
    out["applied"] = not guard.exist()
    QTest.qWait(300)
    if out["applied"]:                          # one more change after Apply
        touch()
        out["changed_again"] = change(tool, guard)
    del asked[:]
    answer[0] = "close"
    bar.cancel.click()
    QTest.qWait(100)
    out["left"] = sip.isdeleted(win) or not win.isVisible()
    out["asked_once"] = len(asked) == 1
    return out
