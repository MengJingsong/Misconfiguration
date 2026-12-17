#!/bin/bash
# A18 Hadoop exploratory adaptive-size arm (owner ruling 2026-12-17). DECLARED at F2, RUN ONLY AFTER THE OWNER SIGNS F2.
# Cell x: no prediction, reported only, not counted. H-B13 D1 (hooks v4, joincopy) at N = 300,000 and N = 500,000 files
# (255-char names) x3 each; STOCK x1 per size for reference. Frozen F2 values from budget.json (passed explicitly, E-Q6;
# B per AMENDMENT-A2: 0.85 x H - L_base, H = PS Old Gen max; F1 B 1786861772 superseded).
# Usage (on a locked node, after sign-off):  bash f2/queue-explore-adaptive.sh [d1|stock|all]   (default all)
# Logs: $A18_BASE/explore/<run>/, queue log explore/queue-explore-<host>.log. About 2.2 node-h for all 8 runs.
set -u
WHAT=${1:-all}
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/explore HN=$H
[ -e $A/F2-SIGNED ] || { echo "F2 not signed (no $A/F2-SIGNED): refusing to run the exploratory arm"; exit 2; }
cd $A; mkdir -p explore; QL=explore/queue-explore-$(hostname -s).log
F2="BUDGET=1178556620 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576"
q() { echo "$(date +%s) $(date +%T) START $*" >> $QL; env "$@" >> ${QL%.log}.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> $QL; }
for n in 300000 500000; do
  if [ "$WHAT" = all ] || [ "$WHAT" = d1 ]; then
    for i in 1 2 3; do q RUN=x-b13-d1-n$n-$i MODE=D1 $F2 DUMP=0 N=$n VICTIM=1 bash $H/run-b13.sh; done
  fi
  if [ "$WHAT" = all ] || [ "$WHAT" = stock ]; then
    q RUN=x-b13-stock-n$n-1 MODE=STOCK DUMP=0 N=$n VICTIM=1 bash $H/run-b13.sh
  fi
done
touch explore/queue-explore-$(hostname -s)-$WHAT.done
