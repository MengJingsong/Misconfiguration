#!/bin/bash
# A18 H-B8 run (one NodeManager, one mode). Sequence of the case's run.sh (§2.5) with the open-loop attacker:
# format -> NN, DN, RM, NM (HEAP, MODE) -> sampler + NM probe -> attacker job (1 map, 1 held reduce) -> 30 s baseline
# -> open-loop fetches (KEYS variant keys of LEN chars at RATE keys/s) -> HOLD s (if NM up) -> recount -> stop file
# (application ends) -> POSTHOLD s -> recount -> victim jobs -> stop everything.
# Env: RUN MODE [BUDGET] [HEAP=2g] [KEYS=400000] [RATE=8000] [THREADS=32] [LEN=4000] [HOLD=600] [POSTHOLD=300]
#      [VICTIMJOBS=1] [DUMP=1] [DIAG_HPROF=0] [AFTEROOM=-1]
set -u
RUN=${RUN:?}; MODE=${MODE:?}
KEYS=${KEYS:-400000}; RATE=${RATE:-8000}; HOLD=${HOLD:-600}; POSTHOLD=${POSTHOLD:-300}; VICTIMJOBS=${VICTIMJOBS:-1}
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
log "RUN=$RUN case=H-B8 MODE=$MODE BUDGET=${BUDGET:-} HEAP=$HEAP KEYS=$KEYS RATE=$RATE THREADS=${THREADS:-32} LEN=${LEN:-4000} HOLD=$HOLD POSTHOLD=$POSTHOLD"
cluster_start
instruments_start
b8_submit
log "baseline 30 s"; sleep 30
( sleep 15; jstack $PID > $R/jstack-attack.txt 2>&1 ) &
T0=$(now)
b8_fetch $KEYS $RATE --after-oom ${AFTEROOM:--1}
log "attack end after $(( $(now) - T0 )) ms; NM alive=$(alive && echo yes || echo no); ledger: $(ledger_row)"
if alive; then
  log "hold $HOLD s"; sleep $HOLD
  alive && { recount; histo end-hold; log "ledger: $(ledger_row)"; }
fi
b8_stop_job
if alive; then
  log "post-hold $POSTHOLD s"; sleep $POSTHOLD
  alive && { recount; histo post-hold; }
  [ "$VICTIMJOBS" = 1 ] && b8_victim_jobs
else
  [ -n "${B8APP:-}" ] && yarn application -kill $B8APP > /dev/null 2>&1
  log "NM not alive; 30 s"; sleep 30
fi
cluster_stop
