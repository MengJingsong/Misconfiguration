#!/bin/bash
# Sequential stage-2 driver for hbase:B1. spec line: <run> <heap> <dist> <dump> <wait-s> <load...>
# Stops before the next run if /mydata/jingsong-oom-hbase/B1/STOP exists. Skips runs whose folder exists.
B=/mydata/jingsong-oom-hbase/B1
echo $$ > $B/DRIVER.pid
while read -r run heap dist dump wait load; do
  [ -z "$run" ] || [ "${run:0:1}" = "#" ] && continue
  [ -e $B/STOP ] && { echo "$(date) STOP file: batch ends before $run"; break; }
  [ -e $B/runs/$run ] && { echo "$(date) skip $run (exists)"; continue; }
  echo "$(date) begin $run"
  # H2: run a private copy, so that editing harness/run.sh never changes a script bash is reading
  cp $B/harness/run.sh $B/runs/.run-$run.sh
  bash $B/runs/.run-$run.sh "$run" "$heap" "$dist" "$dump" "$wait" "$load" > /dev/null 2>&1
  rc=$?; [ $rc = 3 ] && { echo "$(date) $run refused (dirty node): batch stops"; break; }
  echo "$(date) end $run: $(grep -E '^(RS_GONE|RS alive|RS dead)' $B/runs/$run/run.log | tr '\n' ' ')"
done < "$1"
rm -f $B/DRIVER.pid
echo "$(date) batch done"
