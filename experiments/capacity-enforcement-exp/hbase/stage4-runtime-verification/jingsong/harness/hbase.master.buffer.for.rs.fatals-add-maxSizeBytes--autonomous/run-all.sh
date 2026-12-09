#!/usr/bin/env bash
# Run-1 chain for order 60 (ON pc85): unit tier, then cluster tier, one after the other.
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-run1
echo "run-all start $(date '+%F %T %Z') epoch $(date +%s)"
"$R/harness/unit-run.sh" run1
"$R/harness/cluster-run.sh" run1 C1:unset:400 C2:67108864:400 C3:268435456:400 C4:1073741824:400
echo "run-all end $(date '+%F %T %Z') epoch $(date +%s)"
