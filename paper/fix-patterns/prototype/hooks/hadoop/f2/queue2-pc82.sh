#!/bin/bash
# A18 Hadoop F2 phase 2, pc82 (owner ruling 2026-12-16): H-B13 STOCK T1 reruns 2-3 (entries at OOM from the dump);
# OFF attack check H-B13 (R-m8); CA1 STOCK x3 (P_ref H-B13); H-B13 component alone at s in STOCK x3 (5.3);
# combined matched control in STOCK x3 (H-B8 CA + H-B13 CA1 together; P_ref combined).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 2 3; do q RUN=f2-b13-stock-$i MODE=STOCK DUMP=1 N=800000 VICTIM=1 bash $H/run-b13.sh; mark f2-b13-stock-$i; count_dump f2-b13-stock-$i; done
q RUN=f2-b13-off-attack-1 MODE=OFF DUMP=0 N=800000 VICTIM=1 bash $H/run-b13.sh; mark f2-b13-off-attack-1
for i in 1 2 3; do q RUN=f2-b13-ca1-stock-$i MODE=STOCK DUMP=0 N=200000 VICTIM=1 bash $H/run-b13.sh; mark f2-b13-ca1-stock-$i; done
for i in 1 2 3; do q RUN=f2-comp-b13-stock-$i MODE=STOCK DUMP=0 COMPONENT=b13 S_BYTES=$S K8=$K8 N13=$N13 bash $H/run-combined.sh; mark f2-comp-b13-stock-$i; done
for i in 1 2 3; do q RUN=f2-comb-ca-stock-$i MODE=STOCK DUMP=0 COMPONENT=both B8MODE=same S_BYTES=control K8=400000 N13=200000 bash $H/run-combined.sh; mark f2-comb-ca-stock-$i; done
touch f2/queue2-pc82.done
