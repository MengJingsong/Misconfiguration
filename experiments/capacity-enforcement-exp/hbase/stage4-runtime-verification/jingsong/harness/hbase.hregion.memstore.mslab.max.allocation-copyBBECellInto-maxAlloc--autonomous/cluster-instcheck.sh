#!/usr/bin/env bash
# pre-freeze cluster instcheck: two short arms (200 rows) at 262144 and 4096, and a PC-shaped arm (values not used in run 1)
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1
bash "$RUN/harness/cluster-run.sh" instcheck IC262144 262144 200
bash "$RUN/harness/cluster-run.sh" instcheck IC4096 4096 200
bash "$RUN/harness/cluster-run.sh" instcheck ICPC 4096 200 8388608
python3 /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py leftovers --ports 2181,16000,16010,16020,16030 > "$RUN/cluster/instcheck-leftovers.txt" 2>&1; echo "leftovers rc=$?"
echo INSTCHECK-DONE
