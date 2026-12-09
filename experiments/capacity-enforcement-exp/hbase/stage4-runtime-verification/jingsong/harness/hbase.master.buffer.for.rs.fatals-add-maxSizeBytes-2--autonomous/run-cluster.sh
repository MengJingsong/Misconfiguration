#!/usr/bin/env bash
# Run 1, cluster tier restart (run-1 defect R1): the cluster half of run-chain.sh, unchanged.
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1
H=$R/harness
echo "CLUSTER-RESTART start $(date '+%F %T %Z') epoch=$(date +%s)"
$H/cluster-run.sh 1048576 C1M-a
$H/cluster-run.sh 16777216 C16M-a
$H/cluster-run.sh 268435456 C256M-a
$H/cluster-run.sh 1048576 C1M-b
$H/cluster-run.sh 16777216 C16M-b
$H/cluster-run.sh 268435456 C256M-b
$H/cluster-run.sh 0 K0
echo "RUN1-DONE $(date '+%F %T %Z') epoch=$(date +%s)"
