#!/bin/bash
# A18 Hadoop F2 phase 5, pc82 (AMENDMENT-A1): H-C1 component alone in STOCK x3 at s (c = ceil(s / 128 MiB) = 10 stalled
# frames on the NM localizer port), gated: any run reaching E stops (not constructible).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 1 2 3; do stopped2 && exit 3
  q RUN=f2-comp-c1-stock-$i MODE=STOCK DUMP=0 COMPONENT=c1 S_BYTES=$S K8=$K8 C1N=$C1N C1LEN=$C1LEN bash $H/run-combined.sh; gate2 f2-comp-c1-stock-$i; done
touch f2/queue5-pc82.done
