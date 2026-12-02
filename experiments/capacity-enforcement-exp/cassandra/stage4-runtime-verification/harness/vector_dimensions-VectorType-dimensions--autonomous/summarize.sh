#!/bin/bash
# summarize.sh <L> : compact readings for cluster run L (on node)
L=$1; R=/mydata/jingsong-cass-s4/o219-r2; C=$R/cluster; D=$R/cluster-$L-driver.log
echo "## run $L"; grep -E "vector_dimensions_threshold" $D
grep -E "message=\"Guardrail|^pc[23]? rc=|^(mk100k|mk1m|vsize|big_[0-9]+) rc=|vsize-call rc" $D
grep -A2 "vd.vsize(vd.mk1m())" $D | tail -1
for d in 16 1000000 50000000 100000000; do
  echo "D=$d calls: $(sed -n "/STEP7 D=$d start/,/STEP7 D=$d end/p" $D | grep -c 'message="java.util.NoSuchElementException"') NSEE of $(sed -n "/STEP7 D=$d start/,/STEP7 D=$d end/p" $D | grep -c '^--- call')"
done
grep -E "^(vd.pc absent|[0-9]+\s+/.*pc-|insert 20 done)" $D; grep -A3 "SELECT count" $D | grep -E "^\s+[0-9]+$"
cat $C/alloc-$L.txt
echo "humongous-cause GC lines: $(grep -c 'Humongous Allocation' $C/logs-$L/gc.log)"
grep -E "CLUSTER_${L}_DONE|NO_DAEMON_LEFT|NO_JSTAT_LEFT|KILLED9|NODE_DIED" $D
