#!/bin/bash
# Worker diagnostic (NOT part of the frozen procedure; added 2026-12-12 ~10:58 MST after reading KSASL1D-1): for KSASL1D-2/-3, 60 s after
# run.log shows "attacker end", take one jstack of the DataNode (timeout 300 s) into diag-jstack-worker.txt. Read-only; no verdict input.
export PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
B=/mydata/jingsong-oom/kerberos-shipped/B32/runs
for r in KSASL1D-4 KSASL1D-5; do
  until grep -q "attacker end" $B/$r/run.log 2>/dev/null; do sleep 5; done
  sleep 60; P=$(cat $B/$r/victim.pid)
  [ -e /proc/$P ] || { echo "$(date +%s) DN gone" > $B/$r/diag-jstack-worker.time; continue; }
  date +%s.%N | cut -c1-14 > $B/$r/diag-jstack-worker.time; timeout 300 jstack $P > $B/$r/diag-jstack-worker.txt 2>&1; echo rc=$? >> $B/$r/diag-jstack-worker.time
done
