#!/bin/bash
# Sequential driver for the hbase:B1 3-b confirm runs. spec line: <run> <perm> <dump> <sampler> <k>
# Stops before the next run if B1/STOP exists or a run refuses a dirty node (exit 3). Each run uses a private script copy.
B=/mydata/jingsong-oom-hbase/B1
echo $$ > $B/DRIVER-confirm.pid
while read -r run perm dump samp k; do
  [ -z "$run" ] || [ "${run:0:1}" = "#" ] && continue
  [ -e $B/STOP ] && { echo "$(date) STOP file: batch ends before $run"; break; }
  [ -e $B/runs/$run ] && { echo "$(date) skip $run (exists)"; continue; }
  echo "$(date) begin $run"
  cp $B/harness-confirm/run-confirm.sh $B/runs/.run-$run.sh
  bash $B/runs/.run-$run.sh "$run" "$perm" "$dump" "$samp" "$k" > /dev/null 2>&1
  rc=$?; [ $rc = 3 ] && { echo "$(date) $run refused (dirty node): batch stops"; break; }
  echo "$(date) end $run: $(grep -E '^(RS_GONE|RS alive|RS dead)' $B/runs/$run/run.log | tr '\n' ' ')"
done < "$1"
rm -f $B/DRIVER-confirm.pid
echo "$(date) batch done"
