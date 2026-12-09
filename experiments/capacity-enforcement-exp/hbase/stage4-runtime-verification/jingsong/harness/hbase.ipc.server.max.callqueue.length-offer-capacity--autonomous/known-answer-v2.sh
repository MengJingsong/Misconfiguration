#!/usr/bin/env bash
# Stage-4 o42: known-answer check of analyze-v2.py (written after the run-1 readings). Re-uses the inputs written by
# known-answer.py (known-answer/), copied to known-answer-v2/, with and without the client byte-cap line in PC/qfill-main.out.
set -u
H=$(cd "$(dirname "$0")" && pwd); K=$H/known-answer-v2; rm -rf "$K"; mkdir -p "$K"
cp -r "$H/known-answer/cluster-pass" "$K/pc-msg-present"; cp -r "$H/known-answer/cluster-pass" "$K/pc-msg-absent"
cp -r "$H/known-answer/cluster-control-pc-miss" "$K/pc-count-miss-msg-present"
for d in pc-msg-present pc-count-miss-msg-present; do
  echo "QFILL firstTooBig=org.apache.hadoop.hbase.client.RetriesExhaustedException: Failed after attempts=1, exceptions: x, org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on h,16020,1, is hbase.ipc.server.max.callqueue.size too small? " >> "$K/$d/PC/qfill-main.out"
done
echo "QFILL firstTooBig=org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on h,16020,1, too many items queued ? " >> "$K/pc-msg-absent/PC/qfill-main.out"
ok=1
for c in "pc-msg-present:Confirmed — caps" "pc-msg-absent:Partial — caps (does not settle)" "pc-count-miss-msg-present:Partial — caps (does not settle)"; do
  n=${c%%:*}; e=${c#*:}
  v=$(python3 "$H/analyze-v2.py" cluster "$K/$n" | tee "$K/$n/analyze-v2-output.txt" | grep '^VERDICT' | sed 's/^VERDICT cluster: //; s/  (fails.*//')
  [ "$v" = "$e" ] && r=OK || { r=MISMATCH; ok=0; }
  echo "$n expect=[$e] got=[$v] $r"
done
[ $ok = 1 ] && echo "KNOWN-ANSWER-V2 ALL OK" || echo "KNOWN-ANSWER-V2 FAILED"
