#!/usr/bin/env bash
# Order 72: run 1 steps one after the other on the node (never overlapping). Usage: chain.sh
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2-run1
H=$R/harness
mkdir -p $R/chain
echo "chain unit-run start $(date +%s)" >> $R/chain/chain.log
"$H/unit-run.sh" run; echo "chain unit-run end $(date +%s) rc=$?" >> $R/chain/chain.log
echo "chain cluster main start $(date +%s)" >> $R/chain/chain.log
"$H/cluster-run.sh" main W:BASIC:0.02:6000 C0:NONE:-:60000 C1:BASIC:-:60000 C2:BASIC:0.005:60000 C3:BASIC:0.02:60000 \
  C4:BASIC:0.1:60000 C5:BASIC:0.5:60000
echo "chain cluster main end $(date +%s) rc=$?" >> $R/chain/chain.log
echo "chain done $(date +%s)" >> $R/chain/chain.log
