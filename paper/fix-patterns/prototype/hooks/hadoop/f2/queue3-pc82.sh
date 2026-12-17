#!/bin/bash
# A18 Hadoop F2 phase 3, pc82 (owner ruling 2026-12-17): H-B13 component alone in STOCK at N13 = s/(e13 + j13) = 296,060, runs 1-2.
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
for i in 1 2; do [ -e f2/STOP-not-constructible ] && exit 3
  q RUN=f2-comp-b13j-stock-$i MODE=STOCK DUMP=0 COMPONENT=b13 S_BYTES=$S K8=$K8 N13=$N13 bash $H/run-combined.sh; gate f2-comp-b13j-stock-$i; done
touch f2/queue3-pc82.done
