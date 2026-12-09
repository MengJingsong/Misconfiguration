#!/usr/bin/env bash
# Run-1 chain on pc91 (unit tier, then the cluster arms one after the other; never overlapping)
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity-run1
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
echo "RUN-ALL start $(date '+%F %T %Z') epoch=$(date +%s)"
echo "unit tier already done (run 1); cluster tier restarted after defect R1"
[ -d "$RUN/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$RUN/hbase"
bash "$RUN/harness/cluster-run.sh" run1 C1-64K C1 65536
bash "$RUN/harness/cluster-run.sh" run1 C1-2M C1 2097152
bash "$RUN/harness/cluster-run.sh" run1 C1-8M C1 8388608
bash "$RUN/harness/cluster-run.sh" run1 C2 C2 2097152
bash "$RUN/harness/cluster-run.sh" run1 C2CTL C2CTL 2097152
python3 "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 > "$RUN/leftovers-after-run1.txt" 2>&1; echo "leftovers rc=$?"
echo "RUN-ALL DONE $(date '+%F %T %Z') epoch=$(date +%s)"
