#!/bin/bash
# Sequential stage-2 driver for hbase:S8. Spec line: <run> <heap> <dist> <mslab> <R> <F> <mode> <n> <dump> <wait-s>
# Stops before the next run if /mydata/jingsong-oom-hbase/S8/STOP exists. Skips runs whose folder exists
# (delete a half-done run folder, or rename it *-invalid, before resuming).
B=/mydata/jingsong-oom-hbase/S8
echo $$ > $B/DRIVER.pid
while read -r run heap dist mslab rr ff mode n dump wait; do
  [ -z "$run" ] || [ "${run:0:1}" = "#" ] && continue
  [ -e $B/STOP ] && { echo "$(date) STOP file: batch ends before $run"; break; }
  [ -e $B/runs/$run ] && { echo "$(date) skip $run (exists)"; continue; }
  echo "$(date) begin $run"
  cp $B/harness/run.sh $B/runs/.run-$run.sh   # private copy: editing harness/run.sh never changes a running script
  bash $B/runs/.run-$run.sh "$run" "$heap" "$dist" "$mslab" "$rr" "$ff" "$mode" "$n" "$dump" "$wait" > /dev/null 2>&1
  rc=$?; [ $rc = 3 ] && { echo "$(date) $run refused (dirty node): batch stops"; break; }
  echo "$(date) end $run: $(grep -E '^(SETUP rc|RS_GONE|RS alive|RS dead|INVALID|WRITE_TIMEOUT)' $B/runs/$run/run.log | tr '\n' ' ')"
done < "$1"
rm -f $B/DRIVER.pid
echo "$(date) batch done"
