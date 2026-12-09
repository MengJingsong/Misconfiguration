#!/usr/bin/env bash
# Run 1: unit tier, then cluster tier, one after the other (never overlapping). Usage on the node:
#   setsid -f bash $B/harness/chain.sh > $B/chain.nohup 2>&1 < /dev/null
B=/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1
echo "chain start $(date) $(date +%s)"
bash "$B/harness/unit-run.sh" run > "$B/unit/unit-run-run.nohup" 2>&1 < /dev/null
echo "unit done $(date) $(date +%s)"
bash "$B/harness/cluster-run.sh" run > "$B/cluster/cluster-run-run.nohup" 2>&1 < /dev/null
echo "cluster done $(date) $(date +%s)"
