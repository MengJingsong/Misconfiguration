#!/usr/bin/env bash
# pre-freeze cluster instcheck: one C1 arm and one C2 arm at C = 1 MiB (values not used in run 1)
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity-run1
[ -d "$RUN/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$RUN/hbase"
# IC1 done (first pass)
bash "$RUN/harness/cluster-run.sh" instcheck IC2b C2 1048576
bash "$RUN/harness/cluster-run.sh" instcheck IC3 C2CTL 1048576
python3 /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py leftovers --ports 2181,16000,16010,16020,16030 > "$RUN/cluster/instcheck/leftovers.txt" 2>&1; echo "leftovers rc=$?"
echo INSTCHECK-DONE
