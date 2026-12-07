#!/bin/bash
# B9 batch driver (as U6): one run per spec line (VAR=value ...), sequential. After each run a heap dump is analysed
# (dump-analyze.sh) when the spec line has ANALYZE=1, then deleted (size + sha256 prefix in deleted-dumps.txt).
# Stops on a STOP file. PID in /mydata/s4/DRIVER-B9.pid.
SPEC=$1; BASE=/mydata/jingsong-oom/B9
[ -z "${NOPID:-}" ] && echo $$ > /mydata/s4/DRIVER-B9.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2)
  for d in $BASE/runs/$RUN/*.hprof; do
    [ -e "$d" ] || continue
    if echo "$line" | grep -q 'ANALYZE=1'; then
      echo "$(date) analysing $d" >> $BASE/batch.log
      bash $BASE/harness/dump-analyze.sh $d $BASE/runs/$RUN/dump-analysis.txt
    fi
    echo "$RUN $(basename $d) size $(stat -c %s $d) sha256 $(sha256sum $d | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt
    rm -f $d
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
[ -z "${NOPID:-}" ] && rm -f /mydata/s4/DRIVER-B9.pid
