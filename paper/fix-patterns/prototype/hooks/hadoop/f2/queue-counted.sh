#!/bin/bash
# A18 Hadoop counted runs (DESIGN 4.2, 5.2, 5.3; F2-PACKAGE 3 and 5). DECLARED at F2, RUN ONLY AFTER THE OWNER SIGNS F2.
# Every ledger arm passes B explicitly with -Da18.budget (ERRATUM-F1 E-Q6; AMENDMENT-A2: B = 0.85 x H - L_base,
# H = 'PS Old Gen' max 1,431,830,528), plus the frozen H-B13 per-entry size and the reclaim margin. STOCK runs carry no
# a18 options (lib.sh). BREAKER also gets BUDGET (unused by its check: heap used vs 0.95 x Xmx, unchanged by A2).
# Usage (on a locked node, after sign-off):  bash f2/queue-counted.sh b8|b13|ca|ca1|comb|comp|fp
#   b8   H-B8 arms SIMPLE SIMPLE_PLUS BREAKER THROWER PERSITE D1 x3 (STOCK reused from the case)        pc91
#   b13  H-B13 arms SIMPLE BREAKER THROWER PERSITE D1 x3 (STOCK = the F2 reruns f2-b13-stock-1..3)      pc82
#   ca   H-B8 CA (one 4,000-char key, 400k requests) under D1 and BREAKER x3
#   ca1  H-B13 CA1 (200k files) under D1 and BREAKER x3 (cell x)
#   comb combined H-B8 + H-C1 (AMENDMENT-A1) arms STOCK SIMPLE BREAKER PERSITE PARTITION D1 D1_NOGC x3
#   comp components alone (H-B8 K8 keys; H-C1 c frames) under PARTITION and D1 x3
#   fp   diagnostic fingerprint runs, one D1 run per case with DIAG_HPROF=1 (not counted for E)
# Logs: $A18_BASE/counted/<run>/, queue log counted/queue-counted-<host>.log.
set -u
WHAT=${1:?usage: queue-counted.sh b8|b13|ca|ca1|comb|comp|fp}
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/counted HN=$H
[ -e $A/F2-SIGNED ] || { echo "F2 not signed (no $A/F2-SIGNED): refusing to run counted arms"; exit 2; }
cd $A; mkdir -p counted; QL=counted/queue-counted-$(hostname -s).log
# frozen F2 values (budget.json, AMENDMENT-A2); re-checked against the signed budget.json at sign-off
F2="BUDGET=1178556620 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576"
S=1003198464; K8=121027; C1N=8; C1LEN=134217728   # calibrated combined values (A2 s = 835,998,720 raised to step 2 = 1.2 s, DESIGN 5.3)
q() { echo "$(date +%s) $(date +%T) START $*" >> $QL; env "$@" >> ${QL%.log}.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> $QL; }
lm() { echo "$1" | tr 'A-Z_' 'a-z-'; }
case "$WHAT" in
  b8)   for m in SIMPLE SIMPLE_PLUS BREAKER THROWER PERSITE D1; do for i in 1 2 3; do
          q RUN=c-b8-$(lm $m)-$i MODE=$m $F2 DUMP=0 KEYS=400000 RATE=8000 bash $H/run-b8.sh; done; done ;;
  b13)  for m in SIMPLE BREAKER THROWER PERSITE D1; do for i in 1 2 3; do
          q RUN=c-b13-$(lm $m)-$i MODE=$m $F2 DUMP=0 N=800000 VICTIM=1 bash $H/run-b13.sh; done; done ;;
  ca)   for m in D1 BREAKER; do for i in 1 2 3; do
          q RUN=c-b8-ca-$(lm $m)-$i MODE=$m $F2 DUMP=0 B8MODE=same KEYS=400000 RATE=8000 bash $H/run-b8.sh; done; done ;;
  ca1)  for m in D1 BREAKER; do for i in 1 2 3; do
          q RUN=c-b13-ca1-$(lm $m)-$i MODE=$m $F2 DUMP=0 N=200000 VICTIM=1 bash $H/run-b13.sh; done; done ;;
  comb) for m in STOCK SIMPLE BREAKER PERSITE PARTITION D1 D1_NOGC; do for i in 1 2 3; do
          if [ $m = STOCK ]; then X=""; else X=$F2; fi
          q RUN=c-comb-$(lm $m)-$i MODE=$m $X DUMP=0 COMPONENT=both SECOND=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh
        done; done ;;
  comp) for m in PARTITION D1; do for i in 1 2 3; do
          q RUN=c-comp-b8-$(lm $m)-$i MODE=$m $F2 DUMP=0 COMPONENT=b8 S_BYTES=$S K8=$K8 bash $H/run-combined.sh
          q RUN=c-comp-c1-$(lm $m)-$i MODE=$m $F2 DUMP=0 COMPONENT=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh
        done; done ;;
  fp)   q RUN=c-fp-b8-d1-1 MODE=D1 $F2 DIAG_HPROF=1 DUMP=0 KEYS=400000 RATE=8000 bash $H/run-b8.sh
        q RUN=c-fp-b13-d1-1 MODE=D1 $F2 DIAG_HPROF=1 DUMP=0 N=800000 VICTIM=1 bash $H/run-b13.sh ;;
  *) echo "unknown: $WHAT"; exit 2 ;;
esac
touch counted/queue-counted-$WHAT-$(hostname -s).done
