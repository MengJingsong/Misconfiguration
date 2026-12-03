#!/usr/bin/env bash
# Detached driver for order 54: unit tier, then cluster tier. Usage: driver.sh <run-dir>
R=${1:?}
echo "driver start $(date +'%F %T %Z')"
$R/harness/unit-run.sh $R $R/harness
echo "unit done $(date +'%F %T %Z')"
$R/harness/cluster-run.sh $R
echo "driver end $(date +'%F %T %Z')"
