#!/bin/bash
# hbase:B2 sequential driver: one run.sh per spec line, in order; stops when $B/STOP exists.
# Spec line: RUN ARM HEAP BUILD JFR HPROF CTRLDUMP LOADS...   (# = comment); $B/skip/<RUN> (a reason) skips a run
# Start detached: ssh -n pc91 'setsid -f bash /mydata/jingsong-oom-hbase/B2/harness/batch.sh <spec> > /dev/null 2>&1'
B=/mydata/jingsong-oom-hbase/B2
echo $$ > $B/driver.pid
while read -r RUN ARM HEAP BUILD JFR HPROF CTRLDUMP LOADS; do
  [ -z "$RUN" ] || [ "${RUN:0:1}" = "#" ] && continue
  if [ -e $B/STOP ]; then echo "$(date '+%F %T') STOP file: batch ends before $RUN" >> $B/batch.log; break; fi
  if [ -e $B/skip/$RUN ]; then echo "$(date '+%F %T') $RUN skipped (skip file: $(cat $B/skip/$RUN))" >> $B/batch.log; continue; fi
  if [ -e $B/runs/$RUN/run.log ] && grep -q 'run done' $B/runs/$RUN/run.log; then echo "$(date '+%F %T') $RUN already done, skipped" >> $B/batch.log; continue; fi
  echo "$(date '+%F %T') start $RUN ($ARM $HEAP $BUILD jfr=$JFR hprof=$HPROF dump=$CTRLDUMP '$LOADS')" >> $B/batch.log
  RUN=$RUN ARM=$ARM HEAP=$HEAP BUILD=$BUILD JFR=$JFR HPROF=$HPROF CTRLDUMP=$CTRLDUMP LOADS="$LOADS" \
    timeout 1500 bash $B/harness/run.sh > $B/runs-$RUN.out 2>&1 < /dev/null
  echo "$(date '+%F %T') end $RUN rc=$? | $(head -1 $B/runs/$RUN/endpoint.txt 2>/dev/null | cut -c1-200)" >> $B/batch.log
done < "$1"
echo "$(date '+%F %T') batch $1 finished" >> $B/batch.log
rm -f $B/driver.pid
