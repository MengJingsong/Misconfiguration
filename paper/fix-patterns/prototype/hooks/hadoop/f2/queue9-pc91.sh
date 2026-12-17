#!/bin/bash
# A18 Hadoop F2 phase 9, pc91 (AMENDMENT-A2): the combined calibration stepped to s' = 1.2 s (step 2); DESIGN 5.3 "alone,
# a component must not reach the endpoint in STOCK (checked x3)" and "components alone: STOCK (from the calibration,
# x3)" are re-checked at the stepped size: H-B8 alone at K8' = s'/8,289, gated (any E -> stop, no further change).
. /mydata/jingsong-oom/a18-proto/f2/f2-common.sh
SS=$(( S * 12 / 10 )); k8=$(( SS / 8289 ))
for i in 1 2 3; do stopped3 && exit 3
  q RUN=f2a2-comp-b8-stock-s2-$i MODE=STOCK DUMP=0 COMPONENT=b8 S_BYTES=$SS K8=$k8 bash $H/run-combined.sh; gate3 f2a2-comp-b8-stock-s2-$i; done
touch f2/queue9-pc91.done
