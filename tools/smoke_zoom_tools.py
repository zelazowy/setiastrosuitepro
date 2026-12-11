"""Exercise additional zoom adapters in the real main-window context."""
import faulthandler
import importlib
import json
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace

import numpy as np
from astropy.io import fits
from PyQt6.QtCore import QSettings, QRect, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

faulthandler.dump_traceback_later(180, exit=True)
state = Path(tempfile.mkdtemp(prefix='sas-zoom-broad-'))
os.environ['MPLCONFIGDIR'] = str(state / 'mpl')
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(state))
app = QApplication([])
app.setOrganizationName('SASZoomBroadQA')
app.setApplicationName('AdditionalTools')
app.setQuitOnLastWindowClosed(False)
from setiastro.saspro.gui.main_window import AstroSuiteProMainWindow
from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar
from setiastro.saspro.thread_keeper import LIVE_THREADS, thread_running
AstroSuiteProMainWindow._preload_settings = lambda self: None
AstroSuiteProMainWindow._show_welcome = lambda self: None
main = AstroSuiteProMainWindow(version='zoom QA')
main.show()
rgb = np.repeat(np.tile(np.linspace(.03, .7, 1600, dtype=np.float32), (128, 1))[..., None], 3, axis=2)
mono = rgb[..., 0].copy()
path = state / 'synthetic-frame.fits'
fits.writeto(path, mono)
doc = main.docman.open_array(rgb, title='QA RGB')
main.docman.open_array(mono, title='QA luminance')
main.docman.set_active_document(doc)
QTest.qWait(100)
for window in main.mdi.subWindowList():
    if main.docman._base_from_subwindow(window) is doc:
        main.mdi.setActiveSubWindow(window)
        break
results = []

def dismiss_messages():
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, QMessageBox) and widget.isVisible():
            results.append({'prompt': widget.text(), 'status': 'dismissed'})
            widget.done(QMessageBox.StandardButton.Cancel)

timer = QTimer()
timer.timeout.connect(dismiss_messages)
timer.start(50)

def run(module_name, class_name, *args, **kwargs):
    label = module_name + '.' + class_name
    print('OPEN', label, flush=True)
    dialog = None
    try:
        cls = getattr(importlib.import_module('setiastro.saspro.' + module_name), class_name)
        dialog = cls(*args, **kwargs)
        dialog.show()
        QTest.qWait(150)
        if class_name == 'ContinuumSubtractTab':
            detail_results = []
            def check_detail():
                detail = QApplication.activeModalWidget()
                try:
                    assert detail is not None and hasattr(detail, 'zoom_bar')
                    for key in ('actual', 'in', 'out', 'fit'):
                        detail.zoom_bar.actions_by_name[key].trigger()
                    detail_results.append(True)
                except Exception as error:
                    detail_results.append(repr(error))
                finally:
                    if detail is not None:
                        detail.accept()
            from setiastro.saspro.widgets.image_utils import numpy_to_qimage
            QTimer.singleShot(100, check_detail)
            dialog._showEnlarged(QPixmap.fromImage(numpy_to_qimage(rgb)))
            assert detail_results == [True], detail_results
            results.append({'tool': label, 'status': 'passed', 'controllers': 1})
            return
        bars = [dialog.zoom_bar] if hasattr(dialog, 'zoom_bar') else dialog.findChildren(PreviewZoomBar)
        assert bars, 'No shared zoom controller'
        for bar in bars:
            bar.refresh()
            for key in ('actual', 'in', 'out', 'fit'):
                bar.actions_by_name[key].trigger()
                app.processEvents()
            assert np.isfinite(bar._scale()) and bar._scale() > 0
        results.append({'tool': label, 'status': 'passed', 'controllers': len(bars)})
    except Exception as error:
        results.append({'tool': label, 'status': 'failed', 'error': repr(error)})
        print('FAIL', label, repr(error), flush=True)
    finally:
        if dialog is not None:
            dialog.close()
        deadline = time.monotonic()+30
        while any(thread_running(t) for t in list(LIVE_THREADS)):
            assert time.monotonic() < deadline, 'Worker did not finish'
            QTest.qWait(20)
        QTest.qWait(40)

for module, name, args, kwargs in [
    ('convo', 'ConvoDeconvoDialog', (main.docman,), {'parent': main, 'doc': doc}),
    ('multiscale_decomp', 'MultiscaleDecompDialog', (main, doc), {}),
    ('signature_insert', 'SignatureInsertDialogPro', (main, doc), {}),
    ('narrowbandintegration', 'NarrowbandIntegrationDialog', (), {'doc_manager': main.docman, 'parent': main}),
    ('narrowband_normalization', 'NarrowbandNormalization', (), {'doc_manager': main.docman, 'parent': main}),
    ('nbtorgb_stars', 'NBtoRGBStars', (), {'doc_manager': main.docman, 'parent': main}),
    ('perfect_palette_picker', 'PerfectPalettePicker', (), {'doc_manager': main.docman, 'parent': main}),
    ('continuum_subtract', 'ContinuumSubtractTab', (main.docman,), {'document': doc, 'parent': main}),
    ('continuum_subtract', 'QPreviewDialog', ([],), {'parent': main}),
    ('stacking_suite', '_SimplePickDialog', (rgb,), {'parent': main}),
    ('stacking_suite', 'ReferenceFrameReviewDialog', (str(path), {'star_count': 10, 'eccentricity': .1, 'mean': .25}), {'parent': main}),
    ('ser_batch_dialog', '_AnchorPickerDialog', (main, mono), {}),
    ('exoplanet_detector', 'ReferenceOverlayDialog', (mono, [], .25), {'parent': main}),
    ('magnitude_tool', 'MagnitudeRegionDialog', (main, main.docman), {}),
    ('magnitude_tool', 'FullImageAnnotatedDialog', (main, (rgb*255).astype(np.uint8), np.zeros_like(mono, dtype=bool), QRect(0,0,20,20)), {}),
    ('image_combine', 'ImageCombineDialog', (main,), {}),
    ('snr_tool', 'RegionPickerDialog', (main, main.docman), {}),
    ('mosaic_master', 'MosaicPreviewWindow', (rgb,), {'parent': main, 'title': 'QA mosaic'}),
    ('survey_gradient', 'SurveyGradientDialog', (main, doc), {}),
    ('blink_comparator_pro', 'BlinkTab', (), {'doc_manager': main.docman, 'parent': main}),
    ('comet_stacking', 'CometCentroidPreview', ([str(path)],), {'parent': main}),
    ('star_spikes', 'StarSpikesDialogPro', (), {'parent': main, 'doc_manager': main.docman, 'initial_doc': doc, 'follow_active': False}),
    ('add_stars', 'AddStarsDialog', (main,), {}),
    ('supernovaasteroidhunter', 'ResultsDialog', ({},), {'parent': main}),
    ('image_peeker_pro', 'PreviewPane', (), {'parent': main}),
    ('live_stacking', 'LiveStackWindow', (), {'parent': main, 'doc_manager': main.docman}),
    ('wimi', 'WIMIDialog', (), {'parent': main, 'doc_manager': main.docman, 'settings': main.settings}),
    ('astrospike_python', 'AstroSpikeWindow', ((rgb*255).astype(np.uint8), rgb, SimpleNamespace(log=lambda text: None)), {}),
    ('widgets.preview_dialogs', 'ImagePreviewDialog', (rgb,), {'parent': main}),
]:
    run(module, name, *args, **kwargs)

main._force_close_all = True
main._is_restarting = True
main.close()
app.aboutToQuit.emit()
app.processEvents()
output = Path('qa/broad-smoke.json')
output.parent.mkdir(exist_ok=True)
output.write_text(json.dumps(results, indent=2)+'\n')
faulthandler.cancel_dump_traceback_later()
print(json.dumps(results, indent=2), flush=True)
raise SystemExit(any(item.get('status')=='failed' for item in results))
