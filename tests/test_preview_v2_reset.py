"""V2 factory resets must retain the shared preview controls and camera."""
import importlib

import numpy as np
import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow


@pytest.fixture(scope='session')
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize('module_name,class_name', [
    ('crop_dialog_pro', 'CropDialogPro'),
    ('blemish_blaster', 'BlemishBlasterDialogPro'),
    ('clone_stamp', 'CloneStampDialogPro'),
    ('serviewer', 'SERViewer'),
])
def test_factory_reset_keeps_one_zoom_bar(qapp, tmp_path, module_name, class_name):
    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.widgets.preview_zoom import PreviewZoomBar
    module = importlib.import_module('setiastro.saspro.' + module_name)
    main = QMainWindow()
    main.settings = QSettings(str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat)
    image = np.full((160, 1600, 3), .3, dtype=np.float32)
    doc = ImageDocument(image)
    dialog = getattr(module, class_name)(main) if module_name == 'serviewer' else getattr(module, class_name)(main, doc)
    dialog.show()
    QTest.qWait(100)
    bar = dialog.zoom_bar
    bar.actions_by_name['actual'].trigger()
    scale = bar._scale()
    try:
        for _ in range(2):
            dialog._reset_to_factory()
            qapp.processEvents()
            assert dialog.zoom_bar is bar
            assert dialog.findChildren(PreviewZoomBar) == [bar]
            assert bar._scale() == pytest.approx(scale)
            np.testing.assert_array_equal(image, np.full_like(image, .3))
    finally:
        dialog.close()
        main.close()
