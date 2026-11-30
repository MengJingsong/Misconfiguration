#!/usr/bin/env bash
# B3 matrix (S4-A8 order). Detached; PID in /mydata/s4/DRIVER-jingsong-c70.pid.
S4=/mydata/jingsong-cass-s4/o70; H=$S4/harness
echo $$ > /mydata/s4/DRIVER-jingsong-c70.pid
echo "ALL-START $(date -u +%FT%TZ)"
while read n l g k a; do
  [ -e $S4/STOP-ALL ] && { echo "STOP-ALL seen"; break; }
  echo "== $n $(date -u +%FT%TZ)"; bash $H/run-b3.sh $n $l $g $k $a; echo "  rc=$? $(tail -1 $S4/run1/b3/$n/command.log)"
done <<RUNS
r1-L64-k1 64MiB 1GiB 1 0
r2-L64-k3 64MiB 1GiB 3 0
r3-L64-k3-anchor 64MiB 1GiB 3 1
r4-L64-k3-G96 64MiB 96MiB 3 0
r5-L32-k1 32MiB 1GiB 1 0
r6-L32-k3 32MiB 1GiB 3 0
r7-Ldef-k3 default 1GiB 3 0
RUNS
echo "ALL-DONE $(date -u +%FT%TZ)"
rm -f /mydata/s4/DRIVER-jingsong-c70.pid
