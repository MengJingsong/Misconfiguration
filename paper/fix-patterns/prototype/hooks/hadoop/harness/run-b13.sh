#!/bin/bash
# A18 H-B13 run (one NodeManager, one mode). The case's T1 shape (§2.5, amendment A1): one NEVER_RETRY distributed-
# shell container of user mallory makes N empty 255-char stderr-matching files in its own log dir and exits 1; the NM
# lists them for the exit diagnostic. Probes (DESIGN 5.0): NM /ws/v1/node/info every 1 s, and a victim
# distributed-shell AM (user victim) started before the attack whose container is relaunched every 30 s (A23).
# Env: RUN MODE [BUDGET] [HEAP=2g] [N=800000] [VICTIM=1] [AMPCT=0.5 (lib.sh default, every mode)] [WAIT=900] [AFTER=120] [DUMP=1]
set -u
RUN=${RUN:?}; MODE=${MODE:?}; N=${N:-800000}; VICTIM=${VICTIM:-1}; WAIT=${WAIT:-900}; AFTER=${AFTER:-120}
# AMPCT: 0.5 in every mode (lib.sh default; declared deviation from the shipped 0.1)
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
log "RUN=$RUN case=H-B13 MODE=$MODE BUDGET=${BUDGET:-} HEAP=$HEAP N=$N VICTIM=$VICTIM AMPCT=$AMPCT WAIT=$WAIT"
cluster_start
instruments_start
log "baseline 30 s"; sleep 30
alive && histo base
[ "$VICTIM" = 1 ] && b13_victim_start
b13_attack_submit $N
b13_wait_handled $WAIT
log "after handling: ledger: $(ledger_row)"
log "observe $AFTER s"; sleep $AFTER
if alive; then
  log "attacker app $B13APP state=$(app_state $B13APP); $(grep -o 'Failed to get tail[^,]*' $R/logs/nm.log | head -1)"
  yarn application -kill $B13APP > /dev/null 2>&1
  [ "$VICTIM" = 1 ] && b13_victim_stop
  sleep 10; alive && recount; alive && histo end   # quiescent-point recount (owner 2026-12-17, analysis Q32); no H-B13 recount hook: recount = 0 by rule
fi
kill ${B13SUB:-} 2>/dev/null
cluster_stop
