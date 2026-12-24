#!/bin/zsh
# Screenshot tools: review/shots.sh <source root> <output dir> [class ...]
set -u
here=${0:A:h}; root=$1; out=$2; shift 2; mkdir -p "$out"
python3 -I -c 'import sys;sys.path.insert(0,sys.argv[1]);from tools import TOOLS;[print(*t) for t in TOOLS]' "$here/../tests" | while read m c; do
  [[ $# -gt 0 && " $* " != *" $c "* ]] && continue
  PYTHONPATH=$root/src NUMBA_NUM_THREADS=1 perl -e 'alarm 120; exec @ARGV' $PY "$here/../tests/action_bar_probe.py" setiastro.saspro.$m $c "$out/$c.png" 2>/dev/null </dev/null | grep '^{"module' || echo "{\"cls\": \"$c\", \"status\": \"crash\"}"
done
