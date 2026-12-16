"""Packaged verification for the asynchronous renderer and custom input."""

def check_hold_space(app):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from time import monotonic

    import numpy as np
    from PyQt6.QtCore import QPointF, QSettings, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QLabel, QMainWindow, QPushButton

    from setiastro.saspro.abe import ABEDialog
    from setiastro.saspro.clahe import CLAHEDialogPro
    from setiastro.saspro.convo import ConvoDeconvoDialog
    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.thread_keeper import LIVE_THREADS, thread_running

    def wait_for(ready):
        until = monotonic() + 60
        while not ready():
            assert monotonic() < until, "Tool preview timed out"
            QTest.qWait(20)

    def focus(dialog, preview):
        dialog.raise_()
        dialog.activateWindow()
        preview.setFocus()
        wait_for(lambda: preview.hasFocus() and dialog.isActiveWindow())

    def compare(dialog, preview, shown, showing_before):
        focus(dialog, preview)
        after = shown()
        QTest.keyPress(preview, Qt.Key.Key_Space)
        assert showing_before(), type(dialog).__name__
        assert shown() != after, type(dialog).__name__
        badges = [b for b in dialog.findChildren(QLabel, "holdPreviewBadge") if b.isVisible()]
        assert len(badges) == 1 and badges[0].text(), type(dialog).__name__
        QTest.keyRelease(preview, Qt.Key.Key_Space)
        assert not showing_before(), type(dialog).__name__
        assert shown() == after, type(dialog).__name__
        assert not any(b.isVisible() for b in dialog.findChildren(QLabel, "holdPreviewBadge"))
        # Space on a focused button compares and does not click it.
        buttons = [b for b in dialog.findChildren(QPushButton)
                   if b.isVisible() and b.isEnabled() and b.focusPolicy() & Qt.FocusPolicy.TabFocus]
        assert buttons, type(dialog).__name__
        clicks = []
        buttons[0].clicked.connect(lambda: clicks.append(1))
        focus(dialog, buttons[0])
        QTest.keyPress(buttons[0], Qt.Key.Key_Space)
        assert showing_before(), type(dialog).__name__
        QTest.keyRelease(buttons[0], Qt.Key.Key_Space)
        assert not showing_before() and clicks == [], type(dialog).__name__

    with TemporaryDirectory(prefix="sas-space-compare-build-check-") as directory:
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, directory)
        app.setOrganizationName("SASHoldSpaceBuildQA")
        app.setApplicationName("HoldSpace")
        main = QMainWindow()
        main.settings = QSettings(str(Path(directory) / "main.ini"), QSettings.Format.IniFormat)
        main.show()
        x, y = np.meshgrid(np.linspace(0, 1, 960), np.linspace(0, 1, 288))
        pixels = np.stack([.12 + .45 * x, .14 + .3 * x + .08 * y,
                           .11 + .35 * x], axis=-1).astype(np.float32)
        pixels[100:135, 250:290] += .2

        doc = ImageDocument(pixels.copy())
        clahe = CLAHEDialogPro(main, doc)
        clahe.resize(1050, 700)
        clahe.show()
        wait_for(lambda: clahe._pm_after is not None)
        clahe.grp_mode.button(0).click()
        compare(clahe, clahe.view, lambda: clahe.pix.pixmap().toImage(),
                lambda: clahe._hold_before)
        clahe.close()

        adbe = ABEDialog(main, doc)
        adbe.resize(1050, 700)
        adbe.show()
        wait_for(lambda: adbe._preview_qimg is not None)
        adbe._start_compute("preview")
        wait_for(lambda: adbe._before_preview is not None and adbe._job_thr is None)
        compare(adbe, adbe.preview_scroll, lambda: adbe.preview_label.pixmap().toImage(),
                lambda: adbe._comparison.held)
        adbe.close()

        convo = ConvoDeconvoDialog(None, main, doc)
        convo.resize(1050, 700)
        convo.show()
        convo._original_image = pixels
        convo._preview_result = np.sqrt(pixels)
        convo._refresh_display()
        convo._cmp._grp.button(0).click()
        compare(convo, convo.view, lambda: convo._cmp._clip.isVisible(),
                lambda: convo._cmp._keyboard_hold.held)
        view = convo.view
        pos = view.mapFromScene(QPointF(480, 144))
        target = view.mapToScene(pos)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.ShiftModifier, pos)
        assert convo.view.ls_center == (target.x(), target.y())
        convo.close()
        wait_for(lambda: not any(thread_running(thread) for thread in list(LIVE_THREADS)))
        np.testing.assert_array_equal(doc.image, pixels)
        main.close()
    print("Frozen check passed: CLAHE, ADBE and Convolution Space compare, badge, button focus and Shift-click", flush=True)
