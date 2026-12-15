"""Packaged verification: image window title bar buttons on the left."""

def check_title_buttons(app):
    from PyQt6.QtCore import QRect
    from PyQt6.QtWidgets import QLabel, QMdiArea, QStyle, QStyleOptionTitleBar
    from PyQt6.QtTest import QTest

    from setiastro.saspro.gui.mixins.theme_mixin import _SinglePassTitleStyle

    assert _SinglePassTitleStyle.title_buttons_leading, "Leading layout is off on macOS"
    style = _SinglePassTitleStyle()
    app.setStyle(style)
    mdi = QMdiArea()
    mdi.resize(500, 300)
    mdi.show()
    sw = mdi.addSubWindow(QLabel("view"))
    sw.setGeometry(10, 10, 400, 200)
    sw.show()
    QTest.qWait(100)
    opt = QStyleOptionTitleBar()
    opt.initFrom(sw)
    opt.titleBarFlags = sw.windowFlags()
    opt.subControls = QStyle.SubControl.SC_All
    opt.rect = QRect(4, 4, sw.width() - 8, 24)
    cc, sc = QStyle.ComplexControl.CC_TitleBar, QStyle.SubControl
    x = {n: style.subControlRect(cc, opt, s, sw).x() for n, s in (
        ("close", sc.SC_TitleBarCloseButton), ("min", sc.SC_TitleBarMinButton),
        ("max", sc.SC_TitleBarMaxButton), ("label", sc.SC_TitleBarLabel))}
    assert x["close"] < x["min"] < x["max"] < x["label"], x
    mdi.close()
    print("Frozen check passed: macOS title bar buttons on the left", flush=True)
