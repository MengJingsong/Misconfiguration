#!/usr/bin/env bash
# Run 1 of order 61 (frozen design): unit tier, then cluster tier, never overlapping.
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1
H=$R/harness
echo "RUN1 start $(date '+%F %T %Z') epoch=$(date +%s)"
for m in direct viaMaster1M viaMaster16M viaMaster256M; do $H/unit-run.sh $m U-$m; done
echo "UNIT-DONE $(date '+%F %T %Z') epoch=$(date +%s)"
$H/cluster-run.sh 1048576 C1M-a
$H/cluster-run.sh 16777216 C16M-a
$H/cluster-run.sh 268435456 C256M-a
$H/cluster-run.sh 1048576 C1M-b
$H/cluster-run.sh 16777216 C16M-b
$H/cluster-run.sh 268435456 C256M-b
$H/cluster-run.sh 0 K0
echo "RUN1-DONE $(date '+%F %T %Z') epoch=$(date +%s)"
