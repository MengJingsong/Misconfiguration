#!/usr/bin/env bash
# Order 76: run 1 on the node, steps one after the other (never overlapping): unit tier (frozen B2), then cluster tier
# (frozen B3). Usage: chain.sh   (started with setsid on pc75; log $R/chain/chain.log)
R=/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize-run1
H=$R/harness
mkdir -p $R/chain
echo "chain start $(date '+%F %T %Z') epoch $(date +%s)" >> $R/chain/chain.log
"$H/unit-run.sh" run > $R/chain/unit-run.out 2>&1; echo "chain unit-run end $(date +%s) rc=$?" >> $R/chain/chain.log
"$H/cluster-run.sh" run > $R/chain/cluster-run.out 2>&1; echo "chain cluster-run end $(date +%s) rc=$?" >> $R/chain/chain.log
echo "chain done $(date '+%F %T %Z') epoch $(date +%s)" >> $R/chain/chain.log
