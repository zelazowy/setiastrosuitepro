"""Image subwindow title bar: buttons on the left on macOS, unchanged elsewhere.

Runs offscreen or on a native platform; no real keystrokes or cursor moves,
only synthetic events sent to the subwindow.
"""
import sys

import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt, QTimer
from PyQt6.QtGui import QContextMenuEvent, QMouseEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QLabel, QMdiArea, QProxyStyle, QStyle,
                             QStyleOptionTitleBar)

from setiastro.saspro.gui.mixins.theme_mixin import _SinglePassTitleStyle

SC = QStyle.SubControl
CC = QStyle.ComplexControl.CC_TitleBar
BUTTONS = (SC.SC_TitleBarCloseButton, SC.SC_TitleBarMinButton,
           SC.SC_TitleBarNormalButton, SC.SC_TitleBarMaxButton)


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setQuitOnLastWindowClosed(False)
    return a


@pytest.fixture
def style(app, monkeypatch):
    def make(leading):
        monkeypatch.setattr(_SinglePassTitleStyle, "title_buttons_leading", leading)
        st = _SinglePassTitleStyle()
        app.setStyle(st)
        return st
    yield make
    app.setStyle(_SinglePassTitleStyle())


@pytest.fixture
def mdi(app):
    area = QMdiArea()
    area.resize(600, 400)
    area.show()
    yield area
    area.closeAllSubWindows()
    area.close()
    area.deleteLater()
    QTest.qWait(20)


def add_window(mdi, title="M31_stacked.fit"):
    sw = mdi.addSubWindow(QLabel("view"))
    sw.setWindowTitle(title)
    sw.setWindowIcon(QApplication.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
    sw.setGeometry(10, 10, 400, 200)
    sw.show()
    QTest.qWait(50)
    return sw


def title_option(sw, direction=Qt.LayoutDirection.LeftToRight):
    """The option QMdiSubWindow builds for its own title bar (4 px border)."""
    opt = QStyleOptionTitleBar()
    opt.initFrom(sw)
    opt.direction = direction
    opt.titleBarFlags = sw.windowFlags()
    opt.titleBarState = sw.windowState().value | QStyle.StateFlag.State_Active.value
    opt.subControls = SC.SC_All
    opt.text = sw.windowTitle()
    height = sw.style().pixelMetric(QStyle.PixelMetric.PM_TitleBarHeight, opt, sw)
    opt.rect = QRect(4, 4, sw.width() - 8, height - (8 if sw.isMinimized() else 4))
    return opt


def rects(style, sw, opt, controls):
    out = {}
    for sc in controls:
        r = style.subControlRect(CC, opt, sc, sw)
        if r.isValid():
            out[sc] = r
    return out


def test_default_follows_platform():
    assert _SinglePassTitleStyle.title_buttons_leading == (sys.platform == "darwin")


@pytest.mark.parametrize("minimized", [False, True])
def test_leading_layout_order_and_hit_testing(style, mdi, minimized):
    st = style(True)
    sw = add_window(mdi)
    if minimized:
        sw.showMinimized()
        QTest.qWait(50)
    opt = title_option(sw)
    r = rects(st, sw, opt, BUTTONS + (SC.SC_TitleBarLabel, SC.SC_TitleBarSysMenu))

    buttons = [sc for sc in BUTTONS if sc in r]
    expected = ([SC.SC_TitleBarCloseButton, SC.SC_TitleBarNormalButton, SC.SC_TitleBarMaxButton]
                if minimized else
                [SC.SC_TitleBarCloseButton, SC.SC_TitleBarMinButton, SC.SC_TitleBarMaxButton])
    assert buttons == expected
    xs = [r[sc].x() for sc in buttons]
    assert xs == sorted(xs), "macOS order from the left: close, minimize, zoom"
    assert xs[0] - opt.rect.left() < r[buttons[0]].width()        # starts at the left edge
    # Fusion lets the label overlap the nearest button by a few pixels on
    # either layout; the hit test (buttons first) still resolves the buttons.
    assert r[SC.SC_TitleBarLabel].left() > r[buttons[-1]].center().x()
    assert r[SC.SC_TitleBarLabel].right() < r[SC.SC_TitleBarSysMenu].center().x()
    assert r[SC.SC_TitleBarSysMenu].right() <= opt.rect.right()

    for sc, rect in r.items():
        assert st.hitTestComplexControl(CC, opt, rect.center(), sw) == sc

    fusion = QProxyStyle("Fusion")
    for sc in buttons:
        assert r[sc].size() == fusion.subControlRect(CC, opt, sc, sw).size()


def test_other_platforms_keep_fusion_layout(style, mdi):
    st = style(False)
    sw = add_window(mdi)
    opt = title_option(sw)
    fusion = QProxyStyle("Fusion")
    for sc in BUTTONS + (SC.SC_TitleBarLabel, SC.SC_TitleBarSysMenu):
        assert st.subControlRect(CC, opt, sc, sw) == fusion.subControlRect(CC, opt, sc, sw)


def test_right_to_left_mirrors_leading_layout(style, mdi):
    st = style(True)
    sw = add_window(mdi)
    opt = title_option(sw, Qt.LayoutDirection.RightToLeft)
    r = rects(st, sw, opt, BUTTONS + (SC.SC_TitleBarLabel,))
    close, mn, mx = (r[SC.SC_TitleBarCloseButton], r[SC.SC_TitleBarMinButton],
                     r[SC.SC_TitleBarMaxButton])
    assert close.x() > mn.x() > mx.x() > r[SC.SC_TitleBarLabel].x()
    assert opt.rect.right() - close.right() < close.width()


def send(sw, kind, pos, button=Qt.MouseButton.NoButton, buttons=Qt.MouseButton.NoButton,
         global_pos=None):
    if global_pos is None:
        global_pos = sw.mapToGlobal(pos)
    QApplication.sendEvent(sw, QMouseEvent(kind, QPointF(pos), QPointF(global_pos),
                                           button, buttons, Qt.KeyboardModifier.NoModifier))


def click(sw, pos):
    left = Qt.MouseButton.LeftButton
    send(sw, QEvent.Type.MouseMove, pos)              # QMdiSubWindow arms on hover
    send(sw, QEvent.Type.MouseButtonPress, pos, left, left)
    send(sw, QEvent.Type.MouseButtonRelease, pos, left)
    QTest.qWait(80)


@pytest.mark.parametrize("leading", [True, False])
@pytest.mark.parametrize("button,check", [
    (SC.SC_TitleBarCloseButton, lambda mdi, sw: sw not in mdi.subWindowList()),
    (SC.SC_TitleBarMinButton, lambda mdi, sw: sw.isMinimized()),
    (SC.SC_TitleBarMaxButton, lambda mdi, sw: sw.isMaximized()),
])
def test_clicking_each_button_acts(style, mdi, leading, button, check):
    st = style(leading)
    sw = add_window(mdi)
    rect = st.subControlRect(CC, title_option(sw), button, sw)
    assert (rect.center().x() < sw.width() / 2) == leading
    click(sw, rect.center())
    assert check(mdi, sw)


def test_title_drag_and_double_click(style, mdi):
    st = style(True)
    sw = add_window(mdi)
    label = st.subControlRect(CC, title_option(sw), SC.SC_TitleBarLabel, sw)
    left = Qt.MouseButton.LeftButton
    p = label.center()
    start = sw.pos()
    g = sw.mapToGlobal(p)
    send(sw, QEvent.Type.MouseMove, p)
    send(sw, QEvent.Type.MouseButtonPress, p, left, left)
    for i in range(1, 6):
        gi = g + QPoint(10 * i, 8 * i)                # the cursor moves; the window follows
        send(sw, QEvent.Type.MouseMove, sw.mapFromGlobal(gi), Qt.MouseButton.NoButton, left, gi)
        QTest.qWait(10)
    gi = g + QPoint(50, 40)
    send(sw, QEvent.Type.MouseButtonRelease, sw.mapFromGlobal(gi), left, Qt.MouseButton.NoButton, gi)
    QTest.qWait(50)
    assert sw.pos() == start + QPoint(50, 40)

    p = st.subControlRect(CC, title_option(sw), SC.SC_TitleBarLabel, sw).center()
    send(sw, QEvent.Type.MouseMove, p)
    send(sw, QEvent.Type.MouseButtonDblClick, p, left, left)
    QTest.qWait(80)
    assert sw.isMaximized()


def open_menu(sw, show):
    """Run show(), report where the system menu appeared, then close it."""
    menu = sw.systemMenu()
    seen = {}

    def grab():
        if menu.isVisible():
            seen["geometry"] = menu.geometry()
            menu.close()
        else:
            QTimer.singleShot(20, grab)
    QTimer.singleShot(20, grab)
    show()
    QTest.qWait(150)
    assert "geometry" in seen, "system menu did not open"
    return seen["geometry"]


def click_icon(st, sw):
    p = st.subControlRect(CC, title_option(sw), SC.SC_TitleBarSysMenu, sw).center()
    send(sw, QEvent.Type.MouseMove, p)
    send(sw, QEvent.Type.MouseButtonPress, p, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)


@pytest.mark.parametrize("leading", [True, False])
@pytest.mark.parametrize("minimized", [False, True])
def test_icon_menu_opens_under_the_icon(style, mdi, leading, minimized):
    st = style(leading)
    sw = add_window(mdi)
    if minimized:
        sw.showMinimized()
        QTest.qWait(50)
    contents = sw.contentsRect()
    geo = open_menu(sw, lambda: click_icon(st, sw))
    # Vertical placement is Qt's (below the title, or flipped above near the
    # screen bottom); only the horizontal anchor changes.
    if leading:   # icon on the right: right-aligned under it
        assert geo.right() == sw.mapToGlobal(contents.topRight()).x()
    else:         # Fusion layout: unchanged, under the icon on the left
        assert geo.left() == sw.mapToGlobal(contents.topLeft()).x()


def test_title_right_click_menu_stays_at_cursor(style, mdi):
    style(True)
    sw = add_window(mdi)
    p = QPoint(sw.width() // 2, 12)
    g = sw.mapToGlobal(p)
    geo = open_menu(sw, lambda: QApplication.sendEvent(
        sw, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, p, g)))
    assert geo.topLeft() == g


def test_icon_menu_after_theme_switch(style, mdi, app):
    style(True)
    sw = add_window(mdi)
    st = _SinglePassTitleStyle()          # what apply_theme_from_settings does
    app.setStyle(st)
    QTest.qWait(50)
    geo = open_menu(sw, lambda: click_icon(st, sw))
    assert geo.right() == sw.mapToGlobal(sw.contentsRect().topRight()).x()
