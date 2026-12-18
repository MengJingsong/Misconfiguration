#!/bin/bash
# A18 Hadoop hooks smoke test (NOT a counted run, NOT an F2 warm-up): one NodeManager in MODE with a placeholder
# BUDGET, short loads only. Sequence:
#  1. victim AM (H-B13 probe, A23) started;
#  2. H-B13 attacker A: one failing container with N1 files (fits the budget: charged, then released at the finally);
#  3. H-B13 attacker B: N2 files (above the budget in D1: the listing is refused -> container FAILED, short diagnostics);
#  4. H-B8: attacker job + K8 variant keys open-loop at RATE (above the budget in D1: the reclaimer evicts FIFO);
#  4b. optional VHOLD s with the cache still full while the victim AM keeps relaunching (every 30 s): each
#      relaunch's failure lists the victim's log dir (D1: a small listing that needs a cache reclaim to fit);
#  4c. optional N3 > 0 (v3 guard test): one more H-B13 attacker with N3 files while the cache is full (above B):
#      the listing must be refused at once by the hook's over-budget guard, with no cache eviction;
#  5. recount (drift (a)) and the last ledger.csv row; stop everything.
#  v6 options (review M2, 2026-12-17): SKIP13=1 skips steps 1-3; VJOBS_FIRST=1 runs the case's two victim jobs
#      (60 s apart unless VICTIM_GAP) before step 4, so victim-owned IndexCache entries are the oldest in the FIFO and a
#      full budget evicts them first (EVICT lines per owner in ledger/hook-events.log; summary.json classes them).
# Env: RUN MODE [BUDGET] [N1=20000] [N2=80000] [K8=30000] [RATE=2000] [HEAP=2g] [VHOLD=0] [VFILES=0] [N3=0] [A18_XMX]
#      [SKIP13=0] [VJOBS_FIRST=0] (lib.sh env)
set -u
RUN=${RUN:?}; MODE=${MODE:?}; N1=${N1:-20000}; N2=${N2:-80000}; K8=${K8:-30000}; RATE=${RATE:-2000}
DUMP=${DUMP:-0}; VHOLD=${VHOLD:-0}; N3=${N3:-0}
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
log "SMOKE RUN=$RUN MODE=$MODE BUDGET=${BUDGET:-} A18_XMX=${A18_XMX:-} N1=$N1 N2=$N2 K8=$K8 RATE=$RATE VHOLD=$VHOLD VFILES=${VFILES:-0} AMPCT=$AMPCT SKIP13=${SKIP13:-0} VJOBS_FIRST=${VJOBS_FIRST:-0}"
cluster_start
instruments_start
sleep 5
log "ledger after start: $(ledger_row)"
[ "${SKIP13:-0}" = 1 ] || b13_victim_start
for step in A B; do
  [ "${SKIP13:-0}" = 1 ] && break
  [ $step = A ] && N=$N1 || N=$N2
  b13_attack_submit $N
  b13_wait_handled 300
  sleep 5
  log "H-B13 $step (N=$N) app=$B13APP state=$(app_state $B13APP) ledger: $(ledger_row)"
  log "H-B13 $step diagnostics: $(curl -s -m 10 "http://$H:8088/ws/v1/cluster/apps/$B13APP" | python3 -I -c 'import json,sys; a=json.load(sys.stdin)["app"]; print(a["finalStatus"], len(a.get("diagnostics","")), a.get("diagnostics","")[:300].replace("\n"," | "))' 2>&1)"
  for i in $(seq 30); do s=$(app_state $B13APP); case "$s" in FINISHED|FAILED|KILLED) break;; esac; sleep 2; done
  log "H-B13 $step final app state=$(app_state $B13APP)"
  kill ${B13SUB:-} 2>/dev/null
done
if [ "${VJOBS_FIRST:-0}" = 1 ]; then b8_victim_jobs; log "after victim jobs: ledger: $(ledger_row)"; fi
b8_submit
b8_fetch $K8 $RATE
sleep 5
log "after H-B8: ledger: $(ledger_row)"
if [ "$VHOLD" -gt 0 ]; then
  log "hold $VHOLD s with the cache full; victim launches so far: $(wc -l < $R/victim-launches.log)"
  sleep $VHOLD
  log "after hold: victim launches: $(wc -l < $R/victim-launches.log); ledger: $(ledger_row)"
fi
if [ "$N3" -gt 0 ]; then
  log "H-B13 C (N=$N3) with the cache full; before: ledger: $(ledger_row)"
  b13_attack_submit $N3
  b13_wait_handled 300
  sleep 5
  log "H-B13 C app=$B13APP state=$(app_state $B13APP) after: ledger: $(ledger_row)"
  log "H-B13 C guard events: $(grep -c GUARD_OVERBUDGET $R/ledger/hook-events.log 2>/dev/null || echo 0); refusals: $(grep -c REFUSE $R/ledger/ledger.log)"
  kill ${B13SUB:-} 2>/dev/null
fi
recount
b8_stop_job
[ "${SKIP13:-0}" = 1 ] || b13_victim_stop
sleep 5
log "end: ledger: $(ledger_row)"
log "probe-nm: $(awk '{print $3}' $R/probe-nm.log | sort | uniq -c | tr '\n' ' '); probe-victim: $(awk '{print $3}' $R/probe-victim.log | sort | uniq -c | tr '\n' ' ')"
cluster_stop
