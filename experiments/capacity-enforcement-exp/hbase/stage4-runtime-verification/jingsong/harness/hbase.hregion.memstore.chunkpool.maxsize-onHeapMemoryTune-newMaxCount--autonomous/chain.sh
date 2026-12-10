#!/usr/bin/env bash
# Runs steps one after the other on the node (never overlapping). Usage: chain.sh <step> [<step> ...]
#   step = unit:<phase>:<rep>:<T> | cluster:<phase>:<arm>[:short]
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1
H=$R/harness; mkdir -p $R/chain
for s in "$@"; do
  echo "chain step $s start $(date +%s)" >> $R/chain/chain.log
  case $s in
    unit:*) IFS=: read -r _ ph rep t <<< "$s"; "$H/unit-run.sh" arm "$ph" "$rep" "$t" ;;
    cluster:*) IFS=: read -r _ ph arm sh <<< "$s"; "$H/cluster-run.sh" "$ph" "$arm" $sh ;;
  esac
  echo "chain step $s end $(date +%s) rc=$?" >> $R/chain/chain.log
done
echo "chain done $(date +%s)" >> $R/chain/chain.log
