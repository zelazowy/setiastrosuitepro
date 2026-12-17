"""The preview zoom bar sits directly under the image in every tool.

Each tool opens in its own offscreen process (tests/zoom_bar_probe.py), so
one tool's worker threads or global state cannot affect another. The list
of tools comes from the source: every class that creates a PreviewZoomBar.
"""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "setiastro" / "saspro"
PROBE = Path(__file__).with_name("zoom_bar_probe.py")
GAP = 10   # at most the layout spacing between the preview and the bar

# The preview is not on screen until the user loads or computes something.
HIDDEN_AT_START = {
    "ContinuumSubtractTab": "detail view opens from a result",
    "ImageCompareWindow": "comparison appears once two images are chosen",
    "PreviewPane": "Image Peeker shows the preview after a measurement",
    "NBtoRGBStars": "preview appears after channels are loaded",
}


def zoom_bar_classes():
    found = set()
    for path in sorted(SRC.rglob("*.py")):
        if "translations" in path.parts or path.name == "preview_zoom.py":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "PreviewZoomBar" not in text:
            continue
        module = ".".join(path.relative_to(SRC.parents[1]).with_suffix("").parts)
        tree = ast.parse(text)
        owner = {}
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            for node in ast.walk(cls):
                owner[id(node)] = cls.name  # innermost class wins (walk order)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            base = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
            if name == "PreviewZoomBar" or (base == "PreviewZoomBar" and name in ("insert", "under")):
                found.add((module, owner.get(id(node), "?")))
    return sorted(found)


CLASSES = zoom_bar_classes()


def probe(module, cls):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), QT_QPA_PLATFORM="offscreen",
               NUMBA_NUM_THREADS="1")
    run = subprocess.run([sys.executable, str(PROBE), module, cls], env=env, cwd=ROOT,
                         capture_output=True, text=True, timeout=180)
    lines = [l for l in run.stdout.splitlines() if l.startswith("{")]
    assert lines, f"{cls}: probe crashed\n{run.stderr[-2000:]}"
    return json.loads(lines[-1])


def test_every_tool_is_found():
    assert len(CLASSES) >= 60
    assert ("setiastro.saspro.wavescale_hdr", "WaveScaleHDRDialogPro") in CLASSES


@pytest.mark.parametrize("module,cls", CLASSES, ids=[c for _, c in CLASSES])
def test_zoom_bar_under_preview(module, cls):
    result = probe(module, cls)
    assert result["status"] == "ok", "\n".join(result.get("errors", []))
    bars = result["bars"]
    if cls in HIDDEN_AT_START:
        assert all(b["placement"] == "hidden" for b in bars), bars
        return
    assert bars, f"{cls}: no zoom bar in the window"
    for bar in bars:
        assert bar["placement"] == "below", bar
        assert 0 <= bar["gap"] <= GAP, bar
        assert bar["dx_left"] == 0, bar
