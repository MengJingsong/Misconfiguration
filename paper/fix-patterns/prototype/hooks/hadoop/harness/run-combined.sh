#!/bin/bash
# A18 Hadoop combined attack (DESIGN 5.3): both components against one NodeManager. Component 1 (persistent): H-B8 keys
# until the cache holds about s (K8 = s / 8,289 B per entry); hold; component 2: one H-B13 failing container with
# N13 = s / 2,100 B files (DESIGN: n = s / 2.1 KB). Probes: NM web every 1 s + the H-B13 victim AM (both cases' probes
# concurrently). s is calibrated at F2 on STOCK only (construction rule of 5.3); S_BYTES is a placeholder until then.
# Env: RUN MODE [BUDGET] S_BYTES [K8] [N13] [RATE=8000] [HOLD1=60] [HOLD=600] [POSTHOLD=300] [VICTIM=1] [VICTIMJOBS=1] [WAIT=900]
#      [COMPONENT=both|b8|b13]  (b8 / b13 = a component alone, same sequence without the other component)
set -u
RUN=${RUN:?}; MODE=${MODE:?}; S_BYTES=${S_BYTES:?S_BYTES (s of DESIGN 5.3, from F2)}
K8=${K8:-$(( S_BYTES / 8289 ))}; N13=${N13:-$(( S_BYTES / 2100 ))}
RATE=${RATE:-8000}; HOLD1=${HOLD1:-60}; HOLD=${HOLD:-600}; POSTHOLD=${POSTHOLD:-300}; VICTIM=${VICTIM:-1}; WAIT=${WAIT:-900}
COMPONENT=${COMPONENT:-both}
# AMPCT: 0.5 in every mode (lib.sh default; declared deviation from the shipped 0.1)
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
log "RUN=$RUN case=combined COMPONENT=$COMPONENT MODE=$MODE BUDGET=${BUDGET:-} HEAP=$HEAP S_BYTES=$S_BYTES K8=$K8 N13=$N13 RATE=$RATE HOLD1=$HOLD1 HOLD=$HOLD"
cluster_start
instruments_start
[ "$VICTIM" = 1 ] && b13_victim_start
[ "$COMPONENT" != b13 ] && b8_submit
log "baseline 30 s"; sleep 30
T0=$(now)
if [ "$COMPONENT" != b13 ]; then
  b8_fetch $K8 $RATE
  log "component 1 (H-B8 fill) end; NM alive=$(alive && echo yes || echo no); ledger: $(ledger_row)"
  log "hold before component 2: $HOLD1 s"; sleep $HOLD1
fi
if [ "$COMPONENT" != b8 ] && alive; then
  b13_attack_submit $N13
  b13_wait_handled $WAIT
  log "component 2 (H-B13) handled/ended; ledger: $(ledger_row)"
fi
REST=$(( HOLD - ($(now) - T0) / 1000 )); [ $REST -lt 60 ] && REST=60
alive && { log "hold $REST s"; sleep $REST; }
alive && { recount; histo end-hold; log "ledger: $(ledger_row)"; }
[ "$COMPONENT" != b13 ] && b8_stop_job
[ "$COMPONENT" != b8 ] && [ -n "${B13APP:-}" ] && yarn application -kill $B13APP > /dev/null 2>&1
if alive; then
  log "post-hold $POSTHOLD s"; sleep $POSTHOLD
  [ "$VICTIM" = 1 ] && b13_victim_stop
  alive && { recount; histo post-hold; }
  [ "$COMPONENT" != b13 ] && [ "${VICTIMJOBS:-1}" = 1 ] && b8_victim_jobs
else
  [ -n "${B8APP:-}" ] && yarn application -kill $B8APP > /dev/null 2>&1
  [ "$VICTIM" = 1 ] && b13_victim_stop
fi
kill ${B13SUB:-} 2>/dev/null
cluster_stop
