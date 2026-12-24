"""Close asks about changes that were not applied, in the tools that stay open after Apply."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from tools import TOOLS

import setiastro.saspro

SRC = Path(setiastro.saspro.__file__).parent
PROBE = Path(__file__).with_name("action_bar_probe.py")


def guarded():
    return [(m, c) for m, c in TOOLS
            if any(k in SRC.joinpath(*m.split(".")).with_suffix(".py").read_text(encoding="utf-8")
                   for k in ("settings=self.", "settings=lambda"))]


# They need more open images, a plate solution or the network before Apply does anything.
NO_APPLY = {"PerfectPalettePicker", "FrequencySeperationTab", "NBtoRGBStars", "NarrowbandNormalization",
            "NarrowbandIntegrationDialog", "SurveyGradientDialog", "StarSpikesDialogPro",
            "ImageCombineDialog"}


def test_the_stay_open_tools_are_guarded():
    assert len(guarded()) == 21          # PaletteAdjustDialog shares a file with the picker


@pytest.mark.parametrize("module,cls", guarded(), ids=[c for _, c in guarded()])
def test_close(module, cls):
    if cls == "PaletteAdjustDialog":
        pytest.skip("Apply closes it: Cancel, no question")
    env = dict(os.environ, PYTHONPATH=str(SRC.parents[1]), QT_QPA_PLATFORM="offscreen", NUMBA_NUM_THREADS="1",
               PYTHONIOENCODING="utf-8", SAS_CLOSE_TEST="1")
    out = subprocess.run([sys.executable, str(PROBE), "setiastro.saspro." + module, cls], env=env,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    rows = [json.loads(l) for l in out.stdout.splitlines() if l.startswith('{"module"')]
    assert rows, out.stderr[-2000:]
    got = rows[-1]["close"]
    assert got["label"] == "Close" and got["changed"]
    bad = [k for k, v in got.items() if not v and not (k == "applied" and cls in NO_APPLY)]
    assert not bad, got
