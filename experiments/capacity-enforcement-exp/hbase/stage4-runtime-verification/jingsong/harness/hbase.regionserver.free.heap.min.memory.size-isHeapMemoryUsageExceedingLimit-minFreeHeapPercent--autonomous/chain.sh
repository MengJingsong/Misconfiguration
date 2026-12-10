#!/usr/bin/env bash
# Runs steps one after the other on the node (never overlapping). Usage: chain.sh <phase> <step> [<step> ...]
#   step = unit-precheck | unit-instcheck | unit-run | setup | S:<F>:<X> | load | R:<case> | stop
R=/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1
H=$R/harness; PH=$1; shift
mkdir -p $R/chain
for s in "$@"; do
  echo "chain $PH step $s start $(date +%s)" >> $R/chain/chain.log
  case $s in
    unit-*) "$H/unit-run.sh" "${s#unit-}" ;;
    S:*) IFS=: read -r _ f x <<< "$s"; "$H/cluster-run.sh" "$PH" S "$f" "$x" ;;
    R:*) "$H/cluster-run.sh" "$PH" R "${s#R:}" ;;
    *) "$H/cluster-run.sh" "$PH" "$s" ;;
  esac
  echo "chain $PH step $s end $(date +%s) rc=$?" >> $R/chain/chain.log
done
echo "chain $PH done $(date +%s)" >> $R/chain/chain.log
