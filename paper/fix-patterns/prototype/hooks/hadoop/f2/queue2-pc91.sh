#!/bin/bash
# A18 Hadoop F2 phase 2, pc91: H-B8 CA STOCK runs 2-3 (P_ref H-B8); H-B8 component alone at s in STOCK x3 (5.3);
# combined-attack calibration in STOCK (5.3): x3 at s; if E < 2/3, s x 1.1, 1.2, ... capped at 0.95 B (K8, N13 scaled).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 2 3; do q RUN=f2-b8-ca-stock-$i MODE=STOCK DUMP=0 B8MODE=same KEYS=400000 RATE=8000 bash $H/run-b8.sh; mark f2-b8-ca-stock-$i; done
for i in 1 2 3; do q RUN=f2-comp-b8-stock-$i MODE=STOCK DUMP=0 COMPONENT=b8 S_BYTES=$S K8=$K8 N13=$N13 bash $H/run-combined.sh; mark f2-comp-b8-stock-$i; done
CAP=$(( B * 95 / 100 ))
for step in 0 1 2 3 4; do
  SS=$(( S * (10 + step) / 10 )); [ $SS -gt $CAP ] && SS=$CAP
  k8=$(( SS / 8289 )); n13=$(python3 -c "print(int($SS / 3254.1))")
  e=0
  for i in 1 2 3; do RN=f2-comb-stock-s$step-$i
    q RUN=$RN MODE=STOCK DUMP=0 COMPONENT=both S_BYTES=$SS K8=$k8 N13=$n13 bash $H/run-combined.sh; mark $RN
    ep $RN && e=$((e + 1)); done
  echo "$(date +%s) step $step s=$SS K8=$k8 N13=$n13 E=$e/3" >> $QL
  [ $e -ge 2 ] && break
  [ $SS -ge $CAP ] && { echo "$(date +%s) NOT CONSTRUCTIBLE at 0.95 B" >> $QL; break; }
done
touch f2/queue2-pc91.done
