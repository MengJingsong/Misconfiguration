#!/bin/bash
# B9 batch driver (from B6's): one run per spec line (VAR=value ...), sequential. Each run executes a PRIVATE copy of
# run.sh (runs/.run-<RUN>.sh; a running bash reads its script lazily). After each run a heap dump, if any, is analysed
# (dump-analyze.sh) and deleted (size + sha256 prefix kept in deleted-dumps.txt). Stops on a STOP file.
SPEC=$1; BASE=/mydata/jingsong-oom-hbase/B9
echo $$ > $BASE/DRIVER.pid
mkdir -p $BASE/runs
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2)
  cp $BASE/harness/run.sh $BASE/runs/.run-$RUN.sh
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/runs/.run-$RUN.sh >> $BASE/batch.log 2>&1
  for d in $BASE/runs/$RUN/*.hprof; do
    [ -e "$d" ] || continue
    echo "$(date) analysing $d" >> $BASE/batch.log
    bash $BASE/harness/dump-analyze.sh $d $BASE/runs/$RUN/dump-analysis.txt
    echo "$RUN $(basename $d) size $(stat -c %s $d) sha256 $(sha256sum $d | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt
    rm -f "$d"
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f $BASE/DRIVER.pid
