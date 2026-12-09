#!/usr/bin/env bash
# Stage-4 o45 attempt 2, the frozen run (runs ON pc85, one step after the other): unit run (3 reps + regression),
# then every cluster arm (A D B C1 C2, recorded-only X Z), then the frozen analysis on the node copies.
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-attempt2
echo "=== run-chain start $(date '+%F %T %Z') epoch $(date +%s)"
grep -q '^jingsong-hbase-s4 o45a2 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o45a2"; exit 3; }
sha256sum "$R"/harness/*.py "$R"/harness/*.sh "$R"/harness/*.java "$R"/harness/o45/*.java
"$R/harness/unit-run.sh" run; echo "unit run rc=$?"
"$R/harness/cluster-run.sh" arms; echo "cluster arms rc=$?"
python3 "$R/harness/analyze.py" unit "$R/unit" > "$R/analyze-unit.txt" 2>&1; tail -1 "$R/analyze-unit.txt"
python3 "$R/harness/analyze.py" cluster "$R/cluster/out" > "$R/analyze-cluster.txt" 2>&1; tail -1 "$R/analyze-cluster.txt"
echo "=== run-chain end $(date '+%F %T %Z') epoch $(date +%s)"
echo RUN-CHAIN-DONE
