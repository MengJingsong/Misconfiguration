#!/bin/bash
# C7 batch driver (adapted from hbase:B6): one run per spec line (VAR=value ...), sequential. Each run gets a private
# copy of run.sh (a running bash reads its script lazily). After each run a heap dump, if any, is analysed
# (dump-analyze.sh) and deleted (size + sha256 prefix kept in deleted-dumps.txt). Stops on a STOP file.
SPEC=$1; BASE=/mydata/jingsong-oom-hbase/C7
echo $$ > $BASE/DRIVER.pid
mkdir -p $BASE/runs/.scripts
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2)
  cp $BASE/harness/run.sh $BASE/runs/.scripts/run-$RUN.sh
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/runs/.scripts/run-$RUN.sh >> $BASE/batch.log 2>&1 < /dev/null
  for d in $BASE/runs/$RUN/*.hprof; do
    [ -e "$d" ] || continue
    echo "$(date) analysing $d" >> $BASE/batch.log
    if [ $(stat -c %s $d) -gt 8000000000 ]; then   # A1: a default-heap dump is read for its stacks only (no jhat)
      echo "dump $d size $(stat -c %s $d) sha256 $(sha256sum $d | cut -c1-16) (stacks only, amendment A1)" > $BASE/runs/$RUN/dump-analysis.txt
      python3 $BASE/harness/hprof-stacks.py $d > $BASE/runs/$RUN/dump-analysis.txt.stacks 2>&1
      grep -A70 MATCH $BASE/runs/$RUN/dump-analysis.txt.stacks | head -400 >> $BASE/runs/$RUN/dump-analysis.txt
    else
      bash $BASE/harness/dump-analyze.sh $d $BASE/runs/$RUN/dump-analysis.txt
    fi
    echo "$RUN $(basename $d) size $(stat -c %s $d) sha256 $(sha256sum $d | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt
    rm -f $d
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f $BASE/DRIVER.pid
