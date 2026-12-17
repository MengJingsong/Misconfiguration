#!/bin/bash
# A18 Hadoop F2 phase 8, pc82 (AMENDMENT-A2): combined matched control in STOCK x3 (as queue6-pc82: H-B8 CA, one
# 4,000-char key, 400k requests + one complete 128 MiB IPC frame), both probes; P_ref(combined). Started by the
# session only after queue7 passed on both nodes.
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
stopped3 && exit 3
for i in 1 2 3; do q RUN=f2a2-comb-c1-ca-stock-$i MODE=STOCK DUMP=0 COMPONENT=both SECOND=c1 C1CONTROL=1 C1N=1 C1LEN=$C1LEN B8MODE=same S_BYTES=0 K8=400000 bash $H/run-combined.sh; mark f2a2-comb-c1-ca-stock-$i; done
touch f2/queue8-pc82.done
