#!/usr/bin/env bash
# A11 C2 queue (frozen with DESIGN.md): DT-1, DC-1, DT-2, DT-3 in that order, one clean lifetime each (arm.sh), then
# c2peaks.py per run and verdict.py. A run that fails to start (arm.sh exit != 0 before LOAD START) is rerun once.
ROOT=/mydata/jingsong-oom/a11-C2; H=$ROOT/h; Q=$ROOT/runs/queue.log
DT_STEPS="16:8,32:8,48:8,64:455"; DT_CAP=598      # DESIGN.md section 4
DC_STEPS="8:240";                 DC_CAP=280
log(){ echo "[$(date '+%FT%T%z')] $*" | tee -a "$Q"; }
one(){ local L=$1 S=$2 C=$3 a
  for a in 1 2; do
    log "START $L (attempt $a) steps=$S cap=$C"
    bash "$H/arm.sh" "$L" "$S" "$C" > "$ROOT/runs/$L.ctl.out" 2>&1; rc=$?
    log "END $L rc=$rc $(grep -h 'VICTIM DEAD\|SUMMARY' "$ROOT/runs/$L.ctl.out" | head -2 | tr '\n' ' ')"
    grep -q "LOAD START" "$ROOT/runs/$L.ctl.out" && break
    [ $a = 1 ] && { mv "$ROOT/runs/$L" "$ROOT/runs/$L-failedstart"; mv "$ROOT/runs/$L.ctl.out" "$ROOT/runs/$L-failedstart.ctl.out"; }
  done
  python3 -I "$H/c2peaks.py" "$ROOT/runs/$L" > /dev/null 2>&1
  pgrep -u "$USER" -f CassandraDaemon > /dev/null && log "WARN: CassandraDaemon still running after $L"
}
log "QUEUE A11 C2 begin"
one DT-1 "$DT_STEPS" $DT_CAP
one DC-1 "$DC_STEPS" $DC_CAP
one DT-2 "$DT_STEPS" $DT_CAP
one DT-3 "$DT_STEPS" $DT_CAP
python3 -I "$H/verdict.py" "$ROOT/runs" DT-1 DT-2 DT-3 DC-1 | tee -a "$Q"
log "QUEUE DONE"
