#!/bin/bash
# A18 Hadoop F2 phase 8, pc91 (AMENDMENT-A2): combined H-B8 + H-C1 calibration in STOCK x3 at the A2 s; if E < 2/3,
# s x 1.1, 1.2, ... capped at 0.95 B (A2 B), K8 = s'/8,289 and C1N = ceil(s'/128 MiB). Started by the session only
# after queue7 passed on both nodes (components alone E 0/3 each).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
stopped3 && exit 3
CAP=$(( B * 95 / 100 ))
for step in 0 1 2 3 4 5; do
  SS=$(( S * (10 + step) / 10 )); [ $SS -gt $CAP ] && SS=$CAP
  k8=$(( SS / 8289 )); c1n=$(( (SS + C1LEN - 1) / C1LEN ))
  e=0
  for i in 1 2 3; do RN=f2a2-comb-c1-stock-s$step-$i
    q RUN=$RN MODE=STOCK DUMP=0 COMPONENT=both SECOND=c1 S_BYTES=$SS K8=$k8 C1N=$c1n C1LEN=$C1LEN bash $H/run-combined.sh; mark $RN
    ep $RN && e=$((e + 1)); done
  echo "$(date +%s) step $step s=$SS K8=$k8 C1N=$c1n E=$e/3" >> $QL
  [ $e -ge 2 ] && break
  [ $SS -ge $CAP ] && { echo "$(date +%s) NOT CONSTRUCTIBLE at 0.95 B" >> $QL; break; }
done
touch f2/queue8-pc91.done
