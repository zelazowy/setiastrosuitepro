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
