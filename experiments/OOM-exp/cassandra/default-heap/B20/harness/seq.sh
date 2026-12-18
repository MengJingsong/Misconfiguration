#!/usr/bin/env bash
# A11 B20 frozen run sequence (DESIGN §4): D-T-1 (shipped dump), D-C-1, D-T-2 (nodump), D-T-3 (nodump); cap 7,440 s each.
# D-T runs only if the offline K gate passed (runs/prep-/prep.log 'GATE PASS'). Stops if $ROOT/STOP exists.
ROOT=/mydata/jingsong-oom/a11-B20; H=$ROOT/harness; CAP=7440
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*"; }
grep -q "GATE PASS" "$ROOT/runs/prep-/prep.log" || { log "K gate not passed: no D-T run"; GATE=0; }
for spec in "D-T-1 T" "D-C-1 C" "D-T-2 T nodump" "D-T-3 T nodump"; do
  [ -f "$ROOT/STOP" ] && { log "STOP file; skipping $spec"; continue; }
  set -- $spec
  [ "$2" = T ] && [ "${GATE:-1}" = 0 ] && { log "skip $1 (gate)"; continue; }
  log "seq: $spec"
  bash "$H/run-arm.sh" "$1" "$2" "" "$CAP" ${3:-} > "$ROOT/runs/$1.out" 2>&1
  log "seq: $1 -> $(grep -m1 '^outcome=' "$ROOT/runs/$1/result.txt" 2>/dev/null) $(cat "$ROOT/runs/$1/verdict.json" 2>/dev/null)"
done
python3 "$H/verdict.py" category "$ROOT/runs/D-T-1" "$ROOT/runs/D-T-2" "$ROOT/runs/D-T-3" "$ROOT/runs/D-C-1" > "$ROOT/runs/category.json" 2>&1
log "category: $(grep -m1 '"category"' "$ROOT/runs/category.json")"
log "seq done"
