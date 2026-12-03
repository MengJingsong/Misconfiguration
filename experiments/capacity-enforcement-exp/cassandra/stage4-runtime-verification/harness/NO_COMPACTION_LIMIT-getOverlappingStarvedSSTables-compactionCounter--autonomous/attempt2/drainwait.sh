#!/bin/bash
# AM8 drain-check wait (owner ruling 2026-12-03): quiet = pending 0 and no keyspace1 row on 2 consecutive 10-s polls; timeout 300 s.
# Prints "quiet" or "timeout" on its last line.
W=/mydata/jingsong-cass-s4/o235-c2/cassandra
q=0; t0=$(date +%s)
while true; do
  out=$(timeout 60 $W/bin/nodetool compactionstats 2>&1)
  if echo "$out" | grep -Eq "pending tasks[: ]+0( |$)" && ! echo "$out" | grep -q "keyspace1"; then q=$((q+1)); else q=0; fi
  [ $q -ge 2 ] && { echo "quiet $(( $(date +%s)-t0 ))"; break; }
  [ $(( $(date +%s)-t0 )) -gt 300 ] && { echo "timeout 300"; break; }
  sleep 10
done
