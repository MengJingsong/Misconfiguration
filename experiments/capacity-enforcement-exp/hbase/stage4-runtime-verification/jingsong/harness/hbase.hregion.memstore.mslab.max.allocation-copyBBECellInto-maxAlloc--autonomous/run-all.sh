#!/usr/bin/env bash
# Run-1 chain on pc75: unit tier, then the cluster arms one after the other (never overlapping), then leftovers.
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
echo "RUN-ALL start $(date '+%F %T %Z') epoch=$(date +%s)"
bash "$RUN/harness/unit-run.sh" run1 2>&1 | tee "$RUN/unit/run1.log"
bash "$RUN/harness/cluster-run.sh" run1 K262144 262144 1000
bash "$RUN/harness/cluster-run.sh" run1 K102452 102452 1000
bash "$RUN/harness/cluster-run.sh" run1 K102451 102451 1000
bash "$RUN/harness/cluster-run.sh" run1 K4096 4096 1000
bash "$RUN/harness/cluster-run.sh" run1 PC 4096 1000 33554432
python3 "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 > "$RUN/leftovers-after-run1.txt" 2>&1; echo "leftovers rc=$?"
echo "RUN-ALL DONE $(date '+%F %T %Z') epoch=$(date +%s)"
