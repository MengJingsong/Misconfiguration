#!/bin/bash
# Sequential stage-2 driver for hbase:B4. spec line: <run> <victim> <heap> <dist> <extra> <budget-s> <load...>
# Stops before the next run if /mydata/jingsong-oom-hbase/B4/STOP exists. Skips runs whose folder exists.
B=/mydata/jingsong-oom-hbase/B4
echo $$ > $B/DRIVER.pid
while read -r run victim heap dist extra budget load; do
  [ -z "$run" ] || [ "${run:0:1}" = "#" ] && continue
  [ -e $B/STOP ] && { echo "$(date) STOP file: batch ends before $run"; break; }
  [ -e $B/runs/$run ] && { echo "$(date) skip $run (exists)"; continue; }
  echo "$(date) begin $run"
  # run a private copy, so that installing a new harness/run.sh never changes a script bash is reading
  cp $B/harness/run.sh $B/runs/.run-$run.sh
  bash $B/runs/.run-$run.sh "$run" "$victim" "$heap" "$dist" "$extra" "$budget" "$load" > /dev/null 2>&1
  rc=$?; [ $rc = 3 ] && { echo "$(date) $run refused (dirty node): batch stops"; break; }
  echo "$(date) end $run: $(grep -E '^(VICTIM_GONE|VICTIM alive|VICTIM dead)' $B/runs/$run/run.log | tr '\n' ' ')"
done < "$1"
rm -f $B/DRIVER.pid
echo "$(date) batch done"
