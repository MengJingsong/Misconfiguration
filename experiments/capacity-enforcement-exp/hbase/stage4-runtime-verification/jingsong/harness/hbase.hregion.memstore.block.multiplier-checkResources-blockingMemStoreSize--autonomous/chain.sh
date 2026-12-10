#!/usr/bin/env bash
# Order 75: runs steps one after the other on the node (never overlapping). Usage: chain.sh <step> [<step> ...]
#   step = unit-run | cluster:<phase>:<arm>:<duration>
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize-run1
H=$R/harness
mkdir -p $R/chain
for s in "$@"; do
  echo "chain step $s start $(date +%s) $(date '+%F %T %Z')" >> $R/chain/chain.log
  case $s in
    unit-*) "$H/unit-run.sh" "${s#unit-}" ;;
    cluster:*) IFS=: read -r _ ph arm dur <<< "$s"; "$H/cluster-run.sh" "$ph" "$arm" "$dur" ;;
  esac
  echo "chain step $s end $(date +%s) rc=$?" >> $R/chain/chain.log
done
echo "chain done $(date +%s)" >> $R/chain/chain.log
