"""Send Qt events to the actual tool previews without injecting OS input."""
import numpy as np
import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QCheckBox, QLineEdit, QMainWindow

from conftest import wait_until
from setiastro.saspro.abe import ABEDialog
from setiastro.saspro.banding_blaster import BandingBlasterDialog
from setiastro.saspro.clahe import CLAHEDialogPro
from setiastro.saspro.convo import ConvoDeconvoDialog
from setiastro.saspro.curve_editor_pro import CurvesDialogPro
from setiastro.saspro.doc_manager import ImageDocument
from setiastro.saspro.luminancerecombine_dialog import RecombineLuminanceDialog
from setiastro.saspro.multiscale_decomp import MultiscaleDecompDialog
from setiastro.saspro.stat_stretch import StatisticalStretchDialog

KEY = Qt.Key.Key_Space
NO_MOD = Qt.KeyboardModifier.NoModifier
PRESS = QEvent.Type.KeyPress
RELEASE = QEvent.Type.KeyRelease


class MainWindow(QMainWindow):
    currentDocumentChanged = pyqtSignal(object)


@pytest.fixture
def setup_tool(tmp_path, qt_session):
    main = MainWindow()
    main.settings = QSettings(str(tmp_path / 'main.ini'), QSettings.Format.IniFormat)
    main.resize(900, 600)
    main.show()
    dialogs = []

    def make(cls):
        x, y = np.meshgrid(np.linspace(0, 1, 960), np.linspace(0, 1, 256))
        image = np.stack([.12 + .45 * x, .14 + .3 * x + .08 * y,
                          .11 + .35 * x], axis=-1).astype(np.float32)
        image[100:135, 250:290] += .2
        doc = ImageDocument(image)
        if cls is ConvoDeconvoDialog:
            dialog = cls(None, main, doc)
        else:
            dialog = cls(main, doc)
        dialogs.append(dialog)
        dialog.resize(1080, 700)
        dialog.show()
        QTest.qWait(20)
        return dialog, doc, main

    yield make
    from PyQt6 import sip
    for dialog in reversed(dialogs):
        if not sip.isdeleted(dialog):
            dialog.close()
    main.close()


def focus(dialog, view):
    dialog.activateWindow()
    view.setFocus()
    QTest.qWait(20)
    assert dialog.isActiveWindow()
    assert view.hasFocus()


def space(obj, kind=PRESS, modifier=NO_MOD, repeat=False):
    QApplication.sendEvent(obj, QKeyEvent(kind, KEY, modifier, ' ', repeat))


def camera(view):
    scroll = (view.horizontalScrollBar().value(), view.verticalScrollBar().value())
    return (view.transform(), view.scene().sceneRect(), scroll) if hasattr(view, 'scene') else scroll


def test_curves_scope_and_processing(setup_tool):
    dialog, doc, _ = setup_tool(CurvesDialogPro)
    dialog._apply_all_curves_once = lambda src, _luts: np.sqrt(src)
    dialog._quick_preview()
    focus(dialog, dialog.scroll)
    expected = dialog.label.pixmap().toImage()
    state = camera(dialog.scroll)

    space(dialog.scroll, modifier=Qt.KeyboardModifier.ShiftModifier)
    assert dialog.label.pixmap().toImage() == expected
    space(dialog.scroll)
    before = dialog.label.pixmap().toImage()
    assert before != expected
    for _ in range(3):
        space(dialog.scroll, RELEASE, repeat=True)
        space(dialog.scroll, repeat=True)
        assert dialog.label.pixmap().toImage() == before
    assert camera(dialog.scroll) == state
    space(dialog.scroll, RELEASE, modifier=Qt.KeyboardModifier.ShiftModifier)
    assert dialog.label.pixmap().toImage() == expected

    # The hold follows the key, not the focus: moving the focus to another
    # control keeps the original until Space is released.
    checkbox = QCheckBox('Control', dialog)
    checkbox.show()
    space(dialog.scroll)
    checkbox.setFocus()
    assert dialog._comparison.held
    space(checkbox, RELEASE)
    assert dialog.label.pixmap().toImage() == expected
    # Space on a focused control compares and leaves the control alone.
    QTest.keyPress(checkbox, KEY)
    assert dialog._comparison.held
    QTest.keyRelease(checkbox, KEY)
    assert not checkbox.isChecked()
    assert not dialog._comparison.held

    edit = QLineEdit('A', dialog)
    edit.show()
    edit.setFocus()
    edit.setCursorPosition(1)
    QTest.keyClick(edit, KEY)
    assert edit.text() == 'A '
    assert not dialog._comparison.held
    assert dialog.label.pixmap().toImage() == expected
    np.testing.assert_array_equal(dialog._preview_proc, np.sqrt(dialog._preview_orig))
    np.testing.assert_array_equal(dialog._preview_orig, doc.image)
    original = doc.image.copy()
    focus(dialog, dialog.scroll)
    space(dialog.scroll)
    dialog._apply()
    np.testing.assert_array_equal(doc.image, np.sqrt(original))
    assert not dialog._comparison.held


def test_zoomed_stat_stretch_result_and_stale_document(setup_tool):
    dialog, doc, main = setup_tool(StatisticalStretchDialog)
    view = dialog.preview_scroll
    # Deliver worker results deterministically through the real Qt slot.
    dialog.chk_auto_refresh.setChecked(False)
    dialog._full_timer.stop()
    dialog._set_preview_pixmap(np.sqrt(doc.image))
    dialog._zoom_at(2.5, view.viewport().rect().center())
    view.horizontalScrollBar().setValue(120)
    view.verticalScrollBar().setValue(90)
    focus(dialog, view)
    after = dialog.preview_label.pixmap().toImage()
    state = camera(view)
    space(view)
    before = dialog.preview_label.pixmap().toImage()
    assert before != after
    assert camera(view) == state

    def complete(old_doc, old_image, result):
        dialog._job_doc, dialog._job_image = old_doc, old_image
        dialog._job_mode = 'preview'
        dialog._on_stretch_done(result, '')

    fresh = np.clip(doc.image * 1.4, 0, 1)
    complete(doc, doc.image, fresh)
    assert dialog.preview_label.pixmap().toImage() == before
    assert camera(view) == state
    assert dialog._preview_qimg.pixelColor(10, 10).red() == int(fresh[10, 10, 0] * 255)
    space(view, RELEASE)
    assert dialog.preview_label.pixmap().toImage() not in (before, after)
    assert camera(view) == state

    space(view)
    new_doc = ImageDocument(doc.image * .5)
    main.currentDocumentChanged.emit(new_doc)
    new_before = dialog.preview_label.pixmap().toImage()
    assert new_before != before
    assert not dialog._comparison.held
    complete(doc, doc.image, fresh)
    assert dialog.preview_label.pixmap().toImage() == new_before
    assert dialog._preview_source is new_doc.image


def test_switch_hide_close_and_reactivation(setup_tool):
    first, doc, _ = setup_tool(CurvesDialogPro)
    second, _, _ = setup_tool(StatisticalStretchDialog)
    after = first.label.pixmap().toImage()
    focus(first, first.scroll)
    space(first.scroll)
    assert first._comparison.held
    focus(second, second.preview_scroll)
    assert not first._comparison.held
    assert first.label.pixmap().toImage() == after
    assert not second._comparison.held

    focus(first, first.scroll)
    space(first.scroll, repeat=True)
    assert not first._comparison.held
    space(first.scroll)
    assert first._comparison.held
    first.hide()
    assert not first._comparison.held

    third, _, _ = setup_tool(CurvesDialogPro)
    focus(third, third.scroll)
    space(third.scroll)
    assert third._comparison.held
    third.close()
    assert not third._comparison.held


@pytest.mark.parametrize('mode', [0, 2, 3])
def test_clahe_cached_modes_and_worker_refresh(setup_tool, mode):
    dialog, doc, _ = setup_tool(CLAHEDialogPro)
    wait_until(lambda: dialog._pm_after is not None)
    dialog.grp_mode.button(mode).click()
    focus(dialog, dialog.view)
    dialog.view.scale(1.7, 1.7)
    state = camera(dialog.view)
    old_after = dialog._pm_after.toImage()
    old_base = dialog.pix.pixmap().toImage()
    space(dialog.view)
    assert dialog.pix.pixmap().toImage() == dialog._pm_before.toImage()
    assert not dialog._clip.isVisible()
    assert camera(dialog.view) == state
    dialog._on_preview_ready(dialog._gen_box[0], np.clip(1.4 * doc.image, 0, 1), .01)
    assert dialog._pm_after.toImage() != old_after
    assert dialog.pix.pixmap().toImage() == dialog._pm_before.toImage()
    assert camera(dialog.view) == state
    space(dialog.view, RELEASE)
    assert dialog._clip.isVisible() == (mode == 2)
    assert camera(dialog.view) == state
    if mode != 2:
        assert dialog.pix.pixmap().toImage() != old_base


@pytest.mark.parametrize('cls', [ConvoDeconvoDialog, MultiscaleDecompDialog,
                                  BandingBlasterDialog, RecombineLuminanceDialog])
def test_shared_comparison_surface_and_overlay(setup_tool, cls):
    from PyQt6.QtGui import QColor, QPixmap
    from conftest import wait_for_preview_workers
    dialog, _, _ = setup_tool(cls)
    wait_for_preview_workers()
    cmp = dialog._cmp
    before = QPixmap(960, 256)
    before.fill(QColor('navy'))
    cmp.set_image_size(960, 256)
    cmp.set_before(before)
    cmp._grp.button(0).click()
    focus(dialog, dialog.view)
    state = camera(dialog.view)
    space(dialog.view)
    assert cmp._before.isVisible()
    assert cmp._before.pixmap().toImage() == before.toImage()
    assert not cmp._clip.isVisible()
    assert state == camera(dialog.view)
    QApplication.sendEvent(dialog, QEvent(QEvent.Type.WindowDeactivate))
    assert cmp._clip.isVisible()
    assert not cmp._before.isVisible()


def test_adbe_preview_overlay_and_apply_cache(setup_tool, monkeypatch):
    from setiastro.saspro import abe

    dialog, doc, main = setup_tool(ABEDialog)
    wait_until(lambda: dialog._preview_qimg is not None)
    view = dialog.preview_scroll
    dialog._autostretch_on = False
    expected = np.sqrt(doc.image)
    monkeypatch.setattr(abe, '_abe_dialog_compute',
                        lambda src, *_: (expected, src * .3, None, None))
    dialog._start_compute('preview')
    wait_until(lambda: dialog._job_thr is None and dialog._before_preview is not None)
    dialog._polygons.append([QPointF(100, 40), QPointF(300, 75), QPointF(200, 180)])
    dialog._redraw_overlay()
    after = dialog.preview_label.pixmap().toImage()
    assert after != dialog._base_pixmap.toImage()

    focus(dialog, view)
    state = camera(view)
    space(view)
    before = dialog.preview_label.pixmap().toImage()
    assert before != after
    assert camera(view) == state
    assert dialog._abe_cache['corrected'] is expected
    space(view, RELEASE)
    assert dialog.preview_label.pixmap().toImage() == after
    assert len(dialog._polygons) == 1
    assert camera(view) == state

    space(view)
    main.currentDocumentChanged.emit(ImageDocument(doc.image * .6))
    assert not dialog._comparison.held
    wait_until(lambda: dialog._disp_thr is None)
    assert dialog._before_preview is None


def test_adbe_before_keeps_original_display_stretch():
    from setiastro.saspro.abe import _render_comparison, _render_display_u8
    source = np.linspace(.07, .24, 21 * 23, dtype=np.float32).reshape(21, 23)
    after = source - .035
    (after_buf, _), (before_buf, _) = _render_comparison(after, source, True)
    np.testing.assert_array_equal(after_buf, _render_display_u8(after, True)[0])
    # Before looks exactly like the preview did before processing.
    np.testing.assert_array_equal(before_buf, _render_display_u8(source, True)[0])


def test_multiscale_roi_to_full_while_held(setup_tool):
    from PyQt6.QtGui import QColor, QImage
    from conftest import wait_for_preview_workers

    dialog, _, _ = setup_tool(MultiscaleDecompDialog)
    wait_for_preview_workers()
    cmp = dialog._cmp
    cmp._grp.button(0).click()
    focus(dialog, dialog.view)
    dialog.view.scale(1.3, 1.3)
    state = camera(dialog.view)
    original = cmp._before.pixmap().toImage()

    roi = QImage(100, 70, QImage.Format.Format_RGB32)
    roi.fill(QColor('green'))
    dialog._on_preview_result({'kind': 'roi', 'qimage': roi, 'rect': (40, 30, 140, 100)})
    assert dialog.pix_roi.isVisible()
    assert dialog.pix_roi.offset() == QPointF(40, 30)

    space(dialog.view)
    assert not dialog.pix_roi.isVisible()
    full = QImage(original.size(), QImage.Format.Format_RGB32)
    full.fill(QColor('orange'))
    dialog._on_preview_result({'kind': 'full', 'qimage': full})
    assert cmp._before.isVisible()
    assert cmp._before.pixmap().toImage() == original
    assert camera(dialog.view) == state
    space(dialog.view, RELEASE)
    assert dialog.pix_base.isVisible()
    assert dialog.pix_base.pixmap().toImage() == full
    assert dialog.pix_roi.pixmap().isNull()
    assert camera(dialog.view) == state


def test_adbe_background_model_preview_is_not_compared(setup_tool, monkeypatch):
    from setiastro.saspro import abe

    dialog, doc, _ = setup_tool(ABEDialog)
    wait_until(lambda: dialog._preview_qimg is not None)
    dialog._autostretch_on = False
    dialog.chk_preview_bg.setChecked(True)
    monkeypatch.setattr(abe, '_abe_dialog_compute',
                        lambda src, *_: (np.sqrt(src), src * .3, None, None))
    dialog._start_compute('preview')
    wait_until(lambda: dialog._job_thr is None and dialog._abe_cache is not None)
    assert dialog._before_preview is None
    focus(dialog, dialog.preview_scroll)
    shown = dialog.preview_label.pixmap().toImage()
    space(dialog.preview_scroll)
    assert not dialog._comparison.held
    assert dialog.preview_label.pixmap().toImage() == shown
    dialog.chk_preview_bg.setChecked(False)  # The setting persists.


def test_adbe_result_for_replaced_image_still_installs(setup_tool, monkeypatch):
    """A preview run whose source image was replaced in the same document keeps
    upstream behaviour: its own result and matching original are shown."""
    from setiastro.saspro import abe

    dialog, doc, _ = setup_tool(ABEDialog)
    wait_until(lambda: dialog._preview_qimg is not None)
    dialog._autostretch_on = False
    dialog.chk_preview_bg.setChecked(False)
    old_image = doc.image
    monkeypatch.setattr(abe, '_abe_dialog_compute',
                        lambda src, *_: (np.sqrt(src), src * .3, None, None))
    dialog._start_compute('preview')
    doc.image = old_image * .5
    wait_until(lambda: dialog._job_thr is None and dialog._before_preview is not None)
    assert dialog._comparison_source is not None
    np.testing.assert_allclose(dialog._comparison_source, old_image, atol=1e-6)
    np.testing.assert_allclose(dialog._preview_source_f01, np.sqrt(old_image), atol=1e-6)


@pytest.mark.parametrize('cls', [CLAHEDialogPro, ConvoDeconvoDialog, CurvesDialogPro,
                                  StatisticalStretchDialog, ABEDialog])
def test_space_in_numeric_field_compares(setup_tool, cls):
    from PyQt6.QtWidgets import QAbstractSlider, QAbstractSpinBox
    from conftest import wait_for_preview_workers
    from setiastro.saspro.widgets.hold_preview import _takes_text

    dialog, _, _ = setup_tool(cls)
    wait_for_preview_workers()
    if cls is CurvesDialogPro:
        dialog._apply_all_curves_once = lambda src, _luts: np.sqrt(src)
        dialog._quick_preview()
        dialog.pt_x.setEnabled(True)  # Point editors are enabled with a selection.
    hold = (dialog._cmp._keyboard_hold if cls is ConvoDeconvoDialog
            else dialog._keyboard_hold if cls is CLAHEDialogPro
            else dialog._comparison)
    fields = [s for kind in (QAbstractSpinBox, QLineEdit, QAbstractSlider)
              for s in dialog.findChildren(kind)
              if s.isVisible() and s.isEnabled()
              and s.focusPolicy() != Qt.FocusPolicy.NoFocus
              and not isinstance(s.parent(), (QAbstractSpinBox,))
              and not s.objectName().startswith('qt_scrollarea')]
    assert fields, cls.__name__
    assert not any(_takes_text(s) for s in fields), cls.__name__
    value = lambda s: s.text() if isinstance(s, QLineEdit) else s.value()
    for field in fields[:4]:
        dialog.activateWindow()
        field.setFocus()
        QTest.qWait(20)
        assert field.hasFocus()
        start = value(field)
        compare = bool(hold._can_compare())
        QTest.keyPress(field, KEY)
        assert hold.held == compare, (cls.__name__, type(field).__name__)
        QTest.keyRelease(field, KEY)
        assert not hold.held
        assert value(field) == start


@pytest.mark.parametrize('cls', [CurvesDialogPro, StatisticalStretchDialog])
def test_wheel_zoom_while_held_keeps_before_aligned(setup_tool, cls):
    from PyQt6.QtCore import QPoint
    dialog, doc, _ = setup_tool(cls)
    if cls is CurvesDialogPro:
        dialog._apply_all_curves_once = lambda src, _luts: np.sqrt(src)
        dialog._quick_preview()
        view, label = dialog.scroll, dialog.label
        zoom = lambda: dialog._zoom
    else:
        dialog.chk_auto_refresh.setChecked(False)
        dialog._full_timer.stop()
        dialog._set_preview_pixmap(np.sqrt(doc.image))
        view, label = dialog.preview_scroll, dialog.preview_label
        zoom = lambda: dialog._preview_scale
    focus(dialog, view)
    space(view)
    before_fit = label.pixmap().toImage()
    start = zoom()
    pos = view.viewport().rect().center()
    for _ in range(3):
        QApplication.sendEvent(view.viewport(), QWheelEvent(
            QPointF(pos), QPointF(view.viewport().mapToGlobal(pos)), QPoint(), QPoint(0, 120),
            Qt.MouseButton.NoButton, NO_MOD, Qt.ScrollPhase.NoScrollPhase, False))
    assert zoom() > start
    held_zoomed = label.pixmap().toImage()
    assert held_zoomed.size() != before_fit.size()
    state = camera(view)
    space(view, RELEASE)
    after_zoomed = label.pixmap().toImage()
    assert after_zoomed.size() == held_zoomed.size()
    assert after_zoomed != held_zoomed
    assert camera(view) == state


def test_layers_preview_hold_and_transform_pan(qt_session):
    from PyQt6.QtGui import QColor, QPixmap
    from setiastro.saspro.layers_dock import LayersPreviewWindow

    def solid(color):
        pm = QPixmap(64, 48)
        pm.fill(QColor(color))
        return pm

    win = LayersPreviewWindow()
    try:
        win.resize(500, 400)
        win.show()
        canvas = win.canvas
        canvas.set_images(solid('red'), solid('blue'))
        focus(win, canvas)
        def at_right():
            # Inside the drawn image, right of the split: the zoom bar's
            # height differs per platform, so the fitted image may not
            # reach the canvas edges.
            image = canvas.grab().toImage()
            dpr = image.devicePixelRatio()
            r = canvas._img_rect()
            return image.pixelColor(int((r.left() + r.width() * .85) * dpr),
                                    int(r.center().y() * dpr))
        assert at_right() == QColor('blue')   # split: After right

        space(canvas)
        assert canvas.hold_before
        assert at_right() == QColor('red')    # whole frame Before
        space(canvas, RELEASE)
        assert not canvas.hold_before
        assert at_right() == QColor('blue')   # split restored

        win._tf_t = object()          # transforming: Space+drag pans, no comparison
        space(canvas)
        assert not canvas.hold_before and canvas._space_down
        space(canvas, RELEASE)
        assert not canvas._space_down
    finally:
        win._tf_t = None
        win.close()
