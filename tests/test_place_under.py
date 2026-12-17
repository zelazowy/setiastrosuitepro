"""PreviewZoomBar.place_under in each kind of parent the tools use."""
import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QGraphicsScene, QGraphicsView, QGridLayout,
                             QHBoxLayout, QLabel, QScrollArea, QSplitter, QStackedWidget,
                             QVBoxLayout, QWidget)

from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar, preview_area


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def bar_for(host, view):
    return PreviewZoomBar(host, view.viewport(), zoom_in=lambda: None, zoom_out=lambda: None,
                          actual=lambda: None, fit=lambda: None, scale=lambda: 1.0)


def check_under(host, view, bar):
    host.resize(600, 400)
    host.show()
    QTest.qWait(20)
    v = view.mapTo(host, QPoint(0, 0))
    b = bar.mapTo(host, QPoint(0, 0))
    assert bar.isVisible()
    assert b.x() == v.x()
    assert 0 <= b.y() - (v.y() + view.height()) <= 10
    host.close()


def view_with_scene():
    return QGraphicsView(QGraphicsScene(0, 0, 100, 100))


def test_vertical_layout(app):
    host = QWidget(); lay = QVBoxLayout(host)
    lay.addWidget(QLabel("above")); view = view_with_scene(); lay.addWidget(view, 1)
    lay.addWidget(QLabel("controls"))
    bar = bar_for(host, view); bar.place_under(view)
    assert lay.indexOf(bar) == lay.indexOf(view) + 1
    assert lay.stretch(lay.indexOf(view)) == 1
    check_under(host, view, bar)


@pytest.mark.parametrize("kind", ["hbox", "grid", "splitter", "stack"])
def test_other_parents_get_a_column(app, kind):
    host = QWidget(); outer = QVBoxLayout(host); view = view_with_scene()
    side = QLabel("controls")
    if kind == "hbox":
        row = QHBoxLayout(); row.addWidget(side); row.addWidget(view, 3); outer.addLayout(row)
    elif kind == "grid":
        grid = QGridLayout(); grid.addWidget(side, 0, 0); grid.addWidget(view, 0, 1); outer.addLayout(grid)
    elif kind == "splitter":
        # The preview is not the last pane: it must keep its index.
        split = QSplitter(); split.addWidget(view); split.addWidget(side); outer.addWidget(split)
    else:
        stack = QStackedWidget(); stack.addWidget(QLabel("other")); stack.addWidget(view)
        stack.setCurrentWidget(view); outer.addWidget(stack)
    bar = bar_for(host, view); bar.place_under(view)
    column = view.parentWidget()
    assert column.layout().indexOf(view) == 0 and column.layout().indexOf(bar) == 1
    if kind == "hbox":
        assert row.stretch(row.indexOf(column)) == 3
    if kind == "splitter":
        assert split.indexOf(column) == 0 and split.count() == 2
    if kind == "stack":
        assert stack.currentWidget() is column
    check_under(host, view, bar)


def test_preview_area_finds_outer_scroll_area(app):
    host = QWidget(); lay = QVBoxLayout(host)
    view = view_with_scene()
    outer = QScrollArea(); outer.setWidget(view); lay.addWidget(outer)
    assert preview_area(view.viewport(), host) is outer
    plain = QWidget(host)
    assert preview_area(plain, host) is plain


def test_under_creates_and_places(app):
    host = QWidget(); lay = QVBoxLayout(host); view = view_with_scene(); lay.addWidget(view)
    bar = PreviewZoomBar.under(host, view.viewport(), zoom_in=lambda: None,
                               zoom_out=lambda: None, actual=lambda: None, fit=lambda: None,
                               scale=lambda: 1.0)
    assert lay.indexOf(bar) == 1


def test_not_in_a_layout_is_an_error(app):
    view = view_with_scene()
    bar = bar_for(QWidget(), view)
    with pytest.raises(ValueError):
        bar.place_under(view)
