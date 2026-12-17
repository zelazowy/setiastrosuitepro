"""Space compares wherever the focus is in the tool window (Qt events only)."""
import numpy as np
import pytest
from PyQt6.QtCore import QCoreApplication, QPoint, Qt, QTranslator
from PyQt6.QtGui import QDoubleValidator, QIntValidator, QKeySequence, QShortcut
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QAbstractButton, QCheckBox, QComboBox, QDialog, QLineEdit,
                             QPlainTextEdit, QSlider, QWidget,
                             QPushButton, QTableWidget, QTableWidgetItem, QTextEdit,
                             QVBoxLayout)

from conftest import wait_for_preview_workers
from test_hold_space import (KEY, RELEASE, CurvesDialogPro, MultiscaleDecompDialog,
                             StatisticalStretchDialog, focus, setup_tool, space)


def curves(setup_tool, *, result=True):
    dialog, doc, main = setup_tool(CurvesDialogPro)
    if result:
        dialog._apply_all_curves_once = lambda src, _luts: np.sqrt(src)
        dialog._quick_preview()
        assert dialog._comparison._can_compare()
    return dialog, main


def add(dialog, widget):
    """Put an extra control into the tool's own window."""
    widget.setParent(dialog)
    widget.move(4, 4)
    widget.show()
    return widget


def tap(widget, hold):
    """Press and release Space on widget; return whether it compared."""
    widget.window().activateWindow()
    widget.setFocus()
    QTest.qWait(10)
    assert widget.hasFocus(), type(widget).__name__
    QTest.keyPress(widget, KEY)
    held = hold.held
    QTest.keyRelease(widget, KEY)
    assert not hold.held
    return held


def test_tool_buttons_compare_without_clicking(setup_tool):
    dialog, _ = curves(setup_tool)
    hold = dialog._comparison
    buttons = [b for b in dialog.findChildren(QAbstractButton)
               if b.isVisible() and b.isEnabled() and b.focusPolicy() & Qt.FocusPolicy.TabFocus]
    assert len(buttons) >= 3
    clicks = []
    for button in buttons:
        button.clicked.connect(lambda *_, b=button: clicks.append(b.text()))
        checked = button.isChecked()
        assert tap(button, hold), button.text()
        assert button.isChecked() == checked, button.text()
    assert clicks == []


def test_combo_box_compares_without_opening(setup_tool):
    dialog, _ = curves(setup_tool)
    combo = add(dialog, QComboBox())
    combo.addItems(['one', 'two'])
    combo.window().activateWindow()
    combo.setFocus()
    QTest.keyPress(combo, KEY)
    for _ in range(3):
        QTest.keyPress(combo, KEY, delay=-1)  # repeats while held
    assert dialog._comparison.held
    QTest.keyRelease(combo, KEY)
    assert not combo.view().isVisible()
    assert combo.currentIndex() == 0


@pytest.mark.parametrize('validator', [QIntValidator, QDoubleValidator])
def test_numeric_line_edit_compares(setup_tool, validator):
    dialog, _ = curves(setup_tool)
    edit = add(dialog, QLineEdit('12'))
    edit.setValidator(validator(edit))
    edit.setCursorPosition(1)
    assert tap(edit, dialog._comparison)
    assert edit.text() == '12'


@pytest.mark.parametrize('make', [
    lambda: QLineEdit('A'),
    lambda: QPlainTextEdit('A'),
    lambda: QTextEdit('A'),
    lambda: (lambda c: (c.setEditable(True), c.setEditText('A'), c)[-1])(QComboBox()),
], ids=['line-edit', 'plain-text', 'text-edit', 'editable-combo'])
def test_text_fields_keep_space(setup_tool, make):
    dialog, _ = curves(setup_tool)
    field = add(dialog, make())
    text = (lambda: field.toPlainText()) if hasattr(field, 'toPlainText') else (
        (lambda: field.currentText()) if isinstance(field, QComboBox) else (lambda: field.text()))
    if isinstance(field, (QPlainTextEdit, QTextEdit)):
        field.moveCursor(field.textCursor().MoveOperation.End)
    assert not tap(field, dialog._comparison)
    assert text() == 'A '


def test_read_only_text_compares(setup_tool):
    dialog, _ = curves(setup_tool)
    field = add(dialog, QLineEdit('A'))
    field.setReadOnly(True)
    assert tap(field, dialog._comparison)


def test_child_dialog_and_other_tool_are_outside(setup_tool):
    dialog, _ = curves(setup_tool)
    hold = dialog._comparison
    child = QDialog(dialog)
    layout = QVBoxLayout(child)
    name = QLineEdit('A')
    ok = QPushButton('OK')
    layout.addWidget(name)
    layout.addWidget(ok)
    child.show()
    QTest.qWait(10)
    name.setCursorPosition(1)
    assert not tap(name, hold)
    assert name.text() == 'A '
    clicked = []
    ok.clicked.connect(lambda: clicked.append(1))
    assert not tap(ok, hold)
    assert clicked == [1]  # Space keeps its normal meaning outside the tool
    child.close()

    other, _, _ = setup_tool(StatisticalStretchDialog)
    wait_for_preview_workers()
    for spin in other.findChildren(QAbstractButton):
        if spin.isVisible() and spin.isEnabled() and spin.focusPolicy() & Qt.FocusPolicy.TabFocus:
            spin.window().activateWindow()
            spin.setFocus()
            QTest.keyPress(spin, KEY)
            assert not hold.held
            QTest.keyRelease(spin, KEY)
            break
    else:
        pytest.fail('no focusable button in Statistical Stretch')


def test_without_result_space_is_swallowed_but_not_compared(setup_tool):
    dialog, _ = curves(setup_tool, result=False)
    hold = dialog._comparison
    dialog._show_proc = False  # nothing processed to compare yet
    assert not hold._can_compare()
    button = add(dialog, QPushButton('X'))
    clicks = []
    button.clicked.connect(lambda: clicks.append(1))
    assert not tap(button, hold)
    assert clicks == []
    # On the preview Space goes on to the preview's own handler (Space+drag).
    focus(dialog, dialog.scroll)
    space(dialog.scroll)
    assert not hold._space_down
    space(dialog.scroll, RELEASE)


def test_release_after_focus_moves_and_deactivation(setup_tool):
    dialog, main = curves(setup_tool)
    hold = dialog._comparison
    button = add(dialog, QPushButton('X'))
    focus(dialog, dialog.scroll)
    space(dialog.scroll)
    assert hold.held
    button.setFocus()
    assert hold.held
    space(button, RELEASE, repeat=True)
    assert hold.held
    space(button, RELEASE)
    assert not hold.held

    space(dialog.scroll)
    assert hold.held
    main.activateWindow()
    QTest.qWait(20)
    if dialog.isActiveWindow():
        pytest.skip('platform kept the tool active')
    assert not hold.held
    assert not hold._space_down


def test_detached_curves_panel_is_in_scope(setup_tool):
    dialog, _ = curves(setup_tool)
    dialog._pop_out_panel(restore_geometry=False)
    win = dialog._popout_win
    assert win is not None and win.isWindow()
    buttons = [b for b in win.findChildren(QAbstractButton)
               if b.isVisible() and b.isEnabled() and b.focusPolicy() & Qt.FocusPolicy.TabFocus]
    assert buttons
    clicks = []
    buttons[0].clicked.connect(lambda: clicks.append(1))
    assert tap(buttons[0], dialog._comparison)
    assert clicks == []
    dialog._pop_in_panel()
    QTest.qWait(10)
    assert tap(buttons[0], dialog._comparison)


def test_hidden_tool_stops_filtering(setup_tool):
    dialog, main = curves(setup_tool)
    hold = dialog._comparison
    assert hold._app_filter
    dialog.hide()
    assert not hold._app_filter
    dialog.show()
    assert hold._app_filter
    # The offscreen platform re-activates a re-shown window only after
    # another window was active in between.
    main.activateWindow()
    QTest.qWait(20)
    focus(dialog, dialog.scroll)
    space(dialog.scroll)
    assert hold.held
    dialog.hide()
    assert not hold.held


def test_space_shortcut_of_main_window_does_not_fire(setup_tool):
    dialog, main = curves(setup_tool)
    fired = []
    for context in (Qt.ShortcutContext.WindowShortcut, Qt.ShortcutContext.ApplicationShortcut):
        shortcut = QShortcut(QKeySequence('Space'), main)
        shortcut.setContext(context)
        shortcut.activated.connect(lambda c=context: fired.append(c))
    button = add(dialog, QPushButton('X'))
    assert tap(button, dialog._comparison)
    assert fired == []


def test_checkable_table_cell_compares_without_toggling(setup_tool):
    dialog, _ = curves(setup_tool)
    table = add(dialog, QTableWidget(2, 2))
    item = QTableWidgetItem('')
    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
    item.setCheckState(Qt.CheckState.Checked)
    table.setItem(0, 0, item)
    table.setItem(0, 1, QTableWidgetItem('1.0'))
    table.setCurrentCell(0, 0)
    assert tap(table, dialog._comparison)
    assert item.checkState() == Qt.CheckState.Checked
    table.setCurrentCell(0, 1)
    assert tap(table, dialog._comparison)
    assert table.item(0, 1).text() == '1.0'
    assert not table.isPersistentEditorOpen(table.item(0, 1))


def test_multiscale_layer_table(setup_tool):
    dialog, _, _ = setup_tool(MultiscaleDecompDialog)
    wait_for_preview_workers()
    hold = dialog._cmp._keyboard_hold
    if dialog.table.rowCount() == 0:
        pytest.skip('no layers')
    item = dialog.table.item(0, 0)
    state = item.checkState()
    dialog.table.setCurrentCell(0, 0)
    compare = bool(hold._can_compare())
    assert tap(dialog.table, hold) == compare
    assert item.checkState() == state


class _Translator(QTranslator):
    def translate(self, context, source, disambiguation=None, n=-1):
        return 'Oryginał' if (context, source) == ('HoldPreview', 'Original') else ''


def test_badge_is_translated(setup_tool, qt_session):
    translator = _Translator()
    QCoreApplication.installTranslator(translator)
    try:
        dialog, _ = curves(setup_tool)
        focus(dialog, dialog.scroll)
        space(dialog.scroll)
        assert dialog._comparison._badge.text() == 'Oryginał'
        space(dialog.scroll, RELEASE)
    finally:
        QCoreApplication.removeTranslator(translator)


def test_badge_stays_in_view_and_ignores_the_mouse(setup_tool):
    dialog, _ = curves(setup_tool)
    hold = dialog._comparison
    focus(dialog, dialog.scroll)
    dialog.scroll.horizontalScrollBar().setValue(dialog.scroll.horizontalScrollBar().maximum())
    space(dialog.scroll)
    badge = hold._badge
    assert badge.parentWidget() is dialog.scroll.viewport()
    assert badge.pos() == QPoint(8, 8)
    assert badge.focusPolicy() == Qt.FocusPolicy.NoFocus
    # A click on the badge reaches the preview underneath.
    at = badge.geometry().center()
    assert dialog.scroll.viewport().childAt(at) is not badge
    space(dialog.scroll, RELEASE)
    assert not badge.isVisible()
    # Holding again reuses the same badge.
    space(dialog.scroll)
    assert hold._badge is badge and badge.isVisible()
    space(dialog.scroll, RELEASE)


def test_badge_stays_in_corner_while_graphics_view_pans(qt_session):
    # QGraphicsView scrolls its viewport with QWidget.scroll(), which also
    # moves child widgets such as the badge.
    from PyQt6.QtWidgets import QGraphicsScene, QGraphicsView
    from setiastro.saspro.widgets.hold_preview import HoldPreview

    tool = QDialog()
    view = QGraphicsView(QGraphicsScene(0, 0, 4000, 3000), tool)
    view.resize(400, 300)
    hold = HoldPreview(tool, view, lambda _before: None, lambda: True)
    tool.resize(420, 320)
    tool.show()
    try:
        focus(tool, view)
        space(view)
        badge = hold._badge
        assert badge.parentWidget() is view.viewport()
        hbar, vbar = view.horizontalScrollBar(), view.verticalScrollBar()
        for h, v in ((500, 300), (120, 900), (hbar.maximum(), 0)):
            hbar.setValue(h)
            vbar.setValue(v)
            assert badge.pos() == QPoint(8, 8)
        view.resize(250, 200)
        assert badge.pos() == QPoint(8, 8)
        space(view, RELEASE)
    finally:
        tool.close()


def tab_to(dialog, widget):
    """Move the focus to widget with a real Tab key, as a keyboard user does."""
    start = add(dialog, QPushButton('start'))
    QWidget.setTabOrder(start, widget)
    dialog.activateWindow()
    start.setFocus()
    QTest.keyClick(start, Qt.Key.Key_Tab)
    QTest.qWait(10)
    assert widget.hasFocus(), type(widget).__name__
    assert dialog.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)


@pytest.mark.parametrize('kind', ['check box', 'button', 'table'])
def test_control_reached_with_tab_keeps_space(setup_tool, kind):
    dialog, _ = curves(setup_tool)
    hold = dialog._comparison
    if kind == 'check box':
        widget = add(dialog, QCheckBox('layer'))
        done = widget.isChecked
    elif kind == 'button':
        widget = add(dialog, QPushButton('apply'))
        clicks = []
        widget.clicked.connect(lambda *_: clicks.append(1))
        done = lambda: clicks == [1]
    else:
        widget = add(dialog, QTableWidget(1, 1))
        item = QTableWidgetItem('on')
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Unchecked)
        widget.setItem(0, 0, item)
        widget.setCurrentCell(0, 0)
        done = lambda: item.checkState() == Qt.CheckState.Checked
    tab_to(dialog, widget)
    QTest.keyPress(widget, KEY)
    assert not hold.held
    QTest.keyRelease(widget, KEY)
    assert done()
    assert not hold.held


def test_mouse_after_tab_compares_again(setup_tool):
    """Clicking a control (or a slider, as when nudging values) makes Space compare."""
    dialog, _ = curves(setup_tool)
    hold = dialog._comparison
    box = add(dialog, QCheckBox('layer'))
    slider = add(dialog, QSlider(Qt.Orientation.Horizontal))
    slider.move(4, 40)
    tab_to(dialog, box)
    QTest.mouseClick(slider, Qt.MouseButton.LeftButton)
    assert slider.hasFocus()
    assert not dialog.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
    QTest.keyPress(slider, KEY)
    assert hold.held
    QTest.keyRelease(slider, KEY)
    assert not hold.held


def test_slider_reached_with_tab_compares(setup_tool):
    dialog, _ = curves(setup_tool)
    slider = add(dialog, QSlider(Qt.Orientation.Horizontal))
    value = slider.value()
    tab_to(dialog, slider)
    QTest.keyPress(slider, KEY)
    assert dialog._comparison.held
    QTest.keyRelease(slider, KEY)
    assert slider.value() == value
