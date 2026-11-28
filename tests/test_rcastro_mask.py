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
