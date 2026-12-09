"""Validate RC-Astro result handling without running the licensed engine."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from setiastro.saspro import rcastro
from setiastro.saspro.legacy import image_manager


@pytest.fixture
def result_job(tmp_path, monkeypatch):
    work = tmp_path / 'job'
    work.mkdir()
    paths = [str(work / name) for name in ('input.tif', 'output.tif', 'stars.tif')]
    Path(paths[1]).touch()
    state = SimpleNamespace(edits=[], saved={}, errors=[], pushed=[], done=False, accepted=False)
    state.original = np.full((2, 3, 3), .8, dtype=np.float32)
    state.output = np.full((2, 3, 3), .2, dtype=np.float32)

    def load(path):
        return (state.original if path == paths[0] else state.output).copy(), None, None, None

    def save(image, path, *args, **kwargs):
        state.saved[path] = image.copy()
        Path(path).touch()

    monkeypatch.setattr(image_manager, 'load_image', load)
    monkeypatch.setattr(image_manager, 'save_image', save)
    monkeypatch.setattr(rcastro.QMessageBox, 'critical', lambda *args: state.errors.append(args[-1]))
    monkeypatch.setattr(rcastro, '_push_new_doc', lambda *args, **kwargs: state.pushed.append(args[1]))
    doc = SimpleNamespace(apply_edit=lambda image, **kwargs: state.edits.append(image.copy()))
    dialog = SimpleNamespace(
        append=lambda text: None,
        mark_done=lambda: setattr(state, 'done', True),
        accept=lambda: setattr(state, 'accepted', True),
    )

    def finish(*, mono=False, unscreen=False, make_stars=True, mask=None, product='sxt'):
        rcastro._on_finished(None, doc, 0, dialog, *paths, product, mono,
                             str(work), SimpleNamespace(), make_stars, unscreen, mask=mask)

    return state, paths, work, finish


@pytest.mark.parametrize('mono', [False, True])
@pytest.mark.parametrize('unscreen', [False, True])
@pytest.mark.parametrize('make_stars', [False, True])
def test_mask_protects_starless_and_stars(result_job, mono, unscreen, make_stars):
    state, paths, work, finish = result_job
    mask = np.array([[0, .5, 1], [0, .5, 1]], dtype=np.float32)
    finish(mono=mono, unscreen=unscreen, make_stars=make_stars, mask=mask)
    assert state.accepted and not state.errors
    result = state.edits[0]
    assert result.shape == ((2, 3) if mono else (2, 3, 3))
    np.testing.assert_allclose(result[:, 0], .8)
    np.testing.assert_allclose(result[:, 1], .5)
    np.testing.assert_allclose(result[:, 2], .2)
    if make_stars:
        stars = state.saved[paths[2]]
        np.testing.assert_array_equal(stars[:, 0], 0)
        reconstructed = 1 - (1-result)*(1-stars) if unscreen else result+stars
        np.testing.assert_allclose(reconstructed, .8, atol=1e-6)
        assert state.pushed == [paths[2]]
    else:
        assert not state.saved and not state.pushed
    np.testing.assert_array_equal(mask, [[0, .5, 1], [0, .5, 1]])
    np.testing.assert_array_equal(state.original, np.full_like(state.original, .8))
    assert not work.exists()


@pytest.mark.parametrize('product', ['sxt', 'bxt', 'nxt'])
def test_without_mask_keeps_engine_output(result_job, product):
    state, paths, work, finish = result_job
    finish(product=product, make_stars=False)
    np.testing.assert_array_equal(state.edits[0], state.output)
    assert state.accepted and not state.errors and not work.exists()


@pytest.mark.parametrize('bad_source', [False, True])
def test_invalid_mask_geometry_never_commits_unprotected_result(result_job, bad_source):
    state, paths, work, finish = result_job
    mask = np.ones((1, 1) if not bad_source else (2, 3), dtype=np.float32)
    if bad_source:
        state.original = state.original[:1]
    finish(mask=mask)
    assert state.errors and state.done and not state.accepted
    assert not state.edits and not state.saved and not state.pushed
    assert not work.exists()


@pytest.mark.parametrize('mode', ['interactive', 'preset'])
@pytest.mark.parametrize('product', ['sxt', 'bxt', 'nxt'])
@pytest.mark.parametrize('channels', [0, 1, 3])
def test_entrypoint_captures_target_and_mask_before_worker(tmp_path, monkeypatch, mode, product, channels):
    import shutil
    import sys

    mask_data = np.array([[0, .5, 1], [0, .5, 1]], dtype=np.float32)
    expected_mask = mask_data.copy()
    image = np.full((2, 3, 3), .8, dtype=np.float32)
    image[0, 0] = [-.1, .2, 1.3]
    if channels != 3:
        image = image[..., 0].copy()
        image[0, 1] = 1.3
        if channels == 1:
            image = image[..., None]
    original_image = image.copy()
    doc = SimpleNamespace(image=image, active_mask_id='mask', masks={'mask': {'data': mask_data}})
    other = SimpleNamespace(image=np.zeros_like(image), active_mask_id=None, masks={})
    main = SimpleNamespace(_active_doc=doc)
    owner = SimpleNamespace(_main=main, _doc=doc, tr=lambda text: text,
                            cmb_engine=SimpleNamespace(currentText=lambda: 'cpu'),
                            _device_flag=lambda: '--engine',
                            chk_overwrite=SimpleNamespace(isChecked=lambda: True))
    records, inputs = [], []
    work = tmp_path / 'work'

    def mkdtemp(**kwargs):
        work.mkdir()
        return str(work)

    class Signal:
        def connect(self, callback):
            self.callback = callback

    class Worker:
        def __init__(self, *args, **kwargs):
            self.output_signal, self.finished_signal = Signal(), Signal()

        def cancel(self):
            pass

        def start(self):
            mask_data[:] = 1
            owner._doc = main._active_doc = other
            self.finished_signal.callback(0)

    class Dialog:
        def __init__(self, *args):
            pass

        def __getattr__(self, name):
            return lambda *args: None

    class Settings:
        def value(self, key, default=None, **kwargs):
            return {'rcastro/exe_path': sys.executable,
                    'rcastro/uses_device_flag': False}.get(key, default)

    def finish(*args, **kwargs):
        records.append((args[1], kwargs['mask'], args[8]))
        shutil.rmtree(args[9])

    monkeypatch.setattr(rcastro.tempfile, 'mkdtemp', mkdtemp)
    monkeypatch.setattr(rcastro, '_RCAstroWorker', Worker)
    monkeypatch.setattr(rcastro, '_ProgressDialog', Dialog)
    monkeypatch.setattr(rcastro, 'QSettings', Settings)
    monkeypatch.setattr(rcastro, '_on_finished', finish)
    monkeypatch.setattr(rcastro, '_host_args', lambda: [])
    monkeypatch.setattr(rcastro, '_release_ram_before_rcastro', lambda: None)
    monkeypatch.setattr(image_manager, 'save_image', lambda image, *a, **kw: inputs.append(image.copy()))
    if mode == 'interactive':
        rcastro.RCAstroDialog._run_product(owner, sys.executable, doc, product, ['--overlap', '.1'])
    else:
        rcastro.run_rcastro_via_preset(main, {'product': product, 'engine': 'cpu', 'args': ['--overlap', '.1']})
    assert len(records) == 1 and records[0][0] is doc
    if product == 'sxt':
        np.testing.assert_array_equal(records[0][1], expected_mask)
    else:
        assert records[0][1] is None
    assert records[0][2] == (channels != 3)
    expected_input = np.clip(original_image, 0, 1)
    if channels == 0:
        expected_input = expected_input[..., None]
    if channels != 3:
        expected_input = np.repeat(expected_input, 3, axis=2)
    np.testing.assert_array_equal(inputs[0], expected_input)
    np.testing.assert_array_equal(image, original_image)
    assert not work.exists()


@pytest.mark.parametrize('channels', [0, 3])
@pytest.mark.parametrize('unscreen', [False, True])
def test_real_tiff_results_preserve_mask_and_recombine(tmp_path, monkeypatch, channels, unscreen):
    work = tmp_path / 'real-tiff'
    work.mkdir()
    height, width = 4, 5
    rgb = np.linspace(.05, .95, height*width*3, dtype=np.float32).reshape(height, width, 3)
    if channels != 3:
        mono = rgb.mean(axis=2)
        rgb = np.repeat(mono[..., None], 3, axis=2)
    processed = rgb * .4
    mask = np.tile(np.array([0, .25, .5, .75, 1], dtype=np.float32), (height, 1))
    input_path, output_path, stars_path = [str(work / name) for name in ('input.tif', 'output.tif', 'stars.tif')]
    for pixels, path in [(rgb, input_path), (processed, output_path)]:
        image_manager.save_image(pixels, path, 'tif', '32-bit floating point', None, False,
                                 image_meta=None, file_meta=None)
    results, stars, errors = [], [], []
    doc = SimpleNamespace(apply_edit=lambda image, **kwargs: results.append(image.copy()))
    dlg = SimpleNamespace(append=lambda text: None, accept=lambda: None,
                          mark_done=lambda: None)
    monkeypatch.setattr(rcastro.QMessageBox, 'critical', lambda *args: errors.append(args[-1]))
    monkeypatch.setattr(rcastro, '_push_new_doc',
                        lambda main, path, **kwargs: stars.append(image_manager.load_image(path)[0]))
    rcastro._on_finished(None, doc, 0, dlg, input_path, output_path, stars_path,
                         'sxt', channels != 3, str(work), SimpleNamespace(), True, unscreen, mask=mask)
    assert not errors and len(results) == len(stars) == 1
    expected = rgb*(1-mask[..., None]) + processed*mask[..., None]
    original = rgb if channels == 3 else rgb[..., 0]
    if channels != 3:
        expected = expected.mean(axis=2)
    np.testing.assert_allclose(results[0], expected, atol=1e-6)
    np.testing.assert_array_equal(stars[0][:, 0], np.zeros_like(stars[0][:, 0]))
    combined = 1-(1-results[0])*(1-stars[0]) if unscreen else results[0]+stars[0]
    np.testing.assert_allclose(combined, original, atol=1e-6)
    assert not work.exists()
