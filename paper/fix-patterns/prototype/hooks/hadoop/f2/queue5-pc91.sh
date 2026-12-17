#!/bin/bash
# A18 Hadoop F2 phase 5, pc91 (AMENDMENT-A1): H-B8 component alone in STOCK runs 2-3 at s, gated as queue5-pc82.
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh; PEER=pc82
for i in 2 3; do stopped2 && exit 3
  q RUN=f2-comp-b8-stock-$i MODE=STOCK DUMP=0 COMPONENT=b8 S_BYTES=$S K8=$K8 bash $H/run-combined.sh; gate2 f2-comp-b8-stock-$i; done
touch f2/queue5-pc91.done
