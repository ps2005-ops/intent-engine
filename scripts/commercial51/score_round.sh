#!/usr/bin/env bash
# Score one commercial-51 round end to end (no analysis, no model calls), with the
# prospect-98 scorers (rubric imported unchanged from qualify100.grade).
#   scripts/commercial51/score_round.sh ROUND TREE [UI=1]
set -uo pipefail
R=$1; TREE=$2; UI=${3:-1}
HERE=$(cd "$(dirname "$0")/../.." && pwd); cd "$HERE"
export QUAL_REGISTRY=$HERE/docs/engineering/commercial51/IDENTITY_REGISTRY.json
D=docs/engineering/commercial51; P=reports/commercial51/$R; ST=reports/commercial51/${R}_store
PY=$HOME/ie-venv312/bin/python
SEARCH=$D/search_matrix_$R.json
[ -f $SEARCH ] || PYTHONPATH=$TREE/src $PY scripts/prospect98/search98.py --splits COMMERCIAL --out $SEARCH >/dev/null
if [ ! -d $P/rerender ]; then
  (cd "$TREE" && ZERO_ANTHROPIC=1 MARKET_SNAPSHOT_ROOT="$HERE/$ST/market_snapshots" PYTHONPATH="$TREE/src" \
    $PY "$HERE/scripts/prospect100/resume/rerender_current.py" --store "$HERE/$ST" --states "$HERE/$P/s*/state.json" --out "$HERE/$P/rerender") > $P/rerender.log 2>&1 || echo "rerender failed (see $P/rerender.log)"
fi
U=reports/commercial51/ui/ui_matrix_$R.json; mkdir -p reports/commercial51/ui
if [ "$UI" = 1 ] && [ ! -f $U ]; then
  $HOME/job-application-agent/.venv/bin/python scripts/prospect100/ui_matrix.py --captures $P/rerender --out $U \
    --widths 320,360,375,390,414,430,768,820,1024,1280,1440,1920 --screens $P/screens --workers 4 > $P/ui_matrix.log 2>&1
fi
UIARG=""; [ -f $U ] && UIARG="--ui $U"
PYTHONPATH=$TREE/src $PY scripts/prospect98/qualify98.py --pass $P --store $ST/ci.jsonl --search $SEARCH --split COMMERCIAL \
  --captures $P/rerender $UIARG --out $D/qualification_$R.json | head -40
ZERO_ANTHROPIC=1 PYTHONPATH=$TREE/src $PY scripts/prospect100/resume/diagnose_reports.py --store $ST --states "$P/s*/state.json" \
  --out $D/report_availability_$R.json >/dev/null 2>&1 || echo "diagnose_reports failed"
python3 scripts/prospect100/resume/history_expanded.py $P $D/history_expanded_$R.json >/dev/null
python3 scripts/prospect98/strengthened98.py --qual $D/qualification_$R.json --avail $D/report_availability_$R.json \
  --history $D/history_expanded_$R.json --index $P/rerender/index.json $UIARG --out $D/strengthened_$R.json
