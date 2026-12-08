#!/bin/bash
# U31 sequential runner: one run.sh per spec line "RUN ARM HEAP [VAR=value ...]" (# comments). Stops when
# /mydata/jingsong-oom/U31/STOP-BATCH exists. Log: /mydata/jingsong-oom/U31/batch.log
BASE=/mydata/jingsong-oom/U31
while read -r run arm heap rest; do
  [ -z "$run" ] && continue; case "$run" in \#*) continue;; esac
  [ -e $BASE/STOP-BATCH ] && { echo "$(date '+%F %T') STOP-BATCH: stop before $run" >> $BASE/batch.log; break; }
  echo "$(date '+%F %T') start $run $arm $heap $rest" >> $BASE/batch.log
  env RUN=$run ARM=$arm HEAP=$heap $rest bash $BASE/harness/run.sh > $BASE/runs-$run.out 2>&1 < /dev/null
  echo "$(date '+%F %T') end $run exit $? leftover $(ps -u $(id -un) -o args= | grep -c -E '[N]ameNode|[D]ataNode|[K]eepConn|[N]nProbe|[S]tockKeep')" >> $BASE/batch.log
done < "$1"
echo "$(date '+%F %T') batch $1 done" >> $BASE/batch.log
