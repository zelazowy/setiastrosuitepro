"""The redesigned tools work with the mouse as laid out (task: tool redesign)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = [
    ("curve_editor_pro", "CurvesDialogPro"),
    ("clahe", "CLAHEDialogPro"),
    ("wavescale_hdr", "WaveScaleHDRDialogPro"),
    ("pedestal", "RemovePedestalDialog"),
    ("perfect_palette_picker", "PaletteAdjustDialog"),
    ("abe", "ABEDialog"),
    ("backgroundneutral", "BackgroundNeutralizationDialog"),
    ("whitebalance", "WhiteBalanceDialog"),
    ("rgb_combination", "RGBCombinationDialogPro"),
    ("nbtorgb_stars", "NBtoRGBStars"),
    ("perfect_palette_picker", "PerfectPalettePicker"),
    ("cosmicclarity", "CosmicClarityDialogPro"),
    ("rcastro", "RCAstroDialog"),
    ("plate_solver", "PlateSolverDialog"),
    ("sfcc", "SFCCDialog"),
    ("sssc", "SSSCDialog"),
    ("nbextract", "NBExtractDialog"),
    ("luminancerecombine_dialog", "RecombineLuminanceDialog"),
]


@pytest.mark.parametrize("module,cls", TOOLS, ids=[c for _, c in TOOLS])
def test_redesign(module, cls):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), QT_QPA_PLATFORM="offscreen", NUMBA_NUM_THREADS="1",
               PYTHONIOENCODING="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "tests" / "redesign_probe.py"), "setiastro.saspro." + module, cls],
                         env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    line = next((l for l in run.stdout.splitlines() if l.startswith('{"checks"')), None)
    assert line, run.stderr[-3000:]
    failed = [name for name, ok in json.loads(line)["checks"].items() if not ok]
    assert not failed, run.stderr[-1500:]


def test_color_kernels_may_run_side_by_side():
    """Mask and preview jobs convert colors at the same time; Numba's workqueue layer ends the process when two
    threads enter parallel kernels together, so they must take the application's lock."""
    code = """
import threading, numpy as np
from setiastro.saspro.widgets.wavelet_utils import lab_to_rgb, rgb_to_lab
a = np.random.rand(600, 900, 3).astype("f4")
lab_to_rgb(rgb_to_lab(a))
def work():
    for _ in range(40):
        lab_to_rgb(rgb_to_lab(a))
threads = [threading.Thread(target=work) for _ in range(3)]
for t in threads: t.start()
for t in threads: t.join()
print("ok")
"""
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), NUMBA_THREADING_LAYER="workqueue")
    env.pop("NUMBA_NUM_THREADS", None)
    run = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=300)
    assert run.stdout.strip().endswith("ok"), run.stderr[-1500:]
