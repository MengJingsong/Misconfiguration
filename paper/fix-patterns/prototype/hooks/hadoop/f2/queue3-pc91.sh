#!/bin/bash
# A18 Hadoop F2 phase 3, pc91: H-B13 component alone in STOCK at N13 = 296,060, run 3; then H-B8 component alone runs 2-3
# (they count only if all three H-B13 runs stay below the endpoint).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
q RUN=f2-comp-b13j-stock-3 MODE=STOCK DUMP=0 COMPONENT=b13 S_BYTES=$S K8=$K8 N13=$N13 bash $H/run-combined.sh; gate f2-comp-b13j-stock-3
for i in 2 3; do [ -e f2/STOP-not-constructible ] && exit 3
  q RUN=f2-comp-b8-stock-$i MODE=STOCK DUMP=0 COMPONENT=b8 S_BYTES=$S K8=$K8 N13=$N13 bash $H/run-combined.sh; mark f2-comp-b8-stock-$i; done
touch f2/queue3-pc91.done
