#!/usr/bin/env bash
# Order 85: run 1 steps one after the other on the node (never overlapping). Usage: chain.sh
R=/mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1
H=$R/harness
mkdir -p $R/chain
echo "chain unit start $(date +%s)" >> $R/chain/chain.log
"$H/unit-run.sh" arms main u01 u02 u03 uctl
echo "chain unit end $(date +%s) rc=$?" >> $R/chain/chain.log
python3 "$H/analyze_unit.py" $R/unit/main/readings.txt u01 u02 u03 --control uctl > $R/unit/main/analyze_unit.out 2>&1
echo "chain cluster start $(date +%s)" >> $R/chain/chain.log
"$H/cluster-run.sh" main C02:0.2:30000:400000:8 C04:default:30000:400000:8 C06:0.6:30000:400000:8 CCTL:default:0:400000:8
echo "chain cluster end $(date +%s) rc=$?" >> $R/chain/chain.log
python3 "$H/analyze_cluster.py" $R/cluster/main C02 C04 C06 --control CCTL > $R/cluster/main/analyze_cluster.out 2>&1
echo "chain done $(date +%s)" >> $R/chain/chain.log
