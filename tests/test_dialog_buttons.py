"""OK sits in the corner of every OK / Cancel dialog, coloured, and Enter still presses it."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE = Path(__file__).with_name("dialog_buttons_probe.py")
ACCEPT, LEAVE = {"AcceptRole", "YesRole", "ApplyRole"}, {"RejectRole", "NoRole"}


def run(*flags):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), QT_QPA_PLATFORM="offscreen", NUMBA_NUM_THREADS="1",
               PYTHONIOENCODING="utf-8")
    out = subprocess.run([sys.executable, str(PROBE), *flags], env=env, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=900)
    rows = [json.loads(l) for l in out.stdout.splitlines() if l.startswith('{"cls"')]
    assert rows, out.stderr[-2000:]
    return [r for r in rows if r["status"] == "ok"]


def test_dialogs():
    plain, arranged = run("--no-filter"), run()
    assert len(arranged) > 50 and [r["cls"] for r in plain] == [r["cls"] for r in arranged]
    problems = []
    for before, after in zip(plain, arranged):
        for old, box in zip(before["boxes"], after["boxes"]):
            roles = [b["role"] for b in box]
            if [b["text"] for b in old if b["default"]] != [b["text"] for b in box if b["default"]]:
                problems.append((after["cls"], "Enter presses another button"))
            if any(b["clipped"] for b in box):
                problems.append((after["cls"], "clipped label"))
            if not (ACCEPT & set(roles) and LEAVE & set(roles)):
                continue
            if roles[-1] not in ACCEPT or box[-1]["right_gap"] > 2:
                problems.append((after["cls"], "accept button is not in the corner", roles))
            if [b["accent"] for b in box].count(True) != 1 or not box[-1]["accent"]:
                problems.append((after["cls"], "accent"))
    assert not problems, problems
