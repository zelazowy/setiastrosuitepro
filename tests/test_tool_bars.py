"""Every image tool has its action buttons in one bar along the bottom of the window.

Each tool opens in its own offscreen process (tests/action_bar_probe.py), so one tool's worker threads or
global state cannot affect another.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from tools import TOOLS

ROOT = Path(__file__).resolve().parents[1]
PROBE = Path(__file__).with_name("action_bar_probe.py")
LEAVE = {"Cancel", "Close"}
# Beside the main action and Preview, a bar holds only these: controls of the window or the edit, and other ways to
# apply or save the result. A tool's own buttons (masks, inputs, view options) belong next to what they act on.
CONTROLS = LEAVE | {"", "⠿", "Reset", "Undo", "Redo", "Undo Apply", "Stop"}
RESULT = {"Apply as New", "Apply as New Document", "Apply to View Bundle…", "Batch Crop (all open)", "Batch…",
          "Combine → New", "Create New View", "New View", "Push as New View", "Save FITS…", "💾 Save Image",
          "Send to New Document"}


# These stay open for one change after another: their buttons are beside the settings.
BESIDE = {(m, c) for m, c in TOOLS if c != "PaletteAdjustDialog" and "beside=" in
          (ROOT / "src" / "setiastro" / "saspro" / (m.replace(".", "/") + ".py")).read_text(encoding="utf-8")}


def test_every_docked_tool_is_listed():
    src = ROOT / "src" / "setiastro" / "saspro"
    docked = {p.stem for p in src.glob("*.py") if "ActionBar.dock(" in p.read_text(encoding="utf-8")}
    assert docked == {m for m, _ in TOOLS}


@pytest.mark.parametrize("module,cls", TOOLS, ids=[c for _, c in TOOLS])
def test_bar(module, cls):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), QT_QPA_PLATFORM="offscreen", NUMBA_NUM_THREADS="1",
               PYTHONIOENCODING="utf-8")
    run = subprocess.run([sys.executable, str(PROBE), "setiastro.saspro." + module, cls], env=env,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    line = next((l for l in run.stdout.splitlines() if l.startswith('{"module"')), None)
    assert line, run.stderr[-2000:]
    got = json.loads(line)
    assert got["status"] == "ok", got.get("errors")
    assert got["covered"] == [], "nothing lies on a button and takes its clicks"
    bar, (width, height) = got["bar"], got["size"]
    x, y, w, h = bar["rect"]
    assert bar["visible"]
    assert height - (y + h) <= 16 and x <= 16 and width - (x + w) <= 16, "the bar spans the bottom"
    labels = [t for _, t, _ in bar["items"]]
    assert ((module, cls) in BESIDE) == bool(bar["beside"])
    if bar["beside"]:
        assert labels[-1] in LEAVE and set(labels) <= LEAVE | {"", "⠿", "?"}, "the bar keeps the grip, the help and Close"
        labels = [t for _, t, _ in bar["beside"]]
        assert labels[-1] == bar["primary"], "the main action is last"
        assert not bar["clipped"], "every label fits its button"
        for row in (bar["items"], bar["beside"]):
            assert all(a[2][0] + a[2][2] <= b[2][0] for a, b in zip(row, row[1:])), "buttons do not overlap"
        px, py, pw, ph = bar["primary_rect"]
        assert py + ph <= y, "the main action is above the bar"
        assert got["auto_default"] == [], "Enter presses nothing"
        return
    assert labels[-1] == bar["primary"], "the main action is last"
    steps = labels[labels.index((LEAVE & set(labels)).pop()) + 1:]     # Preview and the like
    extra = set(labels) - CONTROLS - RESULT - {bar["primary"], *steps}
    assert not extra, "only controls are in the bar"
    px, py, pw, ph = bar["primary_rect"]
    assert width - (px + pw) <= 18 and height - (py + ph) <= 18, "the main action is in the corner"
    assert LEAVE & set(labels), "the window can be left from the bar"
    if "Reset" in labels:
        assert labels.index("Reset") < min(labels.index(t) for t in LEAVE & set(labels))
    right = [r for _, _, r in bar["items"]]
    assert all(a[0] + a[2] <= b[0] for a, b in zip(right, right[1:])), "buttons do not overlap"
    assert not bar["clipped"], "every label fits its button"
    assert got["auto_default"] == [], "Enter presses nothing"
    assert not got.get("live_in_run"), "the bar is locked during a run"
