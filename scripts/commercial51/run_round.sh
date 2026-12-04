#!/usr/bin/env bash
# Durable round runner (commercial51): one server from an IMMUTABLE tree + N journey shards.
#   scripts/commercial51/run_round.sh ROUND PORT TREE [SHARDS] [extra c51_pass args...]
set -uo pipefail
ROUND=$1; PORT=$2; TREE=$3; N=${4:-2}; shift 4 || shift $#
HERE=$(cd "$(dirname "$0")/../.." && pwd)
LOG="$HERE/reports/commercial51/$ROUND"; mkdir -p "$LOG"
export PY=${PY:-$HOME/ie-venv312/bin/python}
if ! curl -s -m 3 "http://127.0.0.1:$PORT/version" >/dev/null; then
  nohup caffeinate -i "$HERE/scripts/commercial51/serve.sh" "$ROUND" "$PORT" "$TREE" > "$LOG/server.log" 2>&1 &
  echo $! > "$LOG/server.pid"
  for i in $(seq 1 120); do curl -s -m 3 "http://127.0.0.1:$PORT/version" >/dev/null && break; sleep 1; done
fi
curl -s -m 3 "http://127.0.0.1:$PORT/version" || { echo "server did not start"; tail -20 "$LOG/server.log"; exit 1; }
echo
for s in $(seq 1 "$N"); do
  JOURNEY_BASE="http://127.0.0.1:$PORT" PYTHONPATH="$TREE/src" nohup caffeinate -i "$PY" "$HERE/scripts/commercial51/c51_pass.py" \
    --out "$LOG/s$s" --shard "$s/$N" "$@" > "$LOG/shard$s.log" 2>&1 &
  echo $! > "$LOG/shard$s.pid"
done
echo "round $ROUND: server :$PORT tree $TREE shards $N"
