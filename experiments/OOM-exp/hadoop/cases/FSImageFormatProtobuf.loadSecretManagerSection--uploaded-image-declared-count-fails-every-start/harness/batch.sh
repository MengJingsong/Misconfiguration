#!/bin/bash
# U34 batch driver (detached): runs the lines of a spec file in order. Line: RUN ARM HEAP DIST PAY NSTARTS RECOV DNSTOP BADSI.
# Stops at once on STOP-O6, on a run exit code 6 (O6), or when the file STOP-BATCH appears; logs to logs/batch.log.
BASE=/mydata/jingsong-oom/U34; SPEC=$1
echo $$ > /mydata/s4/DRIVER-jingsong-U34.pid
while read -r RUN ARM HEAP DIST PAY NSTARTS RECOV DNSTOP BADSI; do
  case "$RUN" in ''|\#*) continue;; esac
  [ -e $BASE/STOP-O6 ] || [ -e $BASE/STOP-BATCH ] && { echo "$(date +%T) stop file present; batch stops before $RUN" >> $BASE/logs/batch.log; break; }
  [ -e $BASE/runs/$RUN ] && { echo "$(date +%T) $RUN exists, skipped" >> $BASE/logs/batch.log; continue; }
  echo "$(date +%T) start $RUN" >> $BASE/logs/batch.log
  RUN=$RUN ARM=$ARM HEAP=$HEAP DIST=$DIST PAY=$PAY NSTARTS=$NSTARTS RECOV=$RECOV DNSTOP=$DNSTOP BADSI=$BADSI \
    bash $BASE/harness/run.sh > $BASE/runs/$RUN.console 2>&1 < /dev/null
  rc=$?; echo "$(date +%T) end $RUN rc=$rc leftover=$(pgrep -f 'proc_(namenode|datanode)' | wc -l)" >> $BASE/logs/batch.log
  [ $rc = 6 ] && break
  [ "$(pgrep -f 'proc_(namenode|datanode)' | wc -l)" != 0 ] && { echo "$(date +%T) Hadoop JVM left after $RUN; batch stops" >> $BASE/logs/batch.log; break; }
done < $SPEC
echo "$(date +%T) batch $SPEC done" >> $BASE/logs/batch.log
rm -f /mydata/s4/DRIVER-jingsong-U34.pid
