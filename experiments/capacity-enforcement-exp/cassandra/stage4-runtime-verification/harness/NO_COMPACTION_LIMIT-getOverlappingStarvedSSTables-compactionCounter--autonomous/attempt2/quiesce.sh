#!/bin/bash
# AM3 (5.0.9-tolerant regex, defect 4 of attempt 1): quiet = pending 0 and no keyspace1 row on 3 consecutive 10-s polls; 20 min timeout; then 60 s idle.
W=/mydata/jingsong-cass-s4/o235-c2/cassandra
q=0; t0=$(date +%s)
while true; do
  out=$(timeout 60 $W/bin/nodetool compactionstats 2>&1)
  if echo "$out" | grep -Eq "pending tasks[: ]+0( |$)" && ! echo "$out" | grep -q "keyspace1"; then q=$((q+1)); else q=0; fi
  [ $q -ge 3 ] && { echo "QUIESCE quiet after $(( $(date +%s)-t0 )) s"; break; }
  if [ $(( $(date +%s)-t0 )) -gt 1200 ]; then echo "QUIESCE TIMEOUT 1200 s"; echo "$out" | head -5; break; fi
  sleep 10
done
sleep 60
