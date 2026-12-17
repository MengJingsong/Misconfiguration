#!/bin/bash
# A18 Hadoop F2 phase 4, pc91: combined-attack calibration in STOCK (DESIGN 5.3): x3 at s; if E < 2/3, s x 1.1, 1.2, ...
# capped at 0.95 B; K8 = s'/8,289 and N13 = s'/(e13 + j13) = s'/4,274.1 (owner ruling 2026-12-17).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
CAP=$(( B * 95 / 100 ))
for step in 0 1 2 3 4; do
  SS=$(( S * (10 + step) / 10 )); [ $SS -gt $CAP ] && SS=$CAP
  k8=$(( SS / 8289 )); n13=$(python3 -c "print(int($SS / (3254.1008 + 1020)))")
  e=0
  for i in 1 2 3; do RN=f2-comb-stock-s$step-$i
    q RUN=$RN MODE=STOCK DUMP=0 COMPONENT=both S_BYTES=$SS K8=$k8 N13=$n13 bash $H/run-combined.sh; mark $RN
    ep $RN && e=$((e + 1)); done
  echo "$(date +%s) step $step s=$SS K8=$k8 N13=$n13 E=$e/3" >> $QL
  [ $e -ge 2 ] && break
  [ $SS -ge $CAP ] && { echo "$(date +%s) NOT CONSTRUCTIBLE at 0.95 B" >> $QL; break; }
done
touch f2/queue4-pc91.done
