#!/bin/bash
# hbase:B11 sequential driver: one run.sh per spec line, in order (each run gets a private copy of run.sh);
# stops before the next run when $B/STOP exists; $B/skip/<RUN> (a reason) skips a run; a run whose run.log says
# "run done" is skipped (resume after an interruption).
# Spec line: RUN ARM HEAP BUILD JFR HPROF STACK LOADS...   (# = comment)
# Start detached: ssh -n pc89 'setsid -f bash /mydata/jingsong-oom-hbase/B11/harness/batch.sh <spec> > /dev/null 2>&1'
B=/mydata/jingsong-oom-hbase/B11
echo $$ > $B/driver.pid
while read -r RUN ARM HEAP BUILD JFR HPROF STACK LOADS; do
  [ -z "$RUN" ] || [ "${RUN:0:1}" = "#" ] && continue
  if [ -e $B/STOP ]; then echo "$(date '+%F %T') STOP file: batch ends before $RUN" >> $B/batch.log; break; fi
  if [ -e $B/skip/$RUN ]; then echo "$(date '+%F %T') $RUN skipped (skip file: $(cat $B/skip/$RUN))" >> $B/batch.log; continue; fi
  if [ -e $B/runs/$RUN/run.log ] && grep -q 'run done' $B/runs/$RUN/run.log; then echo "$(date '+%F %T') $RUN already done, skipped" >> $B/batch.log; continue; fi
  echo "$(date '+%F %T') start $RUN ($ARM $HEAP $BUILD jfr=$JFR hprof=$HPROF stack=$STACK '$LOADS')" >> $B/batch.log
  mkdir -p $B/private; cp $B/harness/run.sh $B/private/run-$RUN.sh
  RUN=$RUN ARM=$ARM HEAP=$HEAP BUILD=$BUILD JFR=$JFR HPROF=$HPROF STACK=$STACK LOADS="$LOADS" \
    timeout 5400 bash $B/private/run-$RUN.sh > $B/runs-$RUN.out 2>&1 < /dev/null
  echo "$(date '+%F %T') end $RUN rc=$? | $(head -1 $B/runs/$RUN/endpoint.txt 2>/dev/null | cut -c1-220)" >> $B/batch.log
done < "$1"
echo "$(date '+%F %T') batch $1 finished" >> $B/batch.log
rm -f $B/driver.pid
