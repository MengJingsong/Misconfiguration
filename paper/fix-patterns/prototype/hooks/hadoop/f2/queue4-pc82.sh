#!/bin/bash
# A18 Hadoop F2 phase 4, pc82: combined matched control in STOCK x3 (H-B8 CA + H-B13 CA1 together, both probes; P_ref combined).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 1 2 3; do q RUN=f2-comb-ca-stock-$i MODE=STOCK DUMP=0 COMPONENT=both B8MODE=same S_BYTES=control K8=400000 N13=200000 bash $H/run-combined.sh; mark f2-comb-ca-stock-$i; done
touch f2/queue4-pc82.done
