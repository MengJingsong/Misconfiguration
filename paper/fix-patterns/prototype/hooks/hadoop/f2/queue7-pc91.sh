#!/bin/bash
# A18 Hadoop F2 phase 7, pc91 (AMENDMENT-A2): H-B8 component alone in STOCK x3 at the A2 s (K8 = s/8,289), gated:
# any run reaching E stops (not constructible; no further change).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 1 2 3; do stopped3 && exit 3
  q RUN=f2a2-comp-b8-stock-$i MODE=STOCK DUMP=0 COMPONENT=b8 S_BYTES=$S K8=$K8 bash $H/run-combined.sh; gate3 f2a2-comp-b8-stock-$i; done
touch f2/queue7-pc91.done
