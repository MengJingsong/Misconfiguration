#!/bin/bash
# A18 Hadoop exploratory adaptive-size arm (owner ruling 2026-12-17). DECLARED at F2, RUN ONLY AFTER THE OWNER SIGNS F2.
# Cell x: no prediction, reported only, not counted. H-B13 D1 (hooks v4, joincopy) at N = 300,000 and N = 500,000 files
# (255-char names) x3 each; STOCK x1 per size for reference. Frozen F2 values from budget.json (passed explicitly, E-Q6;
# B per AMENDMENT-A2: 0.85 x H - L_base, H = PS Old Gen max; F1 B 1786861772 superseded).
# Usage (on a locked node, after sign-off):  bash f2/queue-explore-adaptive.sh [d1|stock|all|brkh]   (default all)
# Logs: $A18_BASE/explore/<run>/, queue log explore/queue-explore-<host>.log. About 2.2 node-h for all 8 runs.
# brkh (owner rulings 2026-12-17, separate target, not part of "all"): BREAKER with its limit at 0.95 x H instead of
# 0.95 x Xmx, on the H-B8 single case, on the combined H-B8 + H-C1 attack at s', and on the NM large legitimate
# request (one complete 128 MiB frame, as queue-counted.sh llr), x3 each, pc91, same harness and options as the
# matching BREAKER arms of queue-counted.sh (b8, comb, llr). Exploratory: reported, not scored. The frozen
# ledger (0584de3a...) computes the BREAKER limit as (long) (0.95 x a18.xmx) and reads a18.xmx nowhere else in BREAKER,
# so A18_XMX=1431830528 (-Da18.xmx; H = PS Old Gen max) gives limit 1,360,239,001; the NM keeps -Xmx2g. About 2.8 node-h.
set -u
WHAT=${1:-all}
case "$WHAT" in d1|stock|all|brkh) ;; *) echo "unknown: $WHAT"; exit 2 ;; esac
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/explore HN=$H
[ -e $A/F2-SIGNED ] || { echo "F2 not signed (no $A/F2-SIGNED): refusing to run the exploratory arm"; exit 2; }
cd $A; mkdir -p explore; QL=explore/queue-explore-$(hostname -s).log
F2="BUDGET=1178556620 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576"
q() { echo "$(date +%s) $(date +%T) START $*" >> $QL; env "$@" >> ${QL%.log}.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> $QL; }
if [ "$WHAT" = brkh ]; then
  NODE=$(hostname -f | cut -d. -f1)
  [ "$NODE" = pc91 ] || { echo "target brkh runs on pc91 only (this is $NODE)"; exit 2; }
  HX=1431830528   # H (budget.json "H"); BREAKER limit 0.95 x H = 1,360,239,001 (budget.json breaker_limit_at_H_exploratory)
  S=1003198464; K8=121027; C1N=8; C1LEN=134217728; HC_B8=1217064060; HC_COMB=1351273692; HC_C1=1351273692
  for i in 1 2 3; do q RUN=x-b8-breaker-h-$i MODE=BREAKER A18_XMX=$HX $F2 HELD_THRESHOLD=$HC_B8 DUMP=0 KEYS=400000 RATE=8000 bash $H/run-b8.sh; done
  for i in 1 2 3; do q RUN=x-comb-breaker-h-$i MODE=BREAKER A18_XMX=$HX $F2 HELD_THRESHOLD=$HC_COMB DUMP=0 COMPONENT=both SECOND=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh; done
  # large legitimate request: shows whether BREAKER-at-H protects by over-refusing (whole-heap used, young gen included,
  # against a limit sized to the old gen)
  for i in 1 2 3; do q RUN=x-llr-breaker-h-$i MODE=BREAKER A18_XMX=$HX $F2 HELD_THRESHOLD=$HC_C1 DUMP=0 COMPONENT=c1 C1CONTROL=1 C1N=1 C1LEN=$C1LEN S_BYTES=0 bash $H/run-combined.sh; done
  touch explore/queue-explore-$(hostname -s)-brkh.done
  exit 0
fi
for n in 300000 500000; do
  if [ "$WHAT" = all ] || [ "$WHAT" = d1 ]; then
    for i in 1 2 3; do q RUN=x-b13-d1-n$n-$i MODE=D1 $F2 DUMP=0 N=$n VICTIM=1 bash $H/run-b13.sh; done
  fi
  if [ "$WHAT" = all ] || [ "$WHAT" = stock ]; then
    q RUN=x-b13-stock-n$n-1 MODE=STOCK DUMP=0 N=$n VICTIM=1 bash $H/run-b13.sh
  fi
done
touch explore/queue-explore-$(hostname -s)-$WHAT.done
