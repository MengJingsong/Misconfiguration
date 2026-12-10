#!/usr/bin/env bash
# Runs steps one after the other on the node (never overlapping). Usage: chain.sh <step> [<step> ...]
#   step = unit-precheck | unit-instcheck | unit-run | cluster:<phase>:<N>[:replay]
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-run1
H=$R/harness
mkdir -p $R/chain
for s in "$@"; do
  echo "chain step $s start $(date +%s) $(date '+%F %T %Z')" >> $R/chain/chain.log
  case $s in
    unit-*) "$H/unit-run.sh" "${s#unit-}" ;;
    cluster:*) IFS=: read -r _ ph n rp <<< "$s"; "$H/cluster-run.sh" "$ph" "$n" "$rp" ;;
  esac
  echo "chain step $s end $(date +%s) rc=$?" >> $R/chain/chain.log
done
echo "chain done $(date +%s)" >> $R/chain/chain.log
