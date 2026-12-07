#!/bin/bash
# C7 batch driver: one run per spec line (VAR=value ...), sequential; after each run analyse and delete any heap dump;
# stops on the STOP file. PID in /mydata/s4/DRIVER-C7.pid.
SPEC=$1; BASE=/mydata/jingsong-oom/C7
echo $$ > /mydata/s4/DRIVER-C7.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2); R=$BASE/runs/$RUN
  [ -e $R/run.log ] && grep -q ' done; edits' $R/run.log && { echo "$(date) SKIP (done) $line" >> $BASE/batch.log; continue; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  for d in $R/*.hprof; do
    [ -e "$d" ] || continue
    A=$R/dump-analysis-$(basename $d .hprof).txt
    bash $BASE/harness/dump-analyze.sh $d $A >> $BASE/batch.log 2>&1
    echo "$RUN $(basename $d) $(head -1 $A)" >> $BASE/deleted-dumps.txt
    rm -f $d
  done
  python3 -I $BASE/harness/summarize.py $R >> $BASE/summary-all.jsonl 2>> $BASE/batch.log
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-C7.pid
