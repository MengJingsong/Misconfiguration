#!/bin/bash
# A18 Hadoop F2 phase 9, pc82 (AMENDMENT-A2): as queue9-pc91 for the H-C1 component alone at c' = ceil(s'/128 MiB),
# s' = 1.2 s (step 2), gated.
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
SS=$(( S * 12 / 10 )); k8=$(( SS / 8289 )); c1n=$(( (SS + C1LEN - 1) / C1LEN ))
for i in 1 2 3; do stopped3 && exit 3
  q RUN=f2a2-comp-c1-stock-s2-$i MODE=STOCK DUMP=0 COMPONENT=c1 S_BYTES=$SS K8=$k8 C1N=$c1n C1LEN=$C1LEN bash $H/run-combined.sh; gate3 f2a2-comp-c1-stock-s2-$i; done
touch f2/queue9-pc82.done
