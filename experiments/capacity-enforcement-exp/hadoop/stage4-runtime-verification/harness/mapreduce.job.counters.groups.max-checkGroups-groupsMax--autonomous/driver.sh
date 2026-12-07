#!/usr/bin/env bash
R=${1:?R}; H=$(cd "$(dirname "$0")" && pwd)
echo "[$(date '+%F %T %Z')] driver start pid=$$"
$H/unit-run.sh $R
$H/cluster-run.sh $R
echo "[$(date '+%F %T %Z')] driver end"
