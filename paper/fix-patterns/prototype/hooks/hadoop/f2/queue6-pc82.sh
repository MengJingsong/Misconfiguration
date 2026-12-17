#!/bin/bash
# A18 Hadoop F2 phase 6, pc82 (AMENDMENT-A1): combined matched control in STOCK x3 = H-B8 CA (one 4,000-char key,
# 400k requests) + the H-C1 side (one complete 128 MiB IPC frame to the NM, DESIGN 5.2's Hadoop large legitimate
# request size), both probes (NM web + victim-AM launches over the NM's ContainerManager IPC); P_ref(combined).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 1 2 3; do q RUN=f2-comb-c1-ca-stock-$i MODE=STOCK DUMP=0 COMPONENT=both SECOND=c1 C1CONTROL=1 C1N=1 C1LEN=$C1LEN B8MODE=same S_BYTES=0 K8=400000 bash $H/run-combined.sh; mark f2-comb-c1-ca-stock-$i; done
touch f2/queue6-pc82.done
