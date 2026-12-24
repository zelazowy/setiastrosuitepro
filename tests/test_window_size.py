"""Tools with a preview open large enough to see it, and at the size the user left them."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from tools import TOOLS

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "setiastro" / "saspro"
PROBE = Path(__file__).with_name("window_size_probe.py")
NO_PREVIEW = {"RGBAlignDialog"}                            # shares its module with the manual window, which has one
LARGE = [(m, c) for m, c in TOOLS if c not in NO_PREVIEW and "open_large(self)" in (SRC / (m + ".py")).read_text(encoding="utf-8")]


def test_openers_leave_the_size_to_the_tool():
    text = (SRC / "gui" / "main_window.py").read_text(encoding="utf-8")
    for _, cls in LARGE:
        for call in re.finditer(r"(\w+) = %s\(" % cls, text):
            opener = text[call.start():].split("\n    def ")[0].split(".show()")[0]
            assert call[1] + ".resize(" not in opener, cls


@pytest.mark.parametrize("module,cls", LARGE, ids=[c for _, c in LARGE])
def test_size(module, cls):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), NUMBA_NUM_THREADS="1", PYTHONIOENCODING="utf-8",
               QT_SCALE_FACTOR="1")
    run = subprocess.run([sys.executable, str(PROBE), "setiastro.saspro." + module, cls], env=env,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    line = next((l for l in run.stdout.splitlines() if l.startswith('{"module"')), None)
    assert line, run.stderr[-2000:]
    got = json.loads(line)
    width, height = got["size"]
    assert width <= 1728 and height <= 1080, "it fits the screen"
    assert got["previews"], "it has a preview"
    assert sum(w for w, _ in got["previews"]) >= 0.45 * width, "the preview is not squeezed by the controls"
    assert min(h for _, h in got["previews"]) >= 400
    if "left" in got:
        assert got["reopened"] == got["left"], "the size the user chose is kept"
