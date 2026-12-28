"""Open one redesigned tool on a large screen, use it with the mouse, and print the results as JSON.

    python tests/redesign_probe.py <module> <class> [screenshot.png]
"""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

here = Path(__file__).parent
source = (here / "window_size_probe.py").read_text(encoding="utf-8").split("views = {v for bar")[0]
sys.path.insert(0, str(here))
from PyQt6.QtWidgets import QDialog  # noqa: E402
real_exec = QDialog.exec                                 # the probe replaces it
if "WhiteBalanceDialog" in sys.argv:                     # a field of stars for the detection
    source = source.replace('opened = source.split("bar = next(")[0]', '''opened = source.split("bar = next(")[0].replace(
    "img8 = (img", """_rng = np.random.default_rng(1)
_yy, _xx = np.mgrid[-6:7, -6:7]
for _x, _y, _c in zip(_rng.integers(8, img.shape[1] - 8, 1500), _rng.integers(8, img.shape[0] - 8, 1500),
                      _rng.uniform((.2, .15, .1), (.5, .4, .45), (1500, 3))):
    img[_y-6:_y+7, _x-6:_x+7] += np.exp(-(_xx**2 + _yy**2) / 4.0)[..., None] * _c
img = np.clip(img, 0, 1).astype(np.float32)
img8 = (img""")''')
if "RCAstroDialog" in sys.argv:                          # a stand-in for the program, which is not free
    import stat
    import tempfile
    fake = Path(tempfile.mkdtemp()) / ("rc-astro.bat" if os.name == "nt" else "rc-astro")
    say = "@echo rc-astro version 2.6.6 --device --lp" if os.name == "nt" else (
        "#!/bin/sh\necho 'rc-astro version 2.6.6 --device --lp'")
    fake.write_text(say + "\n", encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    source = source.replace('opened = source.split("bar = next(")[0]', '''opened = source.split("bar = next(")[0].replace(
    "mod = importlib", "QSettings().setValue('rcastro/exe_path', %r)\\nmod = importlib")''' % fake.as_posix())
exec(compile(source, str(here / "window_size_probe.py"), "exec"))
from PyQt6 import sip  # noqa: E402
from PyQt6.QtWidgets import QAbstractButton, QComboBox, QLabel, QSlider  # noqa: E402,F401


def click(b):
    QTest.mouseClick(b, Qt.MouseButton.LeftButton)
    QTest.qWait(50)


def wait(test, ms=20000):
    for _ in range(ms // 50):
        if test():
            return True
        QTest.qWait(50)
    return False


def closed():
    return sip.isdeleted(win) or not win.isVisible()


def shown(w):
    return w.isVisible()


def x_of(w):
    return w.mapTo(w.window(), QPoint(0, 0)).x()


def y_of(w):
    return w.mapTo(w.window(), QPoint(0, 0)).y()


checks = {}


def curves():
    d = tool
    before = np.array(doc.image)
    checks["apply is right under the graph"] = 0 <= y_of(d.btn_apply) - (y_of(d.editor) + d.editor.height()) < 20
    checks["apply is beside the image"] = x_of(d.btn_apply) + d.btn_apply.width() <= x_of(d.scroll)
    by = {b.property("mode"): b for b in d.mode_group.buttons()}
    checks["nine channels"] = len(by) == 9
    click(by["R"])
    checks["red is edited"] = d._current_mode_key == "R"
    d._editor_set_from_norm([(0, 0), (.4, .7), (1, 1)])
    d._quick_preview()
    click(by["K (Brightness)"])
    checks["red is kept"] = len(d._curves_store["R"]) == 3
    checks["the mode has its old name"] = d._current_mode() == "K (Brightness)"
    click(d.btn_apply)
    checks["applied to red only"] = wait(lambda: not np.allclose(doc.image[..., 0], before[..., 0])) and \
        np.allclose(doc.image[..., 1:], before[..., 1:], atol=1e-3)
    checks["window stays open"] = win.isVisible()
    checks["undo is on"] = d.btn_undo.isEnabled()
    click(d.btn_undo)
    checks["undone"] = wait(lambda: np.allclose(doc.image, before))
    click(d.btn_popout)
    checks["popped out with its buttons"] = d.btn_apply.window() is d._popout_win
    click(d.btn_popout)
    checks["back in"] = d.btn_apply.window() is win


def clahe():
    before = np.array(doc.image)
    checks["apply is beside the image"] = x_of(tool.btn_apply) + tool.btn_apply.width() <= x_of(tool.view)
    click(tool.btn_apply)
    checks["applied"] = wait(lambda: not np.allclose(doc.image, before))
    checks["window stays open"] = win.isVisible()


def hdr():
    d = tool
    checks["settings are left of the image"] = x_of(d.grp) + d.grp.width() <= x_of(d.view)
    checks["the mask is in the window"] = shown(d.mask_win) and d.mask_win.window() is win
    checks["the preview came by itself"] = wait(lambda: d._pm_preview is not None and d._running is None)
    before = np.array(doc.image)
    d.s_comp.setValue(300)
    click(d.btn_apply)                                   # at once: it waits for the new settings
    checks["applied and closed"] = wait(lambda: not np.allclose(doc.image, before)) and wait(lambda: closed())
    from setiastro.saspro.wavescale_hdr_preset import run_wavescale_hdr_via_preset as headless
    other = ImageDocument(before)
    QDialog.exec = lambda self: real_exec(self)
    headless(main, {"n_scales": 5, "compression_factor": 3.0, "mask_gamma": 5.0, "amount": 1.0}, other)
    checks["same as the preset without a window"] = wait(lambda: np.allclose(other.image, doc.image, atol=1e-4))


def pedestal():
    d = tool
    checks["the percentile is hidden"] = not shown(d.spin_pct)
    checks["the preview came by itself"] = wait(lambda: d._preview is not None)
    d.cmb_mode.setCurrentIndex(d.cmb_mode.findData("percentile"))
    checks["the percentile is shown"] = shown(d.spin_pct)
    checks["the preview follows"] = wait(lambda: d._preview_params["mode"] == "percentile")
    checks["the value is hidden"] = not shown(d.spin_fixed)
    d.cmb_mode.setCurrentIndex(d.cmb_mode.findData("fixed"))
    checks["the value is shown instead"] = shown(d.spin_fixed) and not shown(d.spin_pct) \
        and not d.chk_per_channel.isEnabled()
    d.spin_fixed.setValue(655.35)
    before = np.array(doc.image)
    click(d.btn_apply)
    checks["applied and closed"] = np.allclose(doc.image, before - 0.01, atol=1e-5) and closed()


def recombine():
    d = tool
    light = ImageDocument(img.mean(axis=2) ** 0.8)
    main._subwindow_docs = lambda: [("Color", doc), ("L", light)]
    d._populate_sources()
    checks["the luminance image is offered"] = d.src_combo.currentText() == "L"
    checks["settings are left of the image"] = x_of(d.src_combo) < x_of(d.view)
    checks["the preview came by itself"] = wait(lambda: d.btn_apply.isEnabled())
    before = np.array(doc.image)
    click(d.btn_apply)
    checks["applied and closed"] = wait(closed) and not np.allclose(doc.image, before)


def palette():
    d = tool
    got = []
    d.adjusted_image.connect(got.append)
    checks["settings are left of the image"] = x_of(d._sii_slider) < x_of(d.preview_area)
    d._ha_slider.setValue(150)
    click(d._btn_accept)
    checks["applied and closed"] = wait(lambda: got and closed())


def abe():
    d = tool
    checks["not out of date at first"] = not shown(d.lbl_stale)
    d.sp_degree.setValue(2)
    click(d.btn_preview)
    checks["preview"] = wait(lambda: d._shown_state is not None and d._job_thr is None)
    QTest.qWait(700)
    checks["up to date"] = not shown(d.lbl_stale)
    d.sp_degree.setValue(3)
    checks["out of date"] = wait(lambda: shown(d.lbl_stale), 2000)
    d.sp_degree.setValue(2)
    checks["up to date again"] = wait(lambda: not shown(d.lbl_stale), 2000)
    before = np.array(doc.image)
    click(d.btn_apply)
    checks["applied and closed"] = wait(lambda: closed()) and not np.allclose(doc.image, before)


def background():
    d = tool
    checks["a box is there at once"] = wait(lambda: not d.current_rect_scene.isNull())
    checks["a shortcut finds its own"] = d.get_preset() == {"mode": "auto"}
    d.seed_from_preset({"mode": "rect", "rect_norm": [.1, .1, .2, .2]})
    checks["a preset box stays"] = d.get_preset()["mode"] == "rect"
    d.seed_from_preset({"mode": "auto"})
    checks["an auto preset is auto"] = d.get_preset() == {"mode": "auto"}
    before = np.array(doc.image)
    click(d.btn_apply)
    checks["applied and closed"] = closed() and not np.allclose(doc.image, before)


def white_balance():
    d = tool
    after = d.result._after
    checks["preview by itself, left of it the settings"] = (
        wait(lambda: not after.pixmap().isNull()) and x_of(d.thr_slider) < x_of(d.result))
    checks["stars marked"] = d._star_marks.isVisible() and d._star_marks.path().elementCount() > 0
    click(d.chk_show_stars)
    checks["marks can be hidden"] = not d._star_marks.isVisible()
    click(d.chk_show_stars)
    found = d._last_detection
    star = after.pixmap().toImage()
    d.chk_color_matrix.setChecked(True)
    checks["color matrix redraws, no new detection"] = (
        wait(lambda: after.pixmap().toImage() != star) and d._last_detection is found)
    d.type_combo.setCurrentIndex(d.type_combo.findData("Manual"))
    wait(lambda: not d._debounce.isActive() and not d.result.busy)
    d.r_spin.setValue(1.3)
    checks["slider follows the gain"] = d.r_spin.parent().findChildren(QSlider)[0].value() == 1300
    QTest.qWait(500)
    wait(lambda: not d.result.busy)
    d.result.autostretch.setChecked(False)
    wait(lambda: not d.result.busy)
    shown_red = after.pixmap().toImage().pixelColor(5, 5).red()
    before = np.array(doc.image)
    click(d.btn_apply)
    wait(closed)
    checks["applied and closed"] = closed() and not np.allclose(doc.image, before)
    checks["the preview was the result"] = abs(shown_red - 255 * float(doc.image[5, 5, 0])) <= 1.0


def lrgb():
    d = tool
    after = d.result._after
    made = []
    d._docman = SimpleNamespace(open_array=lambda a, metadata=None, title="": made.append((a, title)))
    checks["channels picked by name"] = [c.currentText() for c in (d.cmb_r, d.cmb_g, d.cmb_b, d.cmb_l)] == [
        "M31_R", "M31_G", "M31_B", "M31_L"]
    checks["preview by itself"] = wait(lambda: not after.pixmap().isNull()) and x_of(d.cmb_r) < x_of(d.result)
    checks["files are hidden"] = not shown(d.btn_load_r) and shown(d.cmb_r)
    d.load_files_radio.setChecked(True)
    d._refresh_mode()
    QTest.qWait(500)
    checks["files instead of images"] = shown(d.btn_load_r) and not shown(d.cmb_r)
    checks["says what is missing"] = shown(d.result.message) and after.pixmap().isNull()
    d.use_views_radio.setChecked(True)
    d._refresh_mode()
    wait(lambda: not after.pixmap().isNull() and not d.result.busy)
    d.result.autostretch.setChecked(False)
    wait(lambda: not d.result.busy)
    plain = after.pixmap().toImage()
    checks["advanced only with L"] = not shown(d.btn_adv)
    click(d.chk_use_l)
    d.spn_sat.setValue(0.8)
    checks["L changes the preview"] = shown(d.btn_adv) and wait(lambda: after.pixmap().toImage() != plain)
    wait(lambda: not d._preview_timer.isActive() and not d.result.busy)
    red = after.pixmap().toImage().pixelColor(700, 100).red()
    click(d.btn_combine)
    checks["combined and closed"] = wait(closed) and len(made) == 1 and made[0][1] == "LRGB_Combined"
    checks["the preview was the result"] = abs(red - 255 * float(made[0][0][100, 700, 0])) <= 1.0


def channel_lists(d):
    """Ha and OIII were picked by name; SII joins when it opens. Returns the SII document."""
    names = lambda: {c: b.currentText() for c, b in d.channels.lists.items()}  # noqa: E731
    checks["picked by name"] = wait(lambda: d.oiii is not None) and names()["Ha"] == "M42_Ha_7nm" and names()[
        "OIII"].startswith("M42_OIII") and names()["SII"] == "None"
    checks["SII picked when it opens"] = bool(d.documents.add("NGC_S2", img[..., 2])) and wait(
        lambda: d.sii is not None) and names()["SII"] == "NGC_S2"
    box = d.channels.lists["SII"]
    box.setCurrentIndex(0)
    box.activated.emit(0)
    checks["a channel can be emptied"] = d.sii is None
    d.documents.add("NGC_SII", img[..., 2])
    QTest.qWait(100)
    checks["and stays empty"] = d.sii is None
    old = d.ha
    d.documents.ha.image = img[..., 0] * 0.5
    d.channels.update_edited()
    checks["an edited image is read again"] = d.ha is not old and np.allclose(d.ha, img[..., 0] * 0.5)
    file = here.parent / "x.tif"
    d._load_from_file = lambda which: (img[..., 2], None, "32", True, str(file), "")
    box.setCurrentIndex(box.count() - 1)
    box.activated.emit(box.count() - 1)
    checks["from a file"] = d.sii is not None and box.currentText() == "x.tif"


def picker():
    d = tool
    checks["thumbnails by themselves"] = wait(lambda: len(d._thumb_base_pm) == len(d.PALETTES))
    checks["push is beside the settings"] = x_of(d.btn_push) + d.btn_push.width() <= x_of(d.scroll)
    channel_lists(d)
    wait(lambda: d._thumbs_thread is None and not d._inputs_timer.isActive())
    click(d._thumb_buttons["SHO"])
    checks["a palette in the preview"] = wait(lambda: d.final is not None)
    was = d.final
    box = d.channels.lists["SII"]
    box.setCurrentIndex(0)
    box.activated.emit(0)
    checks["it follows the channels"] = wait(lambda: d.final is not None and d.final is not was and not d._busy())
    click(d.btn_clear)
    checks["cleared"] = d.final is None and d.ha is None and not d._thumb_base_pm and d.channels.lists[
        "Ha"].currentIndex() == 0


def star_colors():
    d = tool
    checks["preview by itself"] = wait(lambda: d.final is not None)
    checks["push is beside the settings"] = x_of(d.btn_push) + d.btn_push.width() <= x_of(d.scroll)
    channel_lists(d)
    idle = lambda: d.final is not None and d._combine_thread is None and not d._preview_timer.isActive()  # noqa: E731
    wait(idle)
    was = d.final
    d.sld_sat.setValue(200)
    checks["it follows the settings"] = wait(lambda: idle() and d.final is not was)
    made = []
    main.docman = SimpleNamespace(open_array=lambda a, **kw: made.append(a))
    main._spawn_subwindow_for = lambda doc: None
    d._find_main_window = lambda: main
    click(d.btn_push)
    checks["pushed and still open"] = len(made) == 1 and made[0] is d.final and not closed()
    click(d.btn_clear)
    QTest.qWait(500)
    checks["cleared"] = d.final is None and d.ha is None


def cosmic():
    d = tool
    checks["the picture of the program is gone"] = win.height() < 500
    checks["advanced is folded"] = not shown(d.cmb_chunk) and not shown(d.cmb_gpu)
    low = win.height()
    click(d.sec_adv.header)
    wait(lambda: win.height() > low, 2000)
    checks["advanced opens and the window grows"] = shown(d.cmb_chunk) and shown(d.cmb_gpu) and win.height() > low
    click(d.sec_adv.header)
    checks["and goes back"] = wait(lambda: win.height() == low, 2000)
    d.cmb_gpu.setCurrentIndex(1)
    checks["the folded section says CPU"] = bool(d.sec_adv.summary())
    click(d.btn_reset) if hasattr(d, "btn_reset") else d._reset_to_factory()
    checks["reset clears it"] = d.cmb_gpu.currentIndex() == 0 and not d.sec_adv.summary()
    d.cmb_mode.setCurrentIndex(1)
    checks["denoise only"] = shown(d.grp_dn) and not shown(d.grp_sh)
    d.cmb_mode.setCurrentIndex(0)
    checks["sharpen only"] = shown(d.grp_sh) and not shown(d.grp_dn)
    ran = []

    def run(thread):                                     # stands for the AI: the image a little brighter
        ran.append(thread)
        d._on_engine_result(np.clip(np.asarray(doc.image) + .05, 0, 1).astype(np.float32), "Sharpen")
        d._engine_cleanup_and_maybe_close()
    mod._start_cc_thread = run
    before = np.array(doc.image)
    click(d.btn_run)
    checks["the image is changed"] = len(ran) == 1 and not np.allclose(before, doc.image)
    checks["it stays open and ready"] = not closed() and d.btn_run.isEnabled() and d._wait is None
    click(d.btn_run)
    checks["and runs again"] = len(ran) == 2 and not closed()
    win.close()
    checks["close closes"] = closed()


def rcastro():
    d = tool
    b, n = d.bxt_panel, d.nxt_panel
    checks["the program is found and folded"] = "2.6.6" in d.sec_program.summary() and not shown(d.btn_browse)
    checks["device under advanced"] = not shown(d.cmb_engine)
    checks["three tools, no license tab"] = d.tabs.count() == 3
    checks["no blur size with auto-detect"] = not shown(b.sld_nsr)
    click(b.chk_auto_nsr)
    checks["blur size without it"] = shown(b.sld_nsr)
    d.tabs.setCurrentIndex(2)
    checks["one denoise amount"] = shown(n.sld_dn) and not shown(n.sld_di) and not shown(n.sld_hf)
    click(n.rb_freq)
    checks["two bands"] = shown(n.sld_hf) and not shown(n.sld_dn) and not shown(n.sld_ihf)
    n.chk_split.click()                                  # the row is wider than its text
    QTest.qWait(50)
    checks["four bands"] = shown(n.sld_ihf) and not shown(n.sld_hf)
    low = win.height()
    d._point_at_browse()
    checks["the program opens where it is needed"] = wait(lambda: shown(d.btn_browse) and win.height() > low, 2000)
    d.sec_program.set_expanded(False)
    ran = []
    d._run_product = lambda exe, doc, product, args, *a: ran.append((product, args))
    click(d.btn_run)
    checks["run uses what is shown"] = ran and ran[0][0] == "nxt" and "--denoise-color-low-freq" in ran[0][1]
    checks["still open"] = not closed()
    d.cmb_engine.setCurrentText("cpu")
    checks["advanced says cpu"] = d.sec_advanced.summary() == "cpu"
    d._reset_to_factory()
    checks["reset"] = n.rb_simple.isChecked() and b.chk_auto_nsr.isChecked() and not d.sec_advanced.summary()


def plate():
    d = tool
    small = win.height()
    checks["small when folded"] = small < 400
    checks["no page for the active view"] = not shown(d.stack)
    checks["coordinates only for a manual seed"] = not shown(d.le_ra) and shown(d.btn_lookup)
    d.cb_seed_mode.setCurrentIndex(1)
    checks["coordinates with it"] = shown(d.le_ra) and shown(d.le_scale)
    click(d.sec_advanced.header)
    checks["advanced opens"] = shown(d.cb_radius_mode) and shown(d.chk_blind) and not shown(d.le_radius_val)
    d.cb_radius_mode.setCurrentIndex(1)
    checks["radius value"] = shown(d.le_radius_val)
    d.cb_solver_pref.setCurrentIndex(1)
    checks["Gaia has no ASTAP settings"] = not shown(d.cb_radius_mode) and not shown(d.cb_fov_mode) and shown(d.chk_blind)
    d.cb_solver_pref.setCurrentIndex(2)
    checks["ASTAP has no quad index"] = shown(d.cb_radius_mode) and not shown(d.chk_blind) and not shown(d.btn_gaia_db)
    d.cb_solver_pref.setCurrentIndex(3)
    checks["Astrometry.net has neither"] = not shown(d.sec_advanced)
    d.cb_solver_pref.setCurrentIndex(0)
    d.chk_force_blind.setChecked(True)
    checks["the folded section says blind"] = bool(d.sec_advanced.summary())
    d.mode_combo.setCurrentIndex(2)
    checks["batch has folders, no match map"] = shown(d.le_in) and shown(d.le_out) and not shown(d.chk_match_map)
    d.mode_combo.setCurrentIndex(1)
    checks["file has one"] = shown(d.le_path) and shown(d.chk_match_map)
    d.mode_combo.setCurrentIndex(0)
    click(d.btn_reset)
    d.sec_advanced.set_expanded(False)
    checks["reset, and small again"] = (not d.chk_force_blind.isChecked() and not shown(d.le_ra)
                                        and wait(lambda: win.height() == small, 2000))


def calibration():
    """SPCC and SSSC."""
    mod._confirm_linear = lambda *a: True                # the test image looks stretched; go on
    d = tool
    osc = d.osc_chooser
    rgb = (d.r_filter_combo, d.g_filter_combo, d.b_filter_combo)
    tall = win.height()
    checks["mono: filters, no OSC camera"] = all(map(shown, rgb)) and not shown(osc.cam_combo)
    checks["mono: the sensor"] = not hasattr(d, "sens_combo") or shown(d.sens_combo)
    osc.type_combo.setCurrentIndex(1)
    checks["OSC: the camera, no filters"] = shown(osc.cam_combo) and not any(map(shown, rgb))
    checks["OSC: no sensor"] = not hasattr(d, "sens_combo") or not shown(d.sens_combo)
    checks["OSC: its curves are used"] = all("OSC" in cb.currentText().upper() for cb in rgb)
    checks["and the window is smaller"] = wait(lambda: win.height() < tall, 2000)
    osc.type_combo.setCurrentIndex(0)
    checks["mono again, as before"] = all(map(shown, rgb)) and wait(lambda: win.height() == tall, 2000)
    checks["second cut filter with the first"] = not shown(d.lp_filter_combo2)
    d.lp_filter_combo.setCurrentIndex(1)
    checks["now it is there"] = shown(d.lp_filter_combo2)
    d.lp_filter_combo.setCurrentIndex(0)
    checks["star detection under advanced"] = not shown(d.auto_sigma_chk)
    click(d.sec_advanced.header)
    checks["no threshold with Auto"] = shown(d.auto_sigma_chk) and not shown(d.sep_thr_spin)
    d.auto_sigma_chk.setChecked(False)
    checks["threshold without it"] = shown(d.sep_thr_spin)
    click(d.factory_reset_btn)
    checks["reset hides it again"] = not shown(d.sep_thr_spin)
    d.sec_advanced.set_expanded(False)
    run = "run_spcc" if cls_name == "SFCCDialog" else "run_sssc"
    d._check_chain = d._ensure_plate_solution = lambda: True
    d.fetch_stars = lambda *a, **k: setattr(d, "star_list", [1])
    ran = []
    setattr(d, run, lambda *a, **k: ran.append(1) or True)
    for cb in rgb:
        cb.setCurrentIndex(1)
    click(d.run_btn)
    checks["calibrated, with the charts"] = bool(ran) and wait(lambda: shown(d.results_panel))
    QTest.qWait(300)
    checks["the button is beside the charts"] = (x_of(d.run_btn) + d.run_btn.width() <= x_of(d.canvas)
                                                 and y_of(d.run_btn) + d.run_btn.height() < y_of(d.close_btn))
    checks["still open"] = not closed() and shown(d.close_btn)
    d._cleanup = lambda: None


def heights():
    """Every visible part of the window with its size, to see what changed it."""
    return {f"{i} {type(w).__name__} {getattr(w, 'text', str)()[:30]!r}": (w.width(), w.height(), w.minimumSizeHint().height())
            for i, w in enumerate([win, *win.findChildren(QWidget)]) if w.isVisible() and w.window() is win}


def nbextract():
    d = tool
    small, parts = win.height(), heights()
    checks["star choice and Q are folded"] = not shown(d.nb_max_cal_spin) and not shown(d.nb_q1_spin)
    checks["both steps under the settings"] = y_of(d.run_btn) == y_of(d.nb_extract_btn) < y_of(d.count_label)
    click(d.sec_advanced.header)
    checks["advanced"] = shown(d.nb_max_cal_spin) and shown(d.nb_q1_spin) and not shown(d.sep_thr_spin)
    d.nb_q1_spin.setValue(.5)
    checks["the fold line shows Q"] = "0.50" in d.sec_advanced.summary()
    d.nb_max_cal_spin.setValue(100)
    d._reset_to_factory()
    checks["reset"] = d.nb_max_cal_spin.value() == 300 and d.nb_q1_spin.value() == 1.0
    d.sec_advanced.set_expanded(False)
    checks["small again"] = wait(lambda: win.height() <= small + 4, 2000)  # a subscript in the summary can be taller
    if not checks["small again"]:
        now = heights()
        print("changed:", [(k, parts.get(k), now.get(k)) for k in {**parts, **now} if parts.get(k) != now.get(k)],
              file=sys.stderr)
    d.nb_preset_combo.setCurrentIndex(d.nb_preset_combo.count() - 1)
    checks["line names for a custom filter"] = shown(d.nb_line1_name) and wait(lambda: win.height() > small, 2000)


#CHECKS
{"CurvesDialogPro": curves, "CLAHEDialogPro": clahe, "WaveScaleHDRDialogPro": hdr,
 "RemovePedestalDialog": pedestal, "PaletteAdjustDialog": palette, "ABEDialog": abe, "BackgroundNeutralizationDialog": background,
 "WhiteBalanceDialog": white_balance, "PerfectPalettePicker": picker, "NBtoRGBStars": star_colors,
 "RGBCombinationDialogPro": lrgb,
 "CosmicClarityDialogPro": cosmic,
 "RCAstroDialog": rcastro,
 "PlateSolverDialog": plate,
 "SFCCDialog": calibration, "SSSCDialog": calibration,
 "NBExtractDialog": nbextract,
 "RecombineLuminanceDialog": recombine,
 **globals().get("MORE", {})}[cls_name]()
if len(sys.argv) > 3:
    win.grab().save(sys.argv[3])
print(json.dumps({"checks": {k: bool(v) for k, v in checks.items()}}))
sys.stdout.flush()
os._exit(0)
