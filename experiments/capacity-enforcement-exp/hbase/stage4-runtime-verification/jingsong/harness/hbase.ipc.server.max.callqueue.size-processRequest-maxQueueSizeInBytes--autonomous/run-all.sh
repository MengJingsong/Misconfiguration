#!/usr/bin/env bash
# Stage-4 o55 run 1 chain (after the freeze): unit arms U1-U4 (B2b), then cluster arms C1-C5 (B3b), one after the other.
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1
echo "RUN1 START $(date '+%F %T %Z') epoch $(date +%s)"
$R/harness/unit-run.sh arm U1 33554432 64
$R/harness/unit-run.sh arm U2 67108864 64
$R/harness/unit-run.sh arm U3 134217728 64
$R/harness/unit-run.sh arm U4 1073741824 64
echo "UNIT DONE $(date '+%F %T %Z') epoch $(date +%s)"
for a in C1 C2 C3 C4 C5; do $R/harness/cluster-run.sh arm $a; done
echo "RUN1 DONE $(date '+%F %T %Z') epoch $(date +%s)"
