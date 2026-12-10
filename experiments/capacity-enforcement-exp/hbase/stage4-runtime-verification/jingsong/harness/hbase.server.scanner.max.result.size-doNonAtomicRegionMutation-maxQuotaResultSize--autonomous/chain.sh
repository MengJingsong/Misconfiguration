#!/usr/bin/env bash
# Order 82: run 1 steps one after the other on the node (never overlapping): unit run, then cluster run.
R=/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1
H=$R/harness
mkdir -p $R/chain
for s in "$@"; do
  echo "chain step $s start $(date +%s)" >> $R/chain/chain.log
  case $s in
    unit-*) "$H/unit-run.sh" "${s#unit-}" ;;
    cluster-*) "$H/cluster-run.sh" "${s#cluster-}" ;;
  esac
  echo "chain step $s end $(date +%s) rc=$?" >> $R/chain/chain.log
done
echo "chain done $(date +%s)" >> $R/chain/chain.log
