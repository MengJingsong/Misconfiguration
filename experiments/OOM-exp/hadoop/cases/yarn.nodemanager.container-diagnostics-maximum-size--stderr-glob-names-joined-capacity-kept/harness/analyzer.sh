#!/bin/bash
# B13 dump analyzer (note N4): analyses every runs/*/*.hprof that run.sh marked .ready with dump-analyze.sh (nice),
# then deletes the dump and records size + sha256 prefix in the run's deleted-dumps.txt. Ends when
# /mydata/jingsong-oom/B13/STOP-ANALYZER exists and nothing is queued.
B=/mydata/jingsong-oom/B13
while true; do
  d=$(ls -tr $B/runs/*/*.hprof.ready 2>/dev/null | head -1)
  if [ -z "$d" ]; then [ -e $B/STOP-ANALYZER ] && break; sleep 15; continue; fi
  h=${d%.ready}; R=$(dirname $h)
  echo "$(date +%T) analyse $h" >> $B/analyzer.log
  nice -n 10 bash $B/harness/dump-analyze.sh $h $R/dump-analysis.txt
  echo "$(basename $h) $(stat -c %s $h) $(sha256sum $h | cut -c1-16)" >> $R/deleted-dumps.txt
  rm -f -- "$h" "$d"
  echo "$(date +%T) done $h" >> $B/analyzer.log
done
echo "$(date +%T) analyzer end" >> $B/analyzer.log
