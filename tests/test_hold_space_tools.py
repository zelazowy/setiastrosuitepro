"""Hold-Space comparison in every tool preview wired to the shared helper."""
import importlib

import numpy as np
import pytest
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QAbstractScrollArea, QMessageBox

from conftest import wait_for_preview_workers, wait_until
from setiastro.saspro.doc_manager import ImageDocument
from setiastro.saspro.widgets.image_utils import float_to_qimage_rgb8
from test_hold_space import MainWindow, RELEASE, focus, space


def _sqrt_pixmap(arr):
    return QPixmap.fromImage(float_to_qimage_rgb8(np.sqrt(np.clip(arr, 0, 1))))


def _ghs(d):
    d._update_preview_pix(np.sqrt(d._preview_img))


def _selective(module):
    def prepare(d):
        mod = importlib.import_module('setiastro.saspro.' + module)
        mod._apply_selective_adjustments = lambda base, *a, **k: np.sqrt(base)
        d._update_preview_pixmap()
    return prepare


def _wavescale(prev, orig):
    def prepare(d):
        setattr(d, prev, np.sqrt(getattr(d, orig)))
        d._pm_preview = None
        d._show_preview()
    return prepare


def _texture(d):
    d._pix_processed = _sqrt_pixmap(d.doc.image)
    d._show_pixmap(d._pix_processed)


def _spikes(d):
    d._update_preview((np.sqrt(d._img_src) * 255).astype(np.uint8).copy())


CASES = [
    # module, class, ctor(main, doc), preview, shown image, prepare
    ('pedestal', 'RemovePedestalDialog', None, 'scroll', 'label', None),
    ('star_stretch', 'StarStretchDialog', None, 'scroll', 'label', None),
    ('histogram_transform_pro', 'HistogramTransformDialogPro', None, 'scroll', 'lbl_preview', None),
    ('ghs_dialog_pro', 'GhsDialogPro', None, 'scroll', 'label', _ghs),
    ('selective_color', 'SelectiveColorCorrection', lambda m, d: (None, d, m),
     'scroll', 'lbl_preview', _selective('selective_color')),
    ('selective_luma', 'SelectiveLuminanceCorrection', lambda m, d: (None, d, m),
     'scroll', 'lbl_preview', _selective('selective_luma')),
    ('halobgon', 'HaloBGonDialogPro', None, 'view', 'pix', None),
    ('morphology', 'MorphologyDialogPro', None, 'view', 'pix', None),
    ('wavescalede', 'WaveScaleDarkEnhancerDialogPro', None, 'view', 'pix',
     _wavescale('preview', 'original')),
    ('wavescale_hdr', 'WaveScaleHDRDialogPro', None, 'view', 'pix',
     _wavescale('preview_rgb', 'original_rgb')),
    ('texture_clarity', 'TextureClarityDialog', None, 'scroll', 'preview_lbl', _texture),
    ('fx_module', 'FXDialog', None, 'scroll', 'preview_lbl', None),
    ('star_spikes', 'StarSpikesDialogPro', lambda m, d: (m, None, d), 'view', 'pix', _spikes),
]


def assert_badge(cmp, view):
    """The "Original" badge is up, in the visible part of the preview."""
    badge = cmp._badge
    assert badge is not None and badge.isVisible()
    assert badge.text() == 'Original'
    assert badge.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    host = badge.parentWidget()
    assert host is view or view.isAncestorOf(host) or host.isAncestorOf(view)
    area = host.parentWidget()
    assert host is view or (isinstance(area, QAbstractScrollArea) and host is area.viewport())
    assert host.rect().contains(badge.geometry())


@pytest.fixture
def no_message_boxes(monkeypatch):
    for name in ('warning', 'critical', 'information'):
        monkeypatch.setattr(QMessageBox, name,
                            staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))


def _camera(view):
    if isinstance(view, QAbstractScrollArea):
        scroll = (view.horizontalScrollBar().value(), view.verticalScrollBar().value())
        return (view.transform(), scroll) if hasattr(view, 'transform') else scroll
    return None


@pytest.mark.parametrize('case', CASES, ids=[c[1] for c in CASES])
def test_tool_hold_space(case, tmp_path, qt_session, no_message_boxes):
    module, cls_name, ctor, view_attr, shown_attr, prepare = case
    cls = getattr(importlib.import_module('setiastro.saspro.' + module), cls_name)
    main = MainWindow()
    main.settings = QSettings(str(tmp_path / 'main.ini'), QSettings.Format.IniFormat)
    main.show()
    x, y = np.meshgrid(np.linspace(0, 1, 640), np.linspace(0, 1, 300))
    image = np.stack([.12 + .45 * x, .14 + .3 * x + .08 * y, .11 + .35 * x],
                     axis=-1).astype(np.float32)
    doc = ImageDocument(image)
    dialog = cls(*ctor(main, doc)) if ctor else cls(main, doc)
    try:
        dialog.resize(1000, 650)
        dialog.show()
        QTest.qWait(20)
        if prepare is not None:
            # A default-settings render still running must not replace the
            # result the case installs.
            QTest.qWait(300)
            wait_for_preview_workers()
            prepare(dialog)
        cmp = dialog._comparison
        wait_until(cmp._can_compare)
        view = getattr(dialog, view_attr)

        def shown():
            if shown_attr is None:
                return view.grab().toImage()
            return getattr(dialog, shown_attr).pixmap().toImage()

        focus(dialog, view)
        after, state = shown(), _camera(view)
        space(view, modifier=Qt.KeyboardModifier.ShiftModifier)
        assert not cmp.held and shown() == after
        space(view)
        assert cmp.held
        assert_badge(cmp, view)
        before = shown()
        assert before != after
        assert before.size() == after.size()
        space(view, repeat=True)
        space(view, RELEASE, repeat=True)
        assert cmp.held and shown() == before
        assert _camera(view) == state
        space(view, RELEASE)
        assert not cmp.held
        assert not cmp._badge.isVisible()
        assert shown() == after
        assert _camera(view) == state
        space(view)
        dialog.hide()
        assert not cmp.held
    finally:
        dialog.close()
        main.close()


def test_pedestal_result_while_held(tmp_path, qt_session):
    from setiastro.saspro.pedestal import RemovePedestalDialog
    main = MainWindow()
    main.settings = QSettings(str(tmp_path / 'main.ini'), QSettings.Format.IniFormat)
    main.show()
    x = np.tile(np.linspace(.2, .8, 400, dtype=np.float32), (200, 1))
    doc = ImageDocument(np.stack([x, x, x], axis=-1))
    d = RemovePedestalDialog(main, doc)
    try:
        d.show()
        wait_until(lambda: d._preview_src is not None)
        focus(d, d.scroll)
        space(d.scroll)
        before = d.label.pixmap().toImage()
        # A newer worker result while Before is shown: stays hidden until release.
        newer = float_to_qimage_rgb8(np.sqrt(doc.image))
        d._on_preview_ready({'doc': d.doc, 'src': doc.image, 'params': d._preview_params,
                             'out': np.sqrt(doc.image), 'vals': d._preview_vals,
                             'clipped': d._preview_clipped[0], 'total': d._preview_clipped[1],
                             'qimg': newer})
        assert d.label.pixmap().toImage() == before
        np.testing.assert_array_equal(d._preview, np.sqrt(doc.image))
        space(d.scroll, RELEASE)
        assert d.label.pixmap().toImage() != before
        # A document switch while held drops the comparison and its original.
        space(d.scroll)
        main.currentDocumentChanged.emit(ImageDocument(doc.image * .5))
        assert not d._comparison.held and d._comparison.result is None
    finally:
        d.close()
        main.close()


def test_astrospike_hides_spikes_while_held(tmp_path, qt_session):
    from setiastro.saspro.astrospike_python import AstroSpikeWindow
    image = np.tile(np.linspace(.1, .6, 300, dtype=np.float32), (200, 1))
    rgb = np.stack([image] * 3, axis=-1)
    d = AstroSpikeWindow((rgb * 255).astype(np.uint8), rgb, None)
    try:
        d.show()
        calls = []
        d.canvas.renderer.render = lambda *a, **k: calls.append(1)
        d.canvas.config = d.canvas.config or object()
        d.canvas.stars = [object()]
        d.canvas.grab()
        assert calls
        focus(d, d.canvas)
        space(d.canvas)
        assert d._comparison.held
        calls.clear()
        d.canvas.grab()
        assert not calls
        space(d.canvas, RELEASE)
        d.canvas.grab()
        assert calls
    finally:
        d.close()


def test_palette_adjust_hold_space(qt_session):
    from setiastro.saspro.perfect_palette_picker import PaletteAdjustDialog
    x = np.tile(np.linspace(.1, .7, 300, dtype=np.float32), (150, 1))
    d = PaletteAdjustDialog(np.stack([x, x * .8, x * .6], -1), 'SHO', x, x * .8, x * .6, None)
    try:
        d.show()
        # The build needs the picker window; deliver its result through the slot.
        d._thr_factors = d._factors()
        out = np.sqrt(d.base_rgb)
        d._on_built(('ok', (out, float_to_qimage_rgb8(out))))
        assert d._comparison._can_compare()
        focus(d, d.preview_area)
        after = d.preview_label.pixmap().toImage()
        space(d.preview_area)
        assert d.preview_label.pixmap().toImage() != after
        space(d.preview_area, RELEASE)
        assert d.preview_label.pixmap().toImage() == after
        d.chk_show_adj.setChecked(False)
        space(d.preview_area)
        assert not d._comparison.held
    finally:
        d.close()
