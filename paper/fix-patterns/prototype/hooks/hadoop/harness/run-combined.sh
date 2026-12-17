#!/bin/bash
# A18 Hadoop combined attack (DESIGN 5.3): both components against one NodeManager. Component 1 (persistent): H-B8 keys
# until the cache holds about s (K8 = s / 8,289 B per entry); hold; component 2: one H-B13 failing container with
# N13 = s / 2,100 B files (DESIGN: n = s / 2.1 KB). Probes: NM web every 1 s + the H-B13 victim AM (both cases' probes
# concurrently). s is calibrated at F2 on STOCK only (construction rule of 5.3); S_BYTES is a placeholder until then.
# Env: RUN MODE [BUDGET] S_BYTES [K8] [N13] [RATE=8000] [HOLD1=60] [HOLD=600] [POSTHOLD=300] [VICTIM=1] [VICTIMJOBS=1] [WAIT=900]
#      [COMPONENT=both|b8|b13|c1]  (b8 / b13 / c1 = a component alone, same sequence without the other component)
#      [SECOND=b13|c1]  component 2 (AMENDMENT-A1 2026-12-17: the Hadoop combined attack is H-B8 + H-C1; default b13
#      keeps the earlier runs reproducible). H-C1: C1N connections (default ceil(S_BYTES / C1LEN)), C1LEN frame bytes
#      (default 134217728 = ipc.maximum.data.length), C1PORT (8040, the NM localizer), opened after the H-B8 fill + HOLD1,
#      held to the end of HOLD, then closed (frames released) before the post-hold. C1CONTROL=1: the combined matched
#      control instead (C1N complete C1LEN frames, c1-frame.py, together with H-B8 CA: B8MODE=same K8=400000).
set -u
RUN=${RUN:?}; MODE=${MODE:?}; S_BYTES=${S_BYTES:?S_BYTES (s of DESIGN 5.3, from F2)}
K8=${K8:-$(( S_BYTES / 8289 ))}; N13=${N13:-$(( S_BYTES / 2100 ))}
RATE=${RATE:-8000}; HOLD1=${HOLD1:-60}; HOLD=${HOLD:-600}; POSTHOLD=${POSTHOLD:-300}; VICTIM=${VICTIM:-1}; WAIT=${WAIT:-900}
COMPONENT=${COMPONENT:-both}; SECOND=${SECOND:-b13}
case "$COMPONENT" in c1) SECOND=c1; COMPONENT=second;; b13) SECOND=b13; COMPONENT=second;; esac
C1LEN=${C1LEN:-134217728}; C1N=${C1N:-$(( (S_BYTES + C1LEN - 1) / C1LEN ))}
# AMPCT: 0.5 in every mode (lib.sh default; declared deviation from the shipped 0.1)
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
if [ "$SECOND" = c1 ]; then
  log "RUN=$RUN case=combined COMPONENT=$COMPONENT SECOND=c1 MODE=$MODE BUDGET=${BUDGET:-} HEAP=$HEAP S_BYTES=$S_BYTES K8=$K8 C1N=$C1N C1LEN=$C1LEN RATE=$RATE HOLD1=$HOLD1 HOLD=$HOLD"
else
  log "RUN=$RUN case=combined COMPONENT=$COMPONENT MODE=$MODE BUDGET=${BUDGET:-} HEAP=$HEAP S_BYTES=$S_BYTES K8=$K8 N13=$N13 RATE=$RATE HOLD1=$HOLD1 HOLD=$HOLD"
fi
cluster_start
instruments_start
[ "$VICTIM" = 1 ] && b13_victim_start
[ "$COMPONENT" != second ] && b8_submit
log "baseline 30 s"; sleep 30
T0=$(now)
if [ "$COMPONENT" != second ]; then
  b8_fetch $K8 $RATE
  log "component 1 (H-B8 fill) end; NM alive=$(alive && echo yes || echo no); ledger: $(ledger_row)"
  log "hold before component 2: $HOLD1 s"; sleep $HOLD1
fi
if [ "$COMPONENT" != b8 ] && alive; then
  if [ "$SECOND" = c1 ] && [ "${C1CONTROL:-0}" = 1 ]; then
    # combined matched control (H-C1 side): C1N complete frames of C1LEN bytes, one connection each, 30 s apart
    log "H-C1 control: $C1N complete frame(s) of $C1LEN bytes, port ${C1PORT:-8040}"
    python3 -I $HN/c1-frame.py --host $H --port ${C1PORT:-8040} --len $C1LEN --count $C1N --log $R/c1-control.log
    log "H-C1 control done: $(tail -1 $R/c1-control.log); ledger: $(ledger_row)"
  elif [ "$SECOND" = c1 ]; then
    REST=$(( HOLD - ($(now) - T0) / 1000 )); [ $REST -lt 60 ] && REST=60
    c1_attack_start $C1N $C1LEN $(( REST + 30 ))
    c1_attack_wait_sent 300
    log "component 2 (H-C1) connections open; ledger: $(ledger_row)"
  else
    b13_attack_submit $N13
    b13_wait_handled $WAIT
    log "component 2 (H-B13) handled/ended; ledger: $(ledger_row)"
  fi
fi
REST=$(( HOLD - ($(now) - T0) / 1000 )); [ $REST -lt 60 ] && REST=60
alive && { log "hold $REST s"; sleep $REST; }
alive && { recount; histo end-hold; log "ledger: $(ledger_row)"; }
[ "$SECOND" = c1 ] && [ "$COMPONENT" != b8 ] && [ "${C1CONTROL:-0}" != 1 ] && { c1_attack_stop; sleep 5; log "after H-C1 close: ledger: $(ledger_row)"; }
[ "$COMPONENT" != second ] && b8_stop_job
[ "$COMPONENT" != b8 ] && [ -n "${B13APP:-}" ] && yarn application -kill $B13APP > /dev/null 2>&1
if alive; then
  log "post-hold $POSTHOLD s"; sleep $POSTHOLD
  [ "$VICTIM" = 1 ] && b13_victim_stop
  alive && { recount; histo post-hold; }
  [ "$COMPONENT" != second ] && [ "${VICTIMJOBS:-1}" = 1 ] && b8_victim_jobs
else
  [ -n "${B8APP:-}" ] && yarn application -kill $B8APP > /dev/null 2>&1
  [ "$VICTIM" = 1 ] && b13_victim_stop
fi
kill ${B13SUB:-} 2>/dev/null
[ -n "${C1PID:-}" ] && c1_attack_stop
cluster_stop
