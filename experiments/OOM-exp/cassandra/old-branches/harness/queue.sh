#!/usr/bin/env bash
# Runs the frozen counted order (README design §5) for one version; stops on a STOP file (preflight/start failure).
#   VER=<ver> queue.sh
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd); ROOT=/mydata/jingsong-oom/old-branches; VER=${VER:?}; export VER
for spec in U2-1:u2 U2-2:u2 U2-3:u2 U2-CTL:u2ctl B9-1:b9; do
  [ -e $ROOT/STOP ] && { echo "STOP file present, halting before $spec"; exit 1; }
  n=${spec%%:*}; k=${spec##*:}
  echo "[$(date -u +%FT%TZ)] $VER $n start" >> $ROOT/runs/queue.log
  "$H/run.sh" "$n" "$k" >> $ROOT/runs/queue.log 2>&1
  echo "[$(date -u +%FT%TZ)] $VER $n end" >> $ROOT/runs/queue.log
  sleep 20
done
