#!/usr/bin/env bash
# Run 1 chain (order 101): unit tier, then cluster tier, one after the other.
R=/mydata/jingsong-s4-hbase/hbase.table.max.rowsize-seekScanners-maxRowSize-run1
echo "chain start $(date '+%F %T %Z') $(date +%s)"
bash $R/harness/unit-run.sh run $R/run1/unit
bash $R/harness/cluster-run.sh run1
echo "chain end $(date '+%F %T %Z') $(date +%s)"
