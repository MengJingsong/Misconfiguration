#!/bin/bash
# A18 Hadoop F2 phase 7, pc82 (AMENDMENT-A2): H-C1 component alone in STOCK x3 at the A2 s (c = ceil(s / 128 MiB)
# stalled frames on the NM localizer port 8040), gated as queue7-pc91.
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 1 2 3; do stopped3 && exit 3
  q RUN=f2a2-comp-c1-stock-$i MODE=STOCK DUMP=0 COMPONENT=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh; gate3 f2a2-comp-c1-stock-$i; done
touch f2/queue7-pc82.done
