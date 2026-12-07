#!/bin/bash
# U6 batch driver: one run per spec line (VAR=value ...), sequential; after each run any heap dump is analysed
# (dump-analyze.sh) and then deleted (size + sha256 prefix kept in deleted-dumps.txt). Stops on a STOP file.
SPEC=$1; BASE=/mydata/jingsong-oom/U6
echo $$ > /mydata/s4/DRIVER-jingsong-U6.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2)
  for d in $BASE/runs/$RUN/*.hprof; do
    [ -e "$d" ] || continue
    case $d in *after-close*) echo "$(date) kept $d for manual root-path analysis" >> $BASE/batch.log; continue;; esac
    echo "$(date) analysing $d" >> $BASE/batch.log
    bash $BASE/harness/dump-analyze.sh $d $BASE/runs/$RUN/dump-analysis.txt
    echo "$RUN $(basename $d) size $(stat -c %s $d) sha256 $(sha256sum $d | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt
    rm -f $d
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-jingsong-U6.pid
