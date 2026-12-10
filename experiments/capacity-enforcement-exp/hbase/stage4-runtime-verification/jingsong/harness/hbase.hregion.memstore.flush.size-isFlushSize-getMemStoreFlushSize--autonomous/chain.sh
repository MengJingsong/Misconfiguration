#!/usr/bin/env bash
# Order 77: run 1 steps one after the other on the node (never overlapping). Usage: chain.sh
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize-run1
H=$R/harness
mkdir -p $R/chain
echo "chain unit start $(date +%s)" >> $R/chain/chain.log
"$H/unit-run.sh" arms main u1_2m u1_8m u1_32m u1_control_1g u1_tableAttr_8m_over_32m u2_2m u2_8m u2_32m u2_control_1g
echo "chain unit end $(date +%s) rc=$?" >> $R/chain/chain.log
python3 "$H/analyze_unit.py" $R/unit/main/readings.txt > $R/unit/main/analyze_unit.out 2>&1
echo "chain cluster start $(date +%s)" >> $R/chain/chain.log
"$H/cluster-run.sh" main C4:4194304:400000 C16:16777216:400000 C64:67108864:400000 CD:default:400000 C1:1073741824:400000
echo "chain cluster end $(date +%s) rc=$?" >> $R/chain/chain.log
python3 "$H/analyze_cluster.py" $R/cluster/main C4 C16 C64 CD C1 > $R/cluster/main/analyze_cluster.out 2>&1
echo "chain done $(date +%s)" >> $R/chain/chain.log
