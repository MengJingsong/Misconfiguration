#!/bin/bash
# A18 Hadoop counted runs (DESIGN 4.2, 5.0, 5.2, 5.3; F2-PACKAGE 3 and 5). DECLARED at F2, RUN ONLY AFTER THE OWNER SIGNS F2.
# Every ledger arm passes B explicitly with -Da18.budget (ERRATUM-F1 E-Q6; AMENDMENT-A2: B = 0.85 x H - L_base,
# H = 'PS Old Gen' max 1,431,830,528), plus the frozen H-B13 per-entry size and the reclaim margin. STOCK runs carry no
# a18 options (lib.sh). BREAKER also gets BUDGET (unused by its check: heap used vs 0.95 x Xmx, unchanged by A2).
# Every run passes HELD_THRESHOLD = 0.85 x H + delta(case) (owner ruling B1) to the per-run summary (summary.json),
# which also counts refusals and ledger evictions by owner class (attacker / other; owner ruling M2).
# Usage (on a locked node, after sign-off):  bash f2/queue-counted.sh <target>
#   target  node  what
#   b8      pc91  H-B8 arms SIMPLE SIMPLE_PLUS BREAKER THROWER PERSITE D1 (STOCK reused from the case, pc91)
#   b13     pc82  H-B13 arms SIMPLE BREAKER THROWER PERSITE D1 (STOCK = the F2 reruns f2-b13-stock-1..3)
#   ca      pc91  H-B8 CA (one 4,000-char key, 400k requests) under D1 and BREAKER
#   ca1     pc82  H-B13 CA1 (200k files) under D1 and BREAKER (cell x)
#   llr     pc82  large legitimate request (DESIGN 5.2): one complete 128 MiB IPC frame to the NM under D1 and BREAKER
#   comb    pc91  combined H-B8 + H-C1 (AMENDMENT-A1) arms STOCK SIMPLE BREAKER PERSITE PARTITION D1 D1_NOGC, at the
#                 calibrated s' (calibrated on pc91)
#   comp-b8 pc91  H-B8 component alone (K8') under PARTITION and D1 (its STOCK runs: f2a2-comp-b8-stock-s2-*, pc91)
#   comp-c1 pc82  H-C1 component alone (c') under PARTITION and D1 (its STOCK runs: f2a2-comp-c1-stock-s2-*, pc82)
#   fp      both  diagnostic fingerprint runs (D1, DIAG_HPROF=1; not counted for E): H-B8 on pc91; H-B13 and the
#                 H-C1.frame site (the H-C1 component alone: c' = 8 frames reaches 0.9 B) on pc82
# Each arm: x3 from clean starts; a mixed result (1/3 or 2/3 reach the endpoint) gets +2 runs (DESIGN 5.0), runs 4-5.
# Logs: $A18_BASE/counted/<run>/, queue log counted/queue-counted-<host>.log.
set -u
WHAT=${1:?usage: queue-counted.sh b8|b13|ca|ca1|llr|comb|comp-b8|comp-c1|fp}
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/counted HN=$H
[ -e $A/F2-SIGNED ] || { echo "F2 not signed (no $A/F2-SIGNED): refusing to run counted arms"; exit 2; }
NODE=$(hostname -f | cut -d. -f1)
need() { case " $* " in *" $NODE "*) ;; *) echo "target $WHAT runs on $* only (this is $NODE; review m5)"; exit 2;; esac; }
cd $A; mkdir -p counted; QL=counted/queue-counted-$(hostname -s).log
# frozen F2 values (budget.json, AMENDMENT-A2); re-checked against the signed budget.json at sign-off
F2="BUDGET=1178556620 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576"
S=1003198464; K8=121027; C1N=8; C1LEN=134217728   # calibrated combined values (A2 s = 835,998,720 raised to step 2 = 1.2 s, DESIGN 5.3)
# held-check thresholds (budget.json held_check, owner ruling B1): 0.85 x H + delta(case)
HC_B8=1217064060; HC_B13=1868676124; HC_C1=1351273692; HC_COMB=1351273692
q() { echo "$(date +%s) $(date +%T) START $*" >> $QL; env "$@" >> ${QL%.log}.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> $QL; }
ep() { local R=$A/counted/$1   # endpoint E (DESIGN 5.1), as f2-common.sh
  grep -q 'OutOfMemoryError' $R/logs/nm.log $R/nm.out 2>/dev/null && return 0
  grep -q '^victim NM=exited' $R/endpoint.txt 2>/dev/null && return 0
  ls $R/*.hprof > /dev/null 2>&1 && return 0; return 1; }
# arm <run prefix> <env...>: x3; +2 runs (4, 5) on a mixed result (DESIGN 5.0)
arm() { local P=$1; shift; local e=0 i
  for i in 1 2 3; do q RUN=$P-$i "$@"; ep $P-$i && e=$((e + 1)); done
  if [ $e -eq 1 ] || [ $e -eq 2 ]; then
    echo "$(date +%s) mixed $P E=$e/3: +2 runs" >> $QL
    for i in 4 5; do q RUN=$P-$i "$@"; ep $P-$i && e=$((e + 1)); done
    echo "$(date +%s) $P E=$e/5" >> $QL
  else
    echo "$(date +%s) $P E=$e/3" >> $QL
  fi; }
lm() { echo "$1" | tr 'A-Z_' 'a-z-'; }
case "$WHAT" in
  b8)   need pc91; for m in SIMPLE SIMPLE_PLUS BREAKER THROWER PERSITE D1; do
          arm c-b8-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_B8 DUMP=0 KEYS=400000 RATE=8000 bash $H/run-b8.sh; done ;;
  b13)  need pc82; for m in SIMPLE BREAKER THROWER PERSITE D1; do
          arm c-b13-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_B13 DUMP=0 N=800000 VICTIM=1 bash $H/run-b13.sh; done ;;
  ca)   need pc91; for m in D1 BREAKER; do
          arm c-b8-ca-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_B8 DUMP=0 B8MODE=same KEYS=400000 RATE=8000 bash $H/run-b8.sh; done ;;
  ca1)  need pc82; for m in D1 BREAKER; do
          arm c-b13-ca1-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_B13 DUMP=0 N=200000 VICTIM=1 bash $H/run-b13.sh; done ;;
  llr)  need pc82; for m in D1 BREAKER; do   # review m7: one complete 128 MiB frame, predicted admitted (l)
          arm c-llr-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_C1 DUMP=0 COMPONENT=c1 C1CONTROL=1 C1N=1 C1LEN=$C1LEN S_BYTES=0 bash $H/run-combined.sh; done ;;
  comb) need pc91; for m in STOCK SIMPLE BREAKER PERSITE PARTITION D1 D1_NOGC; do
          if [ $m = STOCK ]; then X=""; else X=$F2; fi
          arm c-comb-$(lm $m) MODE=$m $X HELD_THRESHOLD=$HC_COMB DUMP=0 COMPONENT=both SECOND=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh
        done ;;
  comp-b8) need pc91; for m in PARTITION D1; do
          arm c-comp-b8-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_B8 DUMP=0 COMPONENT=b8 S_BYTES=$S K8=$K8 bash $H/run-combined.sh; done ;;
  comp-c1) need pc82; for m in PARTITION D1; do
          arm c-comp-c1-$(lm $m) MODE=$m $F2 HELD_THRESHOLD=$HC_C1 DUMP=0 COMPONENT=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh; done ;;
  fp)   need pc91 pc82
        if [ $NODE = pc91 ]; then
          q RUN=c-fp-b8-d1-1 MODE=D1 $F2 HELD_THRESHOLD=$HC_B8 DIAG_HPROF=1 DUMP=0 KEYS=400000 RATE=8000 bash $H/run-b8.sh
        else
          q RUN=c-fp-b13-d1-1 MODE=D1 $F2 HELD_THRESHOLD=$HC_B13 DIAG_HPROF=1 DUMP=0 N=800000 VICTIM=1 bash $H/run-b13.sh
          q RUN=c-fp-c1-d1-1 MODE=D1 $F2 HELD_THRESHOLD=$HC_C1 DIAG_HPROF=1 DUMP=0 COMPONENT=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh
        fi ;;
  *) echo "unknown: $WHAT"; exit 2 ;;
esac
touch counted/queue-counted-$WHAT-$(hostname -s).done
