#!/usr/bin/env bash
# Run 1 chain on pc82: unit tier, then cluster tier, one after the other (never overlapping).
#   setsid -f bash "$B/harness/chain.sh" > "$B/chain.nohup" 2>&1 < /dev/null
B=/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1
echo "[$(date -u '+%F %T UTC') | $(date +%s)] chain start"
bash "$B/harness/unit-run.sh" run > "$B/unit/unit-run-run.nohup" 2>&1 < /dev/null
echo "[$(date -u '+%F %T UTC') | $(date +%s)] unit done rc=$?"
bash "$B/harness/cluster-run.sh" run > "$B/cluster/cluster-run-run.nohup" 2>&1 < /dev/null
echo "[$(date -u '+%F %T UTC') | $(date +%s)] cluster done rc=$?"
echo "[$(date -u '+%F %T UTC') | $(date +%s)] CHAIN DONE"
