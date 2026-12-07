#!/usr/bin/env bash
# Runs unit then cluster tier; detached. Usage: driver.sh <R>
R=${1:?R}
echo "driver start $(date) pid $$"
$R/harness/unit-run.sh $R
$R/harness/cluster-run.sh $R
echo "driver end $(date)"
