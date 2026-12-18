#!/usr/bin/env bash
# U3 A11 run sequence (new). Frozen order and cut-off (DESIGN.md §4). Each line "<run-id> <table> <mode>" runs
# run.sh <run-id> unset 80G <table> <mode> 16 golden 3600, not pinned.
# Refuses unless the lock names U3; no run starts after CUTOFF (epoch, env); a STOP file in $R ends the sequence.
set -u
R=/mydata/jingsong-oom/a11-U3; H=$R/harness
CUTOFF=${CUTOFF:?set CUTOFF epoch}
for spec in "$@"; do
  set -- $spec; RID=$1; TAB=$2; MODE=$3
  grep -q '^jingsong-a11 U3' /mydata/s4/NODE-LOCK/owner || { echo "$(date +%FT%T) lock does not name U3: stop"; exit 1; }
  [ -e $R/STOP ] && { echo "$(date +%FT%T) STOP file: not starting $RID"; exit 0; }
  [ "$(date +%s)" -lt "$CUTOFF" ] || { echo "$(date +%FT%T) cut-off reached: not starting $RID"; continue; }
  echo "$(date +%FT%T) start $RID $TAB $MODE"
  bash $H/run.sh "$RID" unset 80G "$TAB" "$MODE" 16 golden 3600 -
  echo "$(date +%FT%T) end $RID rc=$? verdict=$(python3 -I -c "import json,sys;d=json.load(open(sys.argv[1]));print(d['endpoint'],d.get('t_oom'),d['gc'].get('max60'))" $R/runs/$RID/logs/verdict.json 2>&1)"
done
echo "$(date +%FT%T) sequence done"
